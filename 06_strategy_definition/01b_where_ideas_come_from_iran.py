# ---
# jupyter:
#   jupytext:
#     cell_metadata_filter: tags,-all
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.3
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Where a trading idea meets the data: momentum on the Tehran Stock Exchange
#
# **Purpose**: This is the Iran-market companion to `01_where_ideas_come_from`. We take
# the same concrete idea, **cross-sectional momentum**, and ask whether it leaves a
# footprint in Iranian equities (TSE + IFB, 744 stocks with TSETMC history). The tool is
# the same: **sort by the signal, then look at forward returns per bucket.** What
# changes is the market structure, and that changes both the mechanism we expect and
# the way we have to read the result.
#
# ## The idea and its mechanism, in this market
#
# The idea: stocks that rose more than the rest of the market over the past months keep
# outperforming it over the next month. Before any statistics, name the mechanism:
# *who is on the other side, and why are they happy to trade with us?*
#
# - **SLOW, by rule**: TSE stocks have **daily price limits** (typically a few percent
#   per day). A large piece of news cannot be priced in one session; it shows up as
#   buy or sell **queues** that clear over several days. The adjustment is spread out
#   mechanically, which should favour *short-horizon* continuation.
# - **WRONG**: the market is retail-heavy and flow-driven (fund flows, herding,
#   following the queues), which can extend trends past fundamentals.
# - **Macro trends**: with high inflation and a falling rial, the cross-section is
#   driven by persistent themes (exporters and commodity producers vs. domestic names)
#   that can last for months.
#
# Three structural facts shape how we read the numbers:
#
# 1. **No practical short selling.** The bottom-quintile return cannot be harvested,
#    so the classic Q5 − Q1 long-short is **not a tradable portfolio** here. The
#    number that matters for an investor is **Q5 net of the market** (a long-only tilt).
# 2. **High nominal drift.** Average monthly returns are large because prices are in
#    rials during high inflation. Comparing buckets *net of the market* strips that
#    out along with beta.
# 3. **Trading halts.** Symbols are often suspended for days or months. A stale price
#    is not a signal, so we require a minimum number of traded days in the formation
#    month. A halt *during* the holding month is kept: you are stuck with the
#    position, and that is part of the honest outcome.
#
# Because the price-limit story predicts *short-horizon* continuation, we also compare
# lookbacks of 1, 3, 6 and 12 months, each with and without skipping the latest month,
# in addition to the classic 12-1 signal.
#
# ## Learning objectives
#
# - Build a monthly cross-sectional panel from TSETMC daily data, adjusted for capital
#   increases and dividends.
# - Construct the **12-1 month momentum** signal and the quintile conditional-return sort.
# - Read the sort for *monotonicity, magnitude and shape*, and separate the tradable
#   long-only tilt from the untradable long-short spread.
# - Stress the result by **era** and by **lookback horizon**.
# - Check turnover, the first feasibility constraint.
#
# **Data**: run `python 06_strategy_definition/iran_tse_download.py` once from the repo
# root. It writes `ML4T_DATA_PATH/iran/tse/daily.parquet` from `cdn.tsetmc.com`, for
# the companies in `kitchen-sink/data/Bourse/شرکت ها/companies.json`.
#
# **Caveat up front: survivorship bias.** The universe is today's listing; companies
# that were delisted are missing. Survivors did better than the dead, so the levels
# are biased upward. The *cross-sectional* ordering is less affected, but not immune.

