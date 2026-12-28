"""Guards for the CME futures session-completeness rule.

The defect these protect against is silent: a session whose daily bars exist for
every product, and are each built from a third of the session's hours. Counting
products finds nothing wrong with it, so without these tests a regression in the
rule would simply stop reporting damaged sessions and nothing would fail.
"""

from __future__ import annotations

from datetime import date

import polars as pl
import pytest

from case_studies.utils.session_quality import (
    classify_sessions,
    incomplete_sessions,
    session_coverage,
)


def _panel(rows: list[tuple[str, str, int]]) -> pl.DataFrame:
    """Build a minimal front-month panel: (session_date, product, bar_count)."""
    return pl.DataFrame(
        {
            "session_date": [date.fromisoformat(r[0]) for r in rows],
            "product": [r[1] for r in rows],
            "tenor": [0] * len(rows),
            "bar_count": [r[2] for r in rows],
        },
        schema_overrides={"tenor": pl.Int8, "bar_count": pl.UInt32},
    )


def test_named_holidays_get_their_own_class() -> None:
    """A holiday is compared against itself, not against a generic bucket.

    Most US federal holidays trade a full session at CME, so a shared "holiday"
    class would have a normal median and a near-closed New Year's Day would read
    as damage.
    """
    classes = classify_sessions(date(2013, 1, 1), date(2014, 12, 31))
    assert classes[date(2013, 1, 1)] == "NewYear'sDay"
    assert classes[date(2013, 3, 29)] == "GoodFriday"
    assert classes[date(2013, 12, 26)] == "ChristmasDay+1"
    assert classes[date(2013, 6, 12)] == "regular"


def test_coverage_is_relative_to_the_product_not_the_panel() -> None:
    """Sector session lengths differ, so a global bar count cannot judge them.

    A grain trading its usual 19 hours and an index trading its usual 23 are both
    complete; scored against one global expectation one of them looks broken.
    """
    rows = [(f"2013-06-{d:02d}", p, b) for d in range(3, 15) for p, b in (("ZC", 19), ("ES", 23))]
    cov = session_coverage(_panel(rows))
    assert cov.filter(pl.col("product") == "ZC")["coverage"].to_list() == pytest.approx([1.0] * 12)
    assert cov.filter(pl.col("product") == "ES")["coverage"].to_list() == pytest.approx([1.0] * 12)


def test_whole_panel_hour_collapse_is_reported() -> None:
    """The failure mode the rule exists for: every product present, all short."""
    products = [f"P{i}" for i in range(20)]
    rows = [
        (f"2013-06-{d:02d}", p, 23)
        for d in list(range(3, 8)) + list(range(10, 15)) + list(range(17, 22))
        for p in products
    ]
    rows += [("2013-06-24", p, 8) for p in products]  # the damaged session
    flagged = incomplete_sessions(_panel(rows))
    assert flagged["session_date"].to_list() == [date(2013, 6, 24)]
    assert flagged["median_coverage"][0] == pytest.approx(8 / 23, abs=0.01)


def test_a_holiday_short_session_is_not_reported() -> None:
    """Good Friday is short every year; that is the exchange, not missing data."""
    products = [f"P{i}" for i in range(20)]
    rows = []
    for regular_day in ("2013-06-03", "2013-06-04", "2014-06-03", "2014-06-04"):
        rows += [(regular_day, p, 23) for p in products]
    # Good Friday in three successive years, consistently short.
    for good_friday in ("2013-03-29", "2014-04-18", "2015-04-03"):
        rows += [(good_friday, p, 8) for p in products]
    flagged = incomplete_sessions(_panel(rows))
    assert flagged.is_empty(), flagged


def test_skeleton_sessions_are_not_judged() -> None:
    """Too few products quoted to read a median; min_products holds it back."""
    rows = [(f"2013-06-{d:02d}", f"P{i}", 23) for d in range(3, 15) for i in range(20)]
    rows += [("2013-06-17", f"P{i}", 2) for i in range(5)]
    flagged = incomplete_sessions(_panel(rows), min_products=15)
    assert flagged.is_empty()
    assert not incomplete_sessions(_panel(rows), min_products=4).is_empty()


def test_missing_columns_raise_rather_than_pass_silently() -> None:
    bad = pl.DataFrame({"session_date": [date(2013, 6, 3)], "product": ["ES"]})
    with pytest.raises(ValueError, match="bar_count"):
        session_coverage(bad, tenor=None)
