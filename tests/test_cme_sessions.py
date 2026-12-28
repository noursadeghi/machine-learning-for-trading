"""Guards for the CME expected-session index and observation ledger.

The defect these protect against is silent: a missing or quarantined session
that is removed from the timeline, so a fixed-horizon shift quietly reaches one
session further than it claims. The index must keep every expected slot, and the
ledger must describe each slot without using information from later sessions.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import polars as pl
import pytest

from case_studies.utils.cme_sessions import (
    NORM_MIN_PRIOR,
    expected_sessions,
    load_quarantines,
    observation_ledger,
    off_calendar_observations,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SETUP_PATH = REPO_ROOT / "case_studies" / "cme_futures" / "config" / "setup.yaml"
DAILY_DIR = REPO_ROOT / "data" / "futures" / "market" / "continuous" / "daily"
DEV_FIRST = date(2011, 1, 3)
DEV_LAST = date(2023, 12, 29)

real_data = pytest.mark.skipif(not DAILY_DIR.exists(), reason="CME daily panel is absent")


def _panel(rows: list[tuple[str | date, str, int]]) -> pl.DataFrame:
    """Build a minimal front-month panel: (session_date, product, bar_count)."""
    return pl.DataFrame(
        {
            "session_date": [
                r[0] if isinstance(r[0], date) else date.fromisoformat(r[0]) for r in rows
            ],
            "product": [r[1] for r in rows],
            "tenor": [0] * len(rows),
            "bar_count": [r[2] for r in rows],
            "adj_close": [100.0] * len(rows),
            "raw_close": [100.0] * len(rows),
        },
        schema_overrides={"tenor": pl.Int8, "bar_count": pl.UInt32},
    )


def _open_days(first: date, last: date) -> list[date]:
    """Calendar sessions with status ``open`` in the range."""
    seed = _panel([(first, "ES", 23)])
    index = expected_sessions(seed, first=first, last=last)
    return index.filter(pl.col("calendar_status") == "open")["session_date"].to_list()


def _row(frame: pl.DataFrame, product: str, day: date) -> dict:
    hit = frame.filter((pl.col("product") == product) & (pl.col("session_date") == day))
    assert hit.height == 1, (product, day, hit.height)
    return hit.row(0, named=True)


def _nth_after(index: pl.DataFrame, product: str, day: date, n: int) -> date:
    start = _row(index, product, day)["ordinal"]
    hit = index.filter((pl.col("product") == product) & (pl.col("ordinal") == start + n))
    assert hit.height == 1
    return hit["session_date"][0]


@pytest.fixture(scope="module")
def dev_panel() -> pl.DataFrame:
    """The development panel. The loader call is bounded so the holdout stays sealed."""
    from data.futures.loader import load_cme_futures

    return load_cme_futures(start_date="2011-01-03", end_date="2023-12-29")


@pytest.fixture(scope="module")
def dev_index(dev_panel: pl.DataFrame) -> pl.DataFrame:
    return expected_sessions(dev_panel, first=DEV_FIRST, last=DEV_LAST)


@pytest.fixture(scope="module")
def dev_ledger(dev_panel: pl.DataFrame, dev_index: pl.DataFrame) -> pl.DataFrame:
    return observation_ledger(dev_panel, dev_index, quarantines=load_quarantines(SETUP_PATH))


def test_removing_an_open_observation_moves_no_ordinal() -> None:
    """A missing price must not compress time."""
    first, last = date(2013, 6, 3), date(2013, 6, 28)
    panel = _panel([(d, "ES", 23) for d in _open_days(first, last)])
    before = expected_sessions(panel, first=first, last=last)
    gapped = panel.filter(pl.col("session_date") != date(2013, 6, 12))
    after = expected_sessions(gapped, first=first, last=last)
    assert before.equals(after)
    assert _row(after, "ES", date(2013, 6, 12))["ordinal"] == 7


def test_closed_date_consumes_no_ordinal_and_early_close_consumes_one() -> None:
    """Christmas 2013 is closed; Christmas Eve is an early close."""
    panel = _panel([("2013-12-20", "ES", 23)])
    index = expected_sessions(panel, first=date(2013, 12, 20), last=date(2013, 12, 27))
    assert index.select("session_date", "ordinal", "calendar_status").rows() == [
        (date(2013, 12, 20), 0, "open"),
        (date(2013, 12, 23), 1, "open"),
        (date(2013, 12, 24), 2, "early_close"),
        (date(2013, 12, 26), 3, "open"),
        (date(2013, 12, 27), 4, "open"),
    ]
    assert index["schedule_known_at"].null_count() == index.height


@real_data
@pytest.mark.production_extract
def test_es_five_sessions_after_2020_02_21_is_the_quarantined_friday(dev_index) -> None:
    assert _nth_after(dev_index, "ES", date(2020, 2, 21), 5) == date(2020, 2, 28)


@real_data
@pytest.mark.production_extract
def test_zn_five_sessions_after_2014_09_19_crosses_the_outage(dev_index) -> None:
    assert _nth_after(dev_index, "ZN", date(2014, 9, 19), 5) == date(2014, 9, 26)


@real_data
@pytest.mark.production_extract
def test_quarantine_is_independent_of_product_state_on_2020_02_28(dev_ledger) -> None:
    es = _row(dev_ledger, "ES", date(2020, 2, 28))
    assert es["product_state"] == "ok"
    assert es["session_quarantined"] is True
    zc = _row(dev_ledger, "ZC", date(2020, 2, 28))
    assert zc["product_state"] == "partial"
    assert zc["session_quarantined"] is True


@real_data
@pytest.mark.production_extract
def test_absent_products_on_2014_09_24_are_recorded_as_missing(dev_index, dev_ledger) -> None:
    day = dev_ledger.filter(pl.col("session_date") == date(2014, 9, 24))
    missing = day.filter(pl.col("product_state") == "missing")
    assert day.height == 29
    assert day["observed"].sum() == 10
    assert missing.height == 19
    assert set(missing["reason"]) == {"absent"}
    assert dev_index.filter(pl.col("product") == "RTY")["session_date"].min() == date(2017, 7, 10)


def test_partial_norm_ignores_later_sessions() -> None:
    """Lengthening later sessions must not reclassify an earlier one."""
    first, last = date(2013, 1, 2), date(2013, 12, 20)
    days = _open_days(first, last)[:200]
    judged = days[40]

    def ledger_with(later_bars: int) -> pl.DataFrame:
        rows = []
        for i, d in enumerate(days):
            bars = 20 if i < 40 else 15 if i == 40 else later_bars
            rows.append((d, "ES", bars))
        panel = _panel(rows)
        index = expected_sessions(panel, first=first, last=last)
        return observation_ledger(panel, index, quarantines=[])

    same = _row(ledger_with(20), "ES", judged)
    longer = _row(ledger_with(200), "ES", judged)
    assert same["product_state"] == "ok"
    assert same["reason"] is None
    assert longer == same


def test_norm_warmup_covers_the_first_observed_sessions() -> None:
    first, last = date(2013, 6, 3), date(2013, 8, 30)
    days = _open_days(first, last)[:30]
    panel = _panel([(d, "ES", 23) for d in days])
    index = expected_sessions(panel, first=first, last=last)
    ledger = observation_ledger(panel, index, quarantines=[]).filter(pl.col("observed"))
    reasons = ledger["reason"].to_list()
    assert reasons[:19] == ["norm_warmup"] * 19
    # The 20th session still has only 19 prior observations.
    assert reasons[NORM_MIN_PRIOR - 1] == "norm_warmup"
    assert reasons[NORM_MIN_PRIOR] is None


def test_off_calendar_observations_returns_a_row_on_a_closed_date() -> None:
    panel = _panel([("2013-12-23", "ES", 23), ("2013-12-25", "ES", 5), ("2013-12-26", "ES", 23)])
    index = expected_sessions(panel, first=date(2013, 12, 23), last=date(2013, 12, 26))
    off = off_calendar_observations(panel, index)
    assert off.rows() == [("ES", date(2013, 12, 25))]


@real_data
def test_real_frames_stay_inside_the_development_period(dev_panel, dev_index, dev_ledger) -> None:
    off = off_calendar_observations(dev_panel, dev_index)
    for frame in (dev_panel, dev_index, dev_ledger, off):
        assert frame.height > 0
        assert frame["session_date"].max() <= DEV_LAST
    assert dev_ledger.height == dev_index.height


def test_load_quarantines_raises_without_the_key_and_reads_four_dates(tmp_path: Path) -> None:
    bare = tmp_path / "setup.yaml"
    bare.write_text("universe:\n  n_products: 30\n")
    with pytest.raises(ValueError, match="excluded_sessions"):
        load_quarantines(bare)
    declared = load_quarantines(SETUP_PATH)
    assert len(declared) == 4
    assert all(isinstance(d, date) for d in declared)


def test_invalid_close_is_reported_even_during_warmup() -> None:
    panel = _panel([("2013-06-03", "ES", 23), ("2013-06-04", "ES", 23)]).with_columns(
        pl.when(pl.col("session_date") == date(2013, 6, 3))
        .then(0.0)
        .otherwise(pl.col("raw_close"))
        .alias("raw_close"),
        pl.when(pl.col("session_date") == date(2013, 6, 4))
        .then(None)
        .otherwise(pl.col("adj_close"))
        .alias("adj_close"),
    )
    index = expected_sessions(panel, first=date(2013, 6, 3), last=date(2013, 6, 4))
    ledger = observation_ledger(panel, index, quarantines=[])
    assert ledger["product_state"].to_list() == ["invalid_price", "invalid_price"]
    assert ledger["reason"].to_list() == ["nonpositive_close", "null_close"]


def test_duplicate_front_month_rows_raise() -> None:
    panel = _panel([("2013-06-03", "ES", 23), ("2013-06-03", "ES", 22)])
    index = expected_sessions(panel, first=date(2013, 6, 3), last=date(2013, 6, 3))
    with pytest.raises(ValueError, match="repeated"):
        observation_ledger(panel, index, quarantines=[])
