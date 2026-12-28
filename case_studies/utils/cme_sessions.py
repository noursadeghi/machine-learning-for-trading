"""Expected CME sessions and an observation ledger, kept as separate objects.

``case_studies/cme_futures/02_labels.py`` deletes ``universe.excluded_sessions``
before it shifts forward returns. A shift counts surviving rows, so a deleted
session disappears from time itself: ES on 2020-02-21 should end its five-session
label on 2020-02-28 (-10.49%), and instead ends on 2020-03-02 (-7.98%).

The cause is one list doing three jobs: which sessions *exist*, which prices are
*trustworthy*, and whether the strategy may *rebalance*. This module separates the
first two.

- ``expected_sessions`` is the clock. It lists every session the exchange calendar
  says a listed product should have, whether or not a price was observed. A
  missing observation keeps its row and its ordinal, so it never compresses time.
- ``observation_ledger`` describes what was seen in each of those slots. A
  product's own data quality (``product_state``) and the declared research
  quarantine of the date (``session_quarantined``) are separate columns, because
  whether one implies the other is a policy decision this module does not take.

``session_quality.py`` remains the retrospective diagnostic. Its full-sample
medians use later sessions to judge earlier ones, so they are not reused here:
the partial-session norm is built from prior sessions of the same product only.

One calendar (``CMES``) stands in for all products. Grains and livestock do not
trade on many of its holiday early closes, so those slots read as ``missing``, and
the session after a holiday reads as ``partial`` when it is short by schedule.
A non-ok ``product_state`` is therefore a measurement, not proof of a feed fault.

Nothing consumes this module yet. It records facts and decides no eligibility.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

import exchange_calendars as xcals
import polars as pl
import yaml

__all__ = [
    "NORM_MIN_PRIOR",
    "NORM_WINDOW",
    "PARTIAL_FRACTION",
    "expected_sessions",
    "load_quarantines",
    "observation_ledger",
    "off_calendar_observations",
]

# A session holding less than half of its product's normal length is partial.
PARTIAL_FRACTION = 0.5
# Normal length is the median bar_count of this many previous observed sessions.
NORM_WINDOW = 60
# Fewer prior observations than this cannot establish a norm.
NORM_MIN_PRIOR = 20

_KEY = ["product", "session_date"]
# exchange_calendars snaps its bounds to sessions, so build it with slack.
_CALENDAR_SLACK = timedelta(days=14)


def _as_date(value: date | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _require(frame: pl.DataFrame, columns: Iterable[str], name: str) -> None:
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{name} is missing {sorted(missing)}")


def _require_unique(frame: pl.DataFrame, name: str) -> None:
    duplicated = frame.select(_KEY).is_duplicated().sum()
    if duplicated:
        raise ValueError(f"{name} holds {duplicated} rows with a repeated (product, session_date)")


def _calendar_sessions(first: date, last: date, calendar_id: str) -> pl.DataFrame:
    cal = xcals.get_calendar(calendar_id, start=first - _CALENDAR_SLACK, end=last + _CALENDAR_SLACK)
    early = {ts.date() for ts in cal.early_closes}
    days = [d for d in (ts.date() for ts in cal.sessions) if first <= d <= last]
    return pl.DataFrame(
        {
            "session_date": days,
            "calendar_status": ["early_close" if d in early else "open" for d in days],
        },
        schema={"session_date": pl.Date, "calendar_status": pl.String},
    )


def expected_sessions(
    panel: pl.DataFrame,
    *,
    first: date | str,
    last: date | str,
    calendar_id: str = "CMES",
) -> pl.DataFrame:
    """One row per (product, expected session) between ``first`` and ``last``.

    A product is expected on every session the exchange calendar marks open, from
    its first observed ``session_date`` in ``panel`` onwards. Whether that session
    was observed does not matter: an absent observation keeps its row and ordinal.

    ``ordinal`` counts expected sessions per product from 0. A closed date has no
    row and consumes no ordinal; an early close has one row and consumes one.

    ``schedule_known_at`` is always null. The calendar does not say when a closure
    was announced, and no value is invented for it.

    Observations on dates the calendar marks closed are not in this frame. Read
    them with ``off_calendar_observations``.
    """
    _require(panel, _KEY, "panel")
    first, last = _as_date(first), _as_date(last)
    if first > last:
        raise ValueError(f"first ({first}) is after last ({last})")

    listed = panel.group_by("product").agg(pl.col("session_date").min().alias("_listed"))
    sessions = _calendar_sessions(first, last, calendar_id)
    return (
        listed.join(sessions, how="cross")
        .filter(pl.col("session_date") >= pl.col("_listed"))
        .sort(_KEY)
        .with_columns(
            pl.int_range(pl.len(), dtype=pl.Int64).over("product").alias("ordinal"),
            pl.lit(None, dtype=pl.Datetime("us", "UTC")).alias("schedule_known_at"),
        )
        .select("product", "session_date", "ordinal", "calendar_status", "schedule_known_at")
    )


def observation_ledger(
    panel: pl.DataFrame,
    index: pl.DataFrame,
    *,
    quarantines: Iterable[date | str],
) -> pl.DataFrame:
    """Describe the front-month observation in every slot of ``index``.

    Returns exactly one row per row of ``index``. ``observed`` is true when
    ``panel`` holds a tenor-0 row for that (product, session_date).

    ``product_state`` describes the product's own data, in this order:

    - ``missing``: no front-month row (``reason="absent"``).
    - ``invalid_price``: ``adj_close`` or ``raw_close`` is null or <= 0.
    - ``ok`` with ``reason="norm_warmup"``: fewer than ``NORM_MIN_PRIOR`` earlier
      observed sessions of this product with the same ``calendar_status``.
    - ``partial``: ``bar_count`` below ``PARTIAL_FRACTION`` of the median
      ``bar_count`` of the previous ``NORM_WINDOW`` observed sessions of the same
      product and ``calendar_status``. The current and later sessions are never
      part of that median.
    - ``ok`` otherwise.

    ``session_quarantined`` is independent of ``product_state``: it is true for
    every product on a date in ``quarantines``. ``reason`` and ``source`` name the
    product's own finding first; ``declared_quarantine`` from ``setup.yaml`` is
    used only when the product itself has nothing to report. A plain ``ok`` row
    has a null ``reason`` and ``source="panel"``.
    """
    _require(panel, [*_KEY, "tenor", "bar_count", "adj_close", "raw_close"], "panel")
    _require(index, [*_KEY, "ordinal", "calendar_status"], "index")
    _require_unique(index, "index")

    front = panel.filter(pl.col("tenor") == 0).select(
        *_KEY, "bar_count", "adj_close", "raw_close", pl.lit(True).alias("observed")
    )
    _require_unique(front, "front-month panel")
    if front["bar_count"].null_count():
        raise ValueError("front-month panel holds a null bar_count")

    slots = index.select(*_KEY, "ordinal", "calendar_status").join(
        front, on=_KEY, how="left", validate="1:1"
    )

    # The norm is computed over observed sessions only, shifted by one so that a
    # session is judged solely by the sessions before it.
    peers = ["product", "calendar_status"]
    norms = (
        slots.filter(pl.col("observed").fill_null(False))
        .sort([*peers, "session_date"])
        .with_columns(
            pl.int_range(pl.len(), dtype=pl.Int64).over(peers).alias("_prior"),
            pl.col("bar_count")
            .cast(pl.Float64)
            .shift(1)
            .rolling_median(window_size=NORM_WINDOW, min_samples=NORM_MIN_PRIOR)
            .over(peers)
            .alias("_norm"),
        )
        .select(*_KEY, "_prior", "_norm")
    )

    quarantined = sorted({_as_date(d) for d in quarantines})
    observed = pl.col("observed")
    null_close = pl.col("adj_close").is_null() | pl.col("raw_close").is_null()
    nonpositive = (pl.col("adj_close") <= 0) | (pl.col("raw_close") <= 0)
    warmup = pl.col("_prior") < NORM_MIN_PRIOR
    partial = pl.col("bar_count").cast(pl.Float64) < PARTIAL_FRACTION * pl.col("_norm")

    ledger = (
        slots.join(norms, on=_KEY, how="left", validate="1:1")
        .with_columns(
            observed.fill_null(False),
            pl.col("session_date")
            .is_in(pl.Series(quarantined, dtype=pl.Date).implode())
            .alias("session_quarantined"),
        )
        .with_columns(
            pl.when(~observed)
            .then(pl.lit("missing"))
            .when(null_close | nonpositive)
            .then(pl.lit("invalid_price"))
            .when(warmup)
            .then(pl.lit("ok"))
            .when(partial)
            .then(pl.lit("partial"))
            .otherwise(pl.lit("ok"))
            .alias("product_state"),
            pl.when(~observed)
            .then(pl.lit("absent"))
            .when(null_close)
            .then(pl.lit("null_close"))
            .when(nonpositive)
            .then(pl.lit("nonpositive_close"))
            .when(warmup)
            .then(pl.lit("norm_warmup"))
            .when(partial)
            .then(pl.lit("bars_below_half_of_product_norm"))
            .when(pl.col("session_quarantined"))
            .then(pl.lit("declared_quarantine"))
            .otherwise(pl.lit(None, dtype=pl.String))
            .alias("reason"),
        )
        .with_columns(
            pl.when(pl.col("reason") == "absent")
            .then(pl.lit("calendar"))
            .when(pl.col("reason") == "declared_quarantine")
            .then(pl.lit("setup.yaml"))
            .otherwise(pl.lit("panel"))
            .alias("source")
        )
    )
    return ledger.sort(_KEY).select(
        "product",
        "session_date",
        "ordinal",
        "observed",
        "bar_count",
        "product_state",
        "session_quarantined",
        "reason",
        "source",
    )


def off_calendar_observations(panel: pl.DataFrame, index: pl.DataFrame) -> pl.DataFrame:
    """Observed (product, session_date) pairs that have no row in ``index``.

    Every tenor in ``panel`` counts, and each pair is returned once. When ``index``
    was built from the same ``panel`` over the same date range, these are
    observations on dates the calendar marks closed. Pairs outside the range
    ``index`` covers are returned too, so pass matching ranges.
    """
    _require(panel, _KEY, "panel")
    _require(index, _KEY, "index")
    return panel.select(_KEY).unique().join(index.select(_KEY), on=_KEY, how="anti").sort(_KEY)


def load_quarantines(setup_path: str | Path) -> list[date]:
    """Read ``universe.excluded_sessions`` from a case study's ``setup.yaml``.

    Raises ``ValueError`` when the key is absent or does not hold a list, so a
    renamed or deleted key cannot pass as "no quarantines".
    """
    setup = yaml.safe_load(Path(setup_path).read_text())
    universe = setup.get("universe") if isinstance(setup, dict) else None
    if not isinstance(universe, dict) or "excluded_sessions" not in universe:
        raise ValueError(f"{setup_path} has no universe.excluded_sessions")
    declared = universe["excluded_sessions"]
    if not isinstance(declared, list):
        raise ValueError(f"{setup_path}: universe.excluded_sessions is not a list")
    return [_as_date(d) for d in declared]