# %%
"""Momentum EDA on the Tehran Stock Exchange — from a story to a measured footprint."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import polars as pl

from utils.config import ML4T_DATA_PATH
from utils.style import COLORS, add_message_title, show_with_alt

# %% tags=["parameters"]
# Production defaults — Papermill injects overrides for CI
LOOKBACK = 12  # months of past return in the signal
SKIP = 1  # skip the most recent month (the "12-1" convention)
N_QUANTILES = 5  # quintiles
MIN_NAMES = 50  # minimum eligible stocks in a month to include it
MIN_TRADE_DAYS = 10  # traded days needed in the formation month (screens out halted names)
START = "2010-01-01"  # TSETMC data before ~2010 is sparse and noisy
ERA_SPLIT = "2018-01-01"  # roughly the start of the 2018 currency crisis and the retail boom

# %% [markdown]
# ## 1. Build the monthly panel
#
# The downloader stores a total-return index per stock (`close`): TSETMC's reference
# price (`priceYesterday`) is restated after capital increases and cash dividends, so
# compounding `pClosing / priceYesterday` adjusts for both. We take each stock's last
# index value of the month and count the days it actually traded.

# %%
path = Path(ML4T_DATA_PATH) / "iran" / "tse" / "daily.parquet"
daily = pl.read_parquet(path).filter(pl.col("timestamp") >= pl.lit(START).str.to_date())

monthly = (
    daily.sort("timestamp")
    .group_by_dynamic("timestamp", every="1mo", group_by="symbol")
    .agg(
        pl.col("close").last(),
        trade_days=(pl.col("n_trades") > 0).sum(),
        value=pl.col("value").sum(),
    )
    .with_columns(pl.col("timestamp").dt.month_end())
    # Drop the current month if it is still incomplete: its "month-end" is in the future.
    .filter(pl.col("timestamp") <= daily["timestamp"].max())
    .sort(["symbol", "timestamp"])
)

n_days, n_symbols = daily["timestamp"].n_unique(), daily["symbol"].n_unique()
span = monthly["timestamp"]
print(f"Daily panel:   {n_days:>4} days x {n_symbols} stocks")
print(f"Monthly panel: {span.n_unique():>4} months x {n_symbols} stocks")
print(f"Span:          {span.min():%Y-%m} to {span.max():%Y-%m}")
print(daily.group_by("market").agg(stocks=pl.col("symbol").n_unique()).sort("stocks", descending=True))

# %% [markdown]
# A note on gaps: when a stock does not trade in a month, `group_by_dynamic` has no row
# for it, and a lag of 12 *rows* would then reach back more than 12 *months*. We
# reindex every symbol onto the full month grid and carry the index forward, so a
# shift of `k` rows is always a shift of `k` months, and a halted month gets zero
# traded days.

# %%
grid = monthly.select(pl.col("timestamp").unique().sort()).join(
    monthly.select(pl.col("symbol").unique()), how="cross"
)
first_seen = monthly.group_by("symbol").agg(first=pl.col("timestamp").min())
monthly = (
    grid.join(monthly, on=["timestamp", "symbol"], how="left")
    .join(first_seen, on="symbol")
    .filter(pl.col("timestamp") >= pl.col("first"))
    .drop("first")
    .sort(["symbol", "timestamp"])
    .with_columns(
        pl.col("close").forward_fill().over("symbol"),
        pl.col("trade_days").fill_null(0),
        pl.col("value").fill_null(0.0),
    )
)
print(f"Grid panel: {monthly.height:,} symbol-months")

# %% [markdown]
# ## 2. The signal and the outcome
#
# **Signal — 12-1 momentum**: the cumulative return from 12 months ago to *one month
# ago*. In the US the skip avoids short-term reversal. In Iran, price limits may turn
# the most recent month into *continuation* instead; section 5 tests that directly.
#
# **Outcome — forward 1-month return**: what we earn holding the next month.

# %%
def add_momentum(df: pl.DataFrame, lookback: int, skip: int, name: str) -> pl.DataFrame:
    return df.with_columns(
        (pl.col("close").shift(skip) / pl.col("close").shift(lookback) - 1)
        .over("symbol")
        .alias(name)
    )


monthly = add_momentum(monthly, LOOKBACK, SKIP, "momentum").with_columns(
    fwd_ret=(pl.col("close").shift(-1) / pl.col("close") - 1).over("symbol"),
)

# %% [markdown]
# ## 3. The simplest test: sort into quintiles, look at forward returns
#
# Each month we rank every eligible stock by its momentum signal and split them into
# five equal buckets (1 = worst past year, 5 = best), form an **equal-weight portfolio**
# of each bucket, and record its return over the *next* month.
#
# - **Gross**: the bucket's raw forward return (inflated by rial inflation).
# - **Net of the market**: the bucket minus the equal-weight universe that month. This
#   strips out beta and inflation and leaves the momentum *tilt*. It is net of the
#   **benchmark**, not of **trading costs**.
#
# Eligibility: the signal and outcome both exist, the stock traded on at least
# `MIN_TRADE_DAYS` days in the formation month, and at least `MIN_NAMES` stocks qualify.
# Ties in the signal are broken by symbol, so the rank is stable from run to run.

# %%
def quintile_sort(df: pl.DataFrame, signal: str) -> pl.DataFrame:
    """Return one row per month: equal-weight forward return of each bucket and the universe."""
    elig = (
        df.drop_nulls([signal, "fwd_ret"])
        .filter(pl.col("trade_days") >= MIN_TRADE_DAYS)
        .filter(pl.len().over("timestamp") >= MIN_NAMES)
        .sort(["timestamp", signal, "symbol"])
    )
    rank = pl.col(signal).rank("ordinal").over("timestamp")
    n_names = pl.len().over("timestamp")
    bucket = pl.lit(1)
    for k in range(1, N_QUANTILES):
        bucket = bucket + (rank > 1 + k / N_QUANTILES * (n_names - 1)).cast(pl.Int32)
    elig = elig.with_columns(quintile=bucket)
    benchmark = elig.group_by("timestamp").agg(bench=pl.col("fwd_ret").mean(), names=pl.len())
    buckets = elig.group_by(["timestamp", "quintile"]).agg(ret=pl.col("fwd_ret").mean())
    return (
        buckets.pivot(values="ret", index="timestamp", on="quintile")
        .join(benchmark, on="timestamp")
        .sort("timestamp")
    )


def t_stat(s: pl.Series) -> float:
    s = s.drop_nulls()
    return s.mean() / s.std() * np.sqrt(s.len())


qs = list(range(1, N_QUANTILES + 1))
top, bot = str(N_QUANTILES), "1"
wide = quintile_sort(monthly, "momentum")
print(f"{wide.height} months, median {wide['names'].median():.0f} eligible stocks per month")

# %%
bench_pct = wide["bench"].mean() * 100  # %/month
gross = [wide[str(q)].mean() * 100 for q in qs]
net_bps = [(wide[str(q)] - wide["bench"]).mean() * 1e4 for q in qs]

print(f"Benchmark (equal-weight universe): {bench_pct:.2f}% / month (nominal rials)")
print("Forward 1-month return by momentum quintile:")
print(
    pl.DataFrame(
        {
            "quintile": qs,
            "gross_%/mo": [round(g, 3) for g in gross],
            "net_bps/mo": [round(b, 1) for b in net_bps],
        }
    )
)

long_only = (wide[top] - wide["bench"]).drop_nulls()  # tradable: long Q5, benchmark-relative
long_short = (wide[top] - wide[bot]).drop_nulls()  # NOT tradable without shorting
print(
    f"\nLong-only tilt (Q5 - market): {long_only.mean() * 1e4:.0f} bps / month, "
    f"t = {t_stat(long_only):.2f} (n = {long_only.len()})  <- the tradable number"
)
print(
    f"Long-short (Q5 - Q1):         {long_short.mean() * 1e4:.0f} bps / month, "
    f"t = {t_stat(long_short):.2f}  <- needs shorting; diagnostic only"
)

# %%
fig, (axg, axn) = plt.subplots(1, 2, figsize=(12, 4.8))
labels = [str(q) for q in qs]

bg = axg.bar(labels, gross, color=COLORS["slate"], width=0.68)
bg[-1].set_color(COLORS["amber"])
axg.axhline(bench_pct, ls="--", lw=1, color="grey")
add_message_title(
    axg,
    "Gross forward return by quintile",
    subtitle="Next-month return, %; dashed line = equal-weight universe",
)
axg.set_xlabel("Momentum quintile")
axg.set_ylabel("Forward 1-month return, % (nominal)")
for x, v in zip(labels, gross):
    axg.text(x, v, f"{v:.2f}", ha="center", va="bottom", fontsize=10)
axg.margins(y=0.16)

bn = axn.bar(labels, net_bps, color=COLORS["slate"], width=0.68)
bn[-1].set_color(COLORS["amber"])
axn.axhline(0, ls="--", lw=1, color="grey")
add_message_title(
    axn,
    "Net of the equal-weight universe",
    subtitle="Bucket minus universe in the same month, bps",
)
axn.set_xlabel("Momentum quintile  (1 = worst  →  5 = best)")
axn.set_ylabel("Net of market, bps / month")
for x, v in zip(labels, net_bps):
    axn.text(x, v, f"{v:.0f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=10)
axn.margins(y=0.20)
show_with_alt(
    fig,
    "Two bar panels over the five momentum quintiles for Iranian stocks. The left panel "
    "plots each bucket's gross forward 1-month return in percent against a dashed line at "
    "the equal-weight universe return; the right panel plots the same buckets net of that "
    "universe, in basis points, against a dashed zero line. The top quintile is amber.",
)

# %% [markdown]
# **Read it.** The picture is the opposite of the US ETF notebook. Gross, all
# five buckets earn around 4% a month, which is mostly rial inflation and beta. Net of
# the market, quintiles 1 to 4 sit close to zero and **quintile 5 lags**: last year's
# biggest winners *underperform* the universe over the next month. The long-only tilt
# (Q5 − market) is negative, and its t-statistic, printed above, is the number to read
# first. The ordering is not monotone; the effect lives in the top bucket. So on this
# market the classic 12-1 signal does not point to continuation but to **reversal of
# the biggest winners**. That fits a market of flow-driven runs and bubbles (2013,
# 2020, 2023) better than a slow-diffusion story. Before reading more into it, cut by
# time.

# %% [markdown]
# ## 4. Is it lumpy but present, or an artifact? Split by era
#
# A real mechanism is usually *lumpy but present*: still there when the sample is cut
# by time, even if not equally strong everywhere. The Iranian market went through very
# different regimes: sanctions and a flat market early in the decade, then the 2018
# currency crisis, the 2020 retail bubble and crash, and repeated closures. We split at
# `ERA_SPLIT` and rerun the sort.

# %%
split = pl.lit(ERA_SPLIT).str.to_date()
era_names = (f"{START[:4]}–{int(ERA_SPLIT[:4]) - 1}", f"{ERA_SPLIT[:4]}–{wide['timestamp'].max():%Y}")
wide_era = wide.with_columns(
    era=pl.when(pl.col("timestamp") < split).then(pl.lit(era_names[0])).otherwise(pl.lit(era_names[1]))
)
rows = []
for era in era_names:
    e = wide_era.filter(pl.col("era") == era)
    lo, ls = (e[top] - e["bench"]).drop_nulls(), (e[top] - e[bot]).drop_nulls()
    rows.append(
        {
            "era": era,
            "Q1_net_bps": round((e[bot] - e["bench"]).mean() * 1e4),
            "Q5_net_bps": round(lo.mean() * 1e4),
            "Q5_net_t": round(t_stat(lo), 2),
            "spread_bps": round(ls.mean() * 1e4),
            "ls_t": round(t_stat(ls), 2),
            "months": e.height,
        }
    )
era_tbl = pl.DataFrame(rows)
print(era_tbl)

# %%
fig, ax = plt.subplots(figsize=(9, 5))
q1_bps, q5_bps, spreads = (
    era_tbl["Q1_net_bps"].to_list(),
    era_tbl["Q5_net_bps"].to_list(),
    era_tbl["spread_bps"].to_list(),
)
x = np.arange(len(era_names))
w = 0.38
ax.bar(x - w / 2, q1_bps, w, label="Worst quintile (Q1)", color=COLORS["slate"])
ax.bar(x + w / 2, q5_bps, w, label="Best quintile (Q5)", color=COLORS["amber"])
for xi, (q1, q5, sp) in enumerate(zip(q1_bps, q5_bps, spreads)):
    ax.text(xi - w / 2, q1, f"{q1:.0f}", ha="center", va="bottom" if q1 >= 0 else "top", fontsize=10)
    ax.text(xi + w / 2, q5, f"{q5:.0f}", ha="center", va="bottom" if q5 >= 0 else "top", fontsize=10)
    ax.text(xi, max(q1, q5, 0) * 1.1 + 5, f"spread {sp:.0f} bps", ha="center", va="bottom", fontsize=11)
ax.axhline(0, lw=0.8, color="grey")
ax.set_xticks(x)
ax.set_xticklabels(era_names)
ax.set_ylabel("Forward 1-month return, net of market, bps / month")
add_message_title(
    ax,
    "Quintile 1 and quintile 5 net of the universe, by era",
    subtitle="Monthly average in basis points; the labelled gap is quintile 5 minus quintile 1",
)
ax.legend(frameon=False, loc="best")
ax.margins(y=0.2)
show_with_alt(
    fig,
    "A grouped bar chart with one pair of bars per era: the worst momentum quintile in "
    "slate and the best in amber, each plotted as its monthly average net of the "
    "equal-weight universe in basis points, against a zero line. The quintile 5 minus "
    "quintile 1 gap is annotated above each pair.",
)

# %% [markdown]
# **Read it.** The top quintile lags the universe in both eras, and the
# gap is wider in the second one, which contains the 2020 retail bubble and its crash.
# Neither era is significant on its own (see `Q5_net_t` and `ls_t`), but the sign is
# the same in both, which makes "the 2020 crash alone" a less likely explanation.
# Lumpy, same direction, not proven.

# %% [markdown]
# ## 5. Which horizon? Price limits predict short-term continuation
#
# In the US, last month's winners tend to *reverse* next month (liquidity provision),
# which is why 12-1 skips it. In Iran, daily price limits spread a repricing over many
# sessions, so last month's winners may keep going. We rerun the same sort for 3-, 6-
# and 12-month lookbacks **with and without** skipping the latest month, plus the
# latest month alone (1-0). Changing the lookback and the skip at the same time would
# mix two effects, so each lookback appears in both versions.

# %%
horizons = [(1, 0), (3, 0), (3, 1), (6, 0), (6, 1), (12, 0), (12, 1)]
hrows = []
for lb, sk in horizons:
    name = f"mom_{lb}_{sk}"
    w_h = quintile_sort(add_momentum(monthly, lb, sk, name), name)
    lo, ls = (w_h[top] - w_h["bench"]).drop_nulls(), (w_h[top] - w_h[bot]).drop_nulls()
    hrows.append(
        {
            "signal": f"{lb}-{sk}",
            "Q1_net_bps": round((w_h[bot] - w_h["bench"]).mean() * 1e4),
            "Q5_net_bps": round(lo.mean() * 1e4),
            "Q5_net_t": round(t_stat(lo), 2),
            "spread_bps": round(ls.mean() * 1e4),
            "ls_t": round(t_stat(ls), 2),
            "months": w_h.height,
        }
    )
h_tbl = pl.DataFrame(hrows)
print(h_tbl)

# %%
fig, ax = plt.subplots(figsize=(12, 5))
sig = h_tbl["signal"].to_list()
x = np.arange(len(sig))
ax.bar(x - w / 2, h_tbl["Q1_net_bps"], w, label="Worst quintile (Q1)", color=COLORS["slate"])
ax.bar(x + w / 2, h_tbl["Q5_net_bps"], w, label="Best quintile (Q5)", color=COLORS["amber"])
for xi, (q1, q5, t) in enumerate(zip(h_tbl["Q1_net_bps"], h_tbl["Q5_net_bps"], h_tbl["Q5_net_t"])):
    ax.text(xi - w / 2, q1, f"{q1}", ha="center", va="bottom" if q1 >= 0 else "top", fontsize=9)
    ax.text(xi + w / 2, q5, f"{q5}\n(t={t})", ha="center", va="bottom" if q5 >= 0 else "top", fontsize=9)
ax.axhline(0, lw=0.8, color="grey")
ax.set_xticks(x)
ax.set_xticklabels(sig)
ax.set_xlabel("Signal: lookback - skip, in months (x-0 includes the latest month, x-1 skips it)")
ax.set_ylabel("Net of market, bps / month")
add_message_title(
    ax,
    "Extreme quintiles net of the universe, by lookback",
    subtitle="Q5 is labelled with its t-statistic: the long-only tilt is the tradable number",
)
ax.legend(frameon=False, loc="best")
ax.margins(y=0.25)
show_with_alt(
    fig,
    "A grouped bar chart over seven momentum signals (1-0, 3-0, 3-1, 6-0, 6-1, 12-0 and "
    "12-1, as lookback-skip in months). "
    "For each, the worst quintile (slate) and best quintile (amber) are plotted as monthly "
    "returns net of the equal-weight universe, in basis points; the best quintile is "
    "labelled with its t-statistic.",
)

# %% [markdown]
# **Read it.** Compare each pair with and without the skip. The positive tilt
# comes **only from the latest month**: 1-0 is positive and significant, 3-0 is
# positive only because it contains that month, and 3-1, which drops it, is about
# zero. Once the latest month is skipped and the lookback reaches six months, past
# winners **lag** the market (6-1 and 12-1 are both about −55 bps, |t| above 2).
# Including the latest month (6-0, 12-0) blends the two and dilutes the reversal.
#
# So there are two separate footprints, not one effect that changes sign with the
# horizon: **one-month continuation**, which is what the price-limit mechanism
# predicts, and a **reversal of longer-run winners**, consistent with flow-driven
# runs that overshoot. In the US the short end usually *reverses*, so neither is a
# copy of the US result. Section 6 asks whether either could survive costs.

# %% [markdown]
# ## 6. One feasibility check: how fast does the signal turn over?
#
# Costs are decided by turnover, and turnover by how much the ranking changes month to
# month. Iranian round-trip costs (commissions plus taxes) are roughly 1–1.5%, far
# above US ETF costs, so turnover matters even more here. We measure the
# month-over-month Spearman rank autocorrelation of each signal on the eligible names.

# %%
def rank_autocorr(df: pl.DataFrame, signal: str) -> float:
    s = (
        df.filter(pl.col("trade_days") >= MIN_TRADE_DAYS)
        .select("timestamp", "symbol", signal)
        .drop_nulls(signal)
    )
    months = s["timestamp"].unique().sort().to_list()
    s = s.with_columns(mi=pl.col("timestamp").replace_strict({t: i for i, t in enumerate(months)}, return_dtype=pl.Int32))
    prev = s.select("symbol", pl.col(signal).alias("prev"), (pl.col("mi") + 1).alias("mi"))
    pairs = (
        s.join(prev, on=["symbol", "mi"])
        .filter(pl.len().over("mi") >= MIN_NAMES)
        .with_columns(
            r_curr=pl.col(signal).rank("average").over("mi"),
            r_prev=pl.col("prev").rank("average").over("mi"),
        )
    )
    return pairs.group_by("mi").agg(rho=pl.corr("r_curr", "r_prev"))["rho"].mean()


for lb, sk in horizons:
    name = f"mom_{lb}_{sk}"
    rho = rank_autocorr(add_momentum(monthly, lb, sk, name), name)
    print(f"{lb:>2}-{sk} momentum: mean month-over-month rank autocorrelation {rho:.3f}")

# %% [markdown]
# ## 7. What the EDA established, and what comes next
#
# What it established, and what it did **not**:
#
# - The classic **12-1 momentum is reversed** on Iranian stocks: the top quintile lags
#   the market, in both eras, at the t-statistic printed in section 3. A long-only
#   investor would, if anything, *avoid* last year's biggest winners.
# - **One-month continuation** is the only positive footprint, with the sign the
#   price-limit mechanism predicts. It comes entirely from the latest month: skip that
#   month and longer lookbacks show reversal instead. All of this is **before costs**.
# - Feasibility cuts against the short horizon: the 1-month signal's rank
#   autocorrelation is about zero, so the portfolio turns over almost completely each
#   month. A tilt of around 50 bps a month is smaller than a typical 1–1.5% round trip,
#   and stocks in a buy queue at the limit often cannot be bought at all. The 12-1
#   signal is persistent and cheap to trade, but its tilt is negative, so it is useful
#   as an *avoid* filter rather than a buy signal.
#
# Nothing here is a backtest. Before trusting any of it, the rest of the chapter's
# discipline applies, plus a few Iran-specific items:
#
# - **Freeze the setup** (§6.3) and **validate walk-forward** (§6.5).
# - **Costs**: subtract realistic round-trip costs, and model the price limits: a
#   stock in a buy queue at the limit often *cannot be bought* at the close we used.
#   That alone can erase short-horizon continuation on paper.
# - **Liquidity**: repeat the sort on the more liquid half of the universe (by traded
#   value), where the result would actually be tradable at size.
# - **Survivorship**: rebuild the universe with delisted names before trusting levels.
#
# ## Exercises
#
# 1. Move `ERA_SPLIT` (2016, 2020) and see how stable the era result is.
# 2. Raise `MIN_TRADE_DAYS` to 15 and add a traded-value filter. Does the tilt survive
#    in liquid names?
# 3. Sort within industry (`industry` column) to separate stock momentum from
#    industry momentum (exporters vs. domestic names).
# 4. Replace the equal-weight benchmark with the TEDPIX index.
