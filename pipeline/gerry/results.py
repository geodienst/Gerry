"""The House election of 2026 against the maps, from the winners alone.

The seats Democrats won on the maps in force match a range of uniform swings on the site's vote basis (the 2016+2020
presidential composite): the swings at which the enacted districts give exactly that many Democratic seats. At the
middle of that range the neutral maps give their own count, as on the vote slider (metrics.swing_point), and the
difference is what drawing the lines did in this election. This needs no vote counts, which take weeks to settle;
those come later, from certified results, as a separate layer.

Counting rules are those of metrics.seats_at_swing: a district counts for Democrats when its share plus the swing is
above one half. Seats are the House districts of the 44 states with more than one seat; the six single-seat states
are counted apart, as on the site.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from gerry.metrics import convolve, pmf_percentile, sample_percentile, seats_at_swing

WINNERS = ("D", "R", "I")       # Democrat, Republican, anyone else (an independent or a third party)
STATUSES = ("called", "uncalled")
COLUMNS = ["state", "district", "winner", "status", "as_of", "source"]


def matching_swings(shares, won: int) -> tuple[float | None, float | None] | None:
    """The uniform swings at which `shares` give exactly `won` Democratic districts, as (lo, hi): lo < swing <= hi.
    With the shares sorted from high to low as s1 >= s2 >= ..., at least k districts need swing > 0.5 - s_k, so
    exactly k needs 0.5 - s_k < swing <= 0.5 - s_(k+1). No districts has no lower bound (lo None), all districts no
    upper bound (hi None). None when no uniform swing gives exactly `won` (two districts with the same share)."""
    ordered = np.sort(np.asarray(shares, dtype=float))[::-1]
    n = ordered.size
    if not 0 <= won <= n:
        raise ValueError(f"won must lie in 0..{n}, got {won}")
    lo = None if won == 0 else float(0.5 - ordered[won - 1])
    hi = None if won == n else float(0.5 - ordered[won])
    if lo is not None and hi is not None and not lo < hi:
        return None
    return lo, hi


def midpoint(swings) -> float | None:
    """The middle of a range from matching_swings, or None when the range is open or empty."""
    if swings is None or swings[0] is None or swings[1] is None:
        return None
    return (swings[0] + swings[1]) / 2


def _range(swings, base: float) -> tuple[dict, dict]:
    """The swing range and the share range it means (base share plus swing), each with its middle."""
    lo, hi = swings if swings is not None else (None, None)
    mid = midpoint(swings)

    def shift(v):
        return None if v is None else base + v

    return {"lo": lo, "hi": hi, "mid": mid}, {"lo": shift(lo), "hi": shift(hi), "mid": shift(mid)}


def state_comparison(*, won: int | None, seats: int, enacted_shares, plan_shares: np.ndarray,
                     state_share: float) -> dict:
    """One state: the Democratic seats it elected (None while a race is uncalled), the swing and statewide share at
    which its enacted map gives that many, the neutral median and 90% band at the middle of that swing (the plans as
    rows), and the drawing effect, seats won minus that median. A state that elected one party only, or a seat count
    no uniform swing gives, has no middle and so no neutral count."""
    out = {"seats": seats, "won": won, "swing": None, "share": None, "neutral": None, "drawing": None, "note": None}
    if won is None:
        out["note"] = "pending"
        return out
    swings = matching_swings(enacted_shares, won)
    out["swing"], out["share"] = _range(swings, state_share)
    mid = out["swing"]["mid"]
    if mid is None:
        out["note"] = "one_party" if won in (0, seats) else "no_swing"
        return out
    counts = seats_at_swing(plan_shares, mid)
    median = sample_percentile(counts, 50)
    out["neutral"] = {"median": median, "p5": sample_percentile(counts, 5), "p95": sample_percentile(counts, 95)}
    out["drawing"] = won - median
    return out


def national_comparison(*, won: int, enacted_shares: Sequence, plan_shares: Sequence[np.ndarray],
                        base_share: float) -> dict:
    """The nation, from the Democratic districts won in the states with more than one seat: the swing and national
    share at which all enacted districts together give that many, and at its middle the neutral median and 90% band
    with the states convolved as independent (as metrics.swing_point), and the drawing effect."""
    swings = matching_swings(np.concatenate([np.asarray(s, dtype=float) for s in enacted_shares]), won)
    swing, share = _range(swings, base_share)
    out = {"won": won, "swing": swing, "share": share, "neutral": None, "drawing": None}
    if swing["mid"] is None:
        return out
    pmf = convolve([np.bincount(seats_at_swing(p, swing["mid"]), minlength=p.shape[1] + 1) for p in plan_shares])
    median = pmf_percentile(pmf, 50)
    out["neutral"] = {"median": median, "p5": pmf_percentile(pmf, 5), "p95": pmf_percentile(pmf, 95)}
    out["drawing"] = won - median
    return out


def read_house_results(path: Path, seats: Mapping[str, int]) -> pd.DataFrame:
    """The hand-kept table of winners: one row per district with its state, district number (01, 02, ...; 00 for a
    single-seat state), winner (D, R or I, empty while uncalled), status (called or uncalled), the date it was
    checked and the source. Every row is checked against `seats` (seats per state)."""
    table = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(table.columns) != COLUMNS:
        raise ValueError(f"{path}: columns must be {COLUMNS}, got {list(table.columns)}")
    for i, row in table.iterrows():
        where = f"{path}, row {i + 2}"
        if row["state"] not in seats:
            raise ValueError(f"{where}: unknown state {row['state']!r}")
        n = seats[row["state"]]
        allowed = {"00"} if n == 1 else {f"{k:02d}" for k in range(1, n + 1)}
        if row["district"] not in allowed:
            raise ValueError(f"{where}: {row['state']} has no district {row['district']!r}")
        if row["status"] not in STATUSES:
            raise ValueError(f"{where}: status must be one of {STATUSES}, got {row['status']!r}")
        if row["status"] == "called" and row["winner"] not in WINNERS:
            raise ValueError(f"{where}: a called race needs a winner in {WINNERS}, got {row['winner']!r}")
        if row["status"] == "uncalled" and row["winner"]:
            raise ValueError(f"{where}: an uncalled race has no winner yet, got {row['winner']!r}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["as_of"]):
            raise ValueError(f"{where}: as_of must be a date as YYYY-MM-DD, got {row['as_of']!r}")
    twice = table[table.duplicated(["state", "district"], keep=False)]
    if not twice.empty:
        first = twice.iloc[0]
        raise ValueError(f"{path}: {first['state']} district {first['district']} is listed twice")
    return table


def called_dem_seats(table: pd.DataFrame, state: str, seats: int) -> int | None:
    """Democratic seats a state elected, or None while any of its `seats` races is uncalled or missing."""
    rows = table[table["state"] == state]
    if len(rows) != seats or (rows["status"] != "called").any():
        return None
    return int((rows["winner"] == "D").sum())
