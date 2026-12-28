"""Session completeness for the CME futures panel.

A daily bar can exist and still be built from a fraction of its session's hours.
Counting products present on a date therefore does not establish that the date is
usable: on 2020-02-28 all 30 products are quoted and the front-month grains carry
6 hourly bars against their usual 19.

Telling a damaged session from a genuinely short one takes two tests, because
neither alone is enough.

The first is the exchange schedule. ``exchange_calendars`` marks the day after
Thanksgiving and July 3rd as early closes, so those are compared against their own
kind rather than against a full session, and they come out at full coverage. Each
session is also compared against its own product, whose normal session length
differs by sector (near-24h products ~23 bars, grains ~19, livestock ~6).

The second is the holiday calendar, and it is needed because the published
early-close list is incomplete: CMES marks neither Good Friday nor New Year's Day,
and the sessions around Christmas and New Year come out at 0.478 coverage - the
same figure as 2014-09-26, which is a genuine feed failure. Anniversary matching
cannot separate them either, since Easter moves by up to a month between years. So
holidays come from ``pandas.tseries.holiday``, the same source
``01_feasibility_analysis`` already uses for Good Friday, and the sessions either
side of one are classed with their own kind.

This measures hours, and it is one gate of two. The breadth floor and the tenor
shape test in ``01_feasibility_analysis`` catch a clearing venue dropping out, as
on 2014-06-13, where whole sectors vanish and the products that remain are
complete - that session's median coverage is healthy and this rule does not flag
it, correctly. This rule catches the opposite shape: every product present, every
product short, as on 2020-02-28. Neither gate subsumes the other, and a session
needs to pass both.
"""

from __future__ import annotations

from datetime import date

import exchange_calendars as xcals
import pandas as pd
import polars as pl
from pandas.tseries.holiday import GoodFriday, USFederalHolidayCalendar

__all__ = [
    "DEFAULT_MIN_COVERAGE",
    "DEFAULT_MIN_PRODUCTS",
    "classify_sessions",
    "session_coverage",
    "incomplete_sessions",
    "check_declared_exclusions",
]

# A session holding at most half of what its product normally trades that day.
DEFAULT_MIN_COVERAGE = 0.5
# How many products must be quoted for a session to be judged at all. Below this
# the session is a holiday skeleton and its median says little.
DEFAULT_MIN_PRODUCTS = 15
# Classes with fewer peers than this fall back to the regular-session expectation.
# Thirteen years hold at most thirteen of any one holiday, and fewer when it falls
# at a weekend, so this has to stay low or a holiday ends up judged against an
# ordinary session - which is the mistake it exists to prevent.
_MIN_CLASS_PEERS = 3
# Sessions this many days either side of a named holiday get their own class: the
# 26th of December trades like the 26th of December, not like an ordinary Tuesday.
_HOLIDAY_WINDOW_DAYS = 1


def classify_sessions(first: date, last: date, *, calendar_id: str = "CMES") -> dict[date, str]:
    """Label every date in the range by the kind of session the schedule implies.

    A named holiday becomes its own class - ``GoodFriday``, ``NewYearsDay`` - and
    the days either side become ``<name>+1`` and ``<name>-1``, so the 26th of
    December is compared against other 26ths of December. Classing by a generic
    "holiday" bucket does not work: most US federal holidays are ordinary
    full-length sessions at CME, Columbus Day and Veterans Day among them, so the
    bucket's median would be a normal session and a near-closed New Year's Day
    would read as damage.

    Only published sources are used. No date is classed by how its data looks, or
    the rule would excuse the very gaps it exists to find.
    """
    lo, hi = pd.Timestamp(first), pd.Timestamp(last)
    named = USFederalHolidayCalendar().holidays(lo, hi, return_name=True)
    named = pd.concat([named, pd.Series("GoodFriday", index=GoodFriday.dates(lo, hi))]).sort_index()

    classes: dict[date, str] = {}
    for ts, name in named.items():
        key = str(name).replace(" ", "")
        classes[ts.date()] = key
        for offset in range(1, _HOLIDAY_WINDOW_DAYS + 1):
            for sign, suffix in ((offset, "+"), (-offset, "-")):
                neighbour = (ts + pd.Timedelta(days=sign)).date()
                classes.setdefault(neighbour, f"{key}{suffix}{offset}")

    cal = xcals.get_calendar(calendar_id)
    for ts in cal.early_closes:
        d = ts.date()
        if first <= d <= last:
            classes.setdefault(d, "early_close")

    # Every date in the range carries a class, so a caller cannot silently get
    # nothing back for an ordinary session and read it as unclassified.
    for ts in pd.date_range(lo, hi, freq="D"):
        classes.setdefault(ts.date(), "regular")

    return classes


