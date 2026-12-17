#!/usr/bin/env python3
"""Download a daily price panel for the Tehran Stock Exchange (TSE + IFB) from TSETMC.

Universe: the companies listed in ``kitchen-sink/data/Bourse/شرکت ها/companies.json``
(bourse, farabourse and base market). The file is a *current* listing, so the panel
carries survivorship bias: names delisted before the snapshot are missing.

Adjustment: TSETMC's ``priceYesterday`` is the reference price for the session, and
after a capital increase or a cash dividend (DPS) the exchange restates it to the
ex-event price. So ``pClosing / priceYesterday - 1`` is a corporate-action-adjusted
daily return, and compounding it gives a total-return index (``close`` below,
rebased to 1 on each symbol's first day). Raw prices are kept as ``close_raw``.

Output: ``$ML4T_DATA_PATH/iran/tse/daily.parquet`` with columns
``timestamp, symbol, ins_code, market, industry, close_raw, ret, close, value, n_trades``.

Usage::

    python 06_strategy_definition/iran_tse_download.py            # full universe
    python 06_strategy_definition/iran_tse_download.py --limit 20  # quick test
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import polars as pl

URL = "https://cdn.tsetmc.com/api/ClosingPrice/GetClosingPriceDailyList/{ins}/0"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
REPO_ROOT = Path(__file__).resolve().parents[1]
COMPANIES = REPO_ROOT.parent / "data" / "Bourse" / "شرکت ها" / "companies.json"


def default_out() -> Path:
    try:
        from utils.config import ML4T_DATA_PATH

        root = Path(ML4T_DATA_PATH)
    except Exception:  # noqa: BLE001 - run outside the repo env
        root = REPO_ROOT / "data"
    return root / "iran" / "tse" / "daily.parquet"


def fetch(ins_code: str, retries: int = 4) -> list[dict]:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(URL.format(ins=ins_code), headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.load(resp).get("closingPriceDaily", []) or []
        except Exception:  # noqa: BLE001 - network flakiness on TSETMC is routine
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} tries: {ins_code}")


def to_frame(company: dict, rows: list[dict]) -> pl.DataFrame | None:
    if not rows:
        return None
    df = pl.DataFrame(
        {
            "dEven": [r["dEven"] for r in rows],
            "close_raw": [float(r["pClosing"]) for r in rows],
            "prev_ref": [float(r["priceYesterday"]) for r in rows],
            "value": [float(r["qTotCap"]) for r in rows],
            "n_trades": [int(r["zTotTran"]) for r in rows],
        }
    )
    df = (
        df.with_columns(timestamp=pl.col("dEven").cast(pl.Utf8).str.strptime(pl.Date, "%Y%m%d"))
        .sort("timestamp")
        .unique("timestamp", keep="last", maintain_order=True)
        .filter((pl.col("close_raw") > 0) & (pl.col("prev_ref") > 0))
        # On a no-trade day pClosing is not a market price (it can carry a pending
        # adjustment the reference price does not), so the return is zero; any
        # corporate action shows up in the next traded day's reference price instead.
        .with_columns(
            ret=pl.when(pl.col("n_trades") > 0)
            .then(pl.col("close_raw") / pl.col("prev_ref") - 1)
            .otherwise(0.0)
        )
        # Before the first trade TSETMC carries placeholder rows at the nominal price;
        # start the series on the first day with a trade.
        .filter((pl.col("n_trades") > 0).cum_max())
    )
    if df.is_empty():
        return None
    # The first day's reference price is the IPO/nominal price, not a market close:
    # start the index flat there.
    df = df.with_columns(
        ret=pl.when(pl.int_range(pl.len()) == 0).then(0.0).otherwise(pl.col("ret"))
    ).with_columns(close=(1 + pl.col("ret")).cum_prod())
    return df.select(
        "timestamp",
        pl.lit(company["symbol"]).alias("symbol"),
        pl.lit(str(company["insCode"])).alias("ins_code"),
        pl.lit(company.get("market", "")).alias("market"),
        pl.lit(company.get("industry", "")).alias("industry"),
        "close_raw",
        "ret",
        "close",
        "value",
        "n_trades",
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=default_out())
    ap.add_argument("--limit", type=int, default=None, help="first N companies only")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    companies = json.loads(COMPANIES.read_text(encoding="utf-8"))["companies"]
    companies = [c for c in companies if c.get("insCode")][: args.limit]
    print(f"Fetching {len(companies)} instruments from TSETMC ...")

    frames, failed = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch, str(c["insCode"])): c for c in companies}
        for i, fut in enumerate(as_completed(futures), 1):
            c = futures[fut]
            try:
                f = to_frame(c, fut.result())
                if f is not None:
                    frames.append(f)
            except Exception as exc:  # noqa: BLE001
                failed.append((c["symbol"], str(exc)))
            if i % 50 == 0:
                print(f"  {i}/{len(companies)}")

    panel = pl.concat(frames).sort(["symbol", "timestamp"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    panel.write_parquet(args.out)
    meta = {
        "source": "cdn.tsetmc.com ClosingPriceDailyList",
        "universe": str(COMPANIES),
        "retrieved": date.today().isoformat(),
        "symbols": panel["symbol"].n_unique(),
        "rows": panel.height,
        "failed": failed,
    }
    args.out.with_suffix(".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"Wrote {panel.height:,} rows, {meta['symbols']} symbols -> {args.out}")
    if failed:
        print(f"{len(failed)} failed: {[s for s, _ in failed][:20]}")


if __name__ == "__main__":
    main()