def session_coverage(
    panel: pl.DataFrame,
    *,
    calendar_id: str = "CMES",
    tenor: int | None = 0,
) -> pl.DataFrame:
    """Add ``session_class``, ``expected_bars`` and ``coverage`` to a daily panel.

    ``coverage`` is ``bar_count`` over the median ``bar_count`` of the same
    product on sessions of the same class, so 1.0 means a normal session for that
    product and 0.3 means it holds under a third of its usual hours.
    """
    required = {"session_date", "product", "bar_count"}
    missing = required - set(panel.columns)
    if missing:
        raise ValueError(f"panel is missing {sorted(missing)}")

    df = panel if tenor is None else panel.filter(pl.col("tenor") == tenor)
    if df.is_empty():
        raise ValueError("panel holds no rows for the requested tenor")

    dates = df["session_date"]
    classes = classify_sessions(dates.min(), dates.max(), calendar_id=calendar_id)
    df = df.with_columns(
        pl.col("session_date").replace_strict(classes, default="regular").alias("session_class")
    )

    # Expected length per product and class, with a fallback for thin classes:
    # a class seen only a handful of times cannot establish its own norm.
    by_class = df.group_by("product", "session_class").agg(
        pl.col("bar_count").median().alias("class_median"),
        pl.len().alias("class_peers"),
    )
    by_product = (
        df.filter(pl.col("session_class") == "regular")
        .group_by("product")
        .agg(pl.col("bar_count").median().alias("regular_median"))
    )

    return (
        df.join(by_class, on=["product", "session_class"], how="left")
        .join(by_product, on="product", how="left")
        .with_columns(
            pl.when(pl.col("class_peers") >= _MIN_CLASS_PEERS)
            .then(pl.col("class_median"))
            .otherwise(pl.col("regular_median"))
            .alias("expected_bars")
        )
        .with_columns((pl.col("bar_count") / pl.col("expected_bars")).alias("coverage"))
        .drop("class_median", "class_peers", "regular_median")
    )


def incomplete_sessions(
    panel: pl.DataFrame,
    *,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    min_products: int = DEFAULT_MIN_PRODUCTS,
    calendar_id: str = "CMES",
    tenor: int | None = 0,
) -> pl.DataFrame:
    """Sessions whose *median* product coverage falls below ``min_coverage``.

    The median is the criterion rather than a count of thin products, because the
    two disagree exactly where it matters. The sessions around Christmas and New
    Year have a dozen products below half their usual hours while the panel median
    stays at 0.83 to 1.0 - individual contracts going quiet in a holiday week. A
    feed failure takes the whole panel down together: 0.23 on 2014-09-23, 0.35 on
    2020-02-28, 0.48 on 2014-09-26. Counting thin products cannot separate those;
    the median can.

    ``n_thin`` is still reported, since a session with a low median and few thin
    products would mean something different and should be looked at.

    Returns one row per failing session, worst coverage first.
    """
    cov = session_coverage(panel, calendar_id=calendar_id, tenor=tenor)
    return (
        cov.with_columns((pl.col("coverage") < min_coverage).alias("thin"))
        .group_by("session_date", "session_class")
        .agg(
            pl.col("thin").sum().alias("n_thin"),
            pl.len().alias("n_products"),
            pl.col("coverage").median().round(3).alias("median_coverage"),
        )
        .filter((pl.col("median_coverage") < min_coverage) & (pl.col("n_products") >= min_products))
        .sort("median_coverage")
    )


def check_declared_exclusions(
    panel: pl.DataFrame,
    declared: list[date] | list[str],
    *,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    min_products: int = DEFAULT_MIN_PRODUCTS,
    calendar_id: str = "CMES",
    tenor: int | None = 0,
) -> dict[str, list[date]]:
    """Compare ``universe.excluded_sessions`` against what the data shows.

    This is a guard, not a fix. It never edits the declared list: a session that
    the rule flags and the config does not is a decision about the strategy's
    eligibility rules, and silently dropping or adding a decision date would
    change every downstream artifact hash without anyone choosing to.
    """
    declared_dates = sorted(
        d if isinstance(d, date) else date.fromisoformat(str(d)) for d in declared
    )
    flagged = sorted(
        incomplete_sessions(
            panel,
            min_coverage=min_coverage,
            min_products=min_products,
            calendar_id=calendar_id,
            tenor=tenor,
        )["session_date"].to_list()
    )
    return {
        "flagged": flagged,
        "declared": declared_dates,
        "flagged_not_declared": [d for d in flagged if d not in declared_dates],
        "declared_not_flagged": [d for d in declared_dates if d not in flagged],
    }
