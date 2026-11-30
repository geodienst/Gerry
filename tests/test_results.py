"""The House result of 2026 against the maps (pipeline/gerry/results.py), with small examples worked by hand.

The comparison needs only who won each district. The seats Democrats won on the maps in force match a range of
uniform swings on the 2016+2020 composite; at that swing the neutral maps give their own seat count, and the
difference is what drawing the lines did in this election.
"""
from __future__ import annotations

import numpy as np
import pytest

from gerry import results as r

# --- matching_swings ------------------------------------------------------------------------------------------------
# Four districts with Democratic shares 0.60, 0.55, 0.45, 0.30. A district counts for Democrats when share + swing
# > 0.5 (metrics.seats_at_swing). Sorted from high to low: s1 = 0.60, s2 = 0.55, s3 = 0.45, s4 = 0.30.
# At least k seats when swing > 0.5 - s_k, so exactly k seats when 0.5 - s_k < swing <= 0.5 - s_(k+1).
SHARES = [0.45, 0.60, 0.30, 0.55]


def test_two_seats_match_swings_from_minus_5_to_plus_5_points():
    # exactly 2: 0.5 - 0.55 < swing <= 0.5 - 0.45, so (-0.05, +0.05]
    lo, hi = r.matching_swings(SHARES, 2)
    assert lo == pytest.approx(-0.05)
    assert hi == pytest.approx(0.05)


def test_one_seat_matches_minus_10_to_minus_5():
    # exactly 1: 0.5 - 0.60 < swing <= 0.5 - 0.55, so (-0.10, -0.05]
    assert r.matching_swings(SHARES, 1) == pytest.approx((-0.10, -0.05))


def test_no_seat_or_every_seat_is_open_on_one_side():
    # none: swing <= 0.5 - 0.60 = -0.10, with no lower bound; all four: swing > 0.5 - 0.30 = 0.20, no upper bound
    assert r.matching_swings(SHARES, 0) == (None, pytest.approx(-0.10))
    assert r.matching_swings(SHARES, 4) == (pytest.approx(0.20), None)


def test_seats_that_no_uniform_swing_gives_have_no_range():
    # shares 0.6, 0.5, 0.5: at least 2 seats and at least 3 seats both need swing > 0, so exactly 2 never happens
    assert r.matching_swings([0.6, 0.5, 0.5], 2) is None


def test_seats_out_of_range_are_an_error():
    with pytest.raises(ValueError):
        r.matching_swings(SHARES, 5)
    with pytest.raises(ValueError):
        r.matching_swings(SHARES, -1)


def test_a_swing_inside_the_range_gives_the_seats_back():
    lo, hi = r.matching_swings(SHARES, 2)
    for swing in (lo + 1e-9, (lo + hi) / 2, hi):
        assert int((np.array(SHARES) + swing > 0.5).sum()) == 2


# --- midpoint -------------------------------------------------------------------------------------------------------

def test_midpoint_of_a_closed_range_and_none_for_an_open_one():
    assert r.midpoint((-0.05, 0.05)) == pytest.approx(0.0)
    assert r.midpoint((None, -0.10)) is None
    assert r.midpoint((0.20, None)) is None
    assert r.midpoint(None) is None


# --- state_comparison -----------------------------------------------------------------------------------------------
# A state of 3 districts. Enacted shares 0.40, 0.42, 0.62 (state share 0.48). Four neutral plans:
#   plan A 0.30, 0.48, 0.66    plan B 0.44, 0.46, 0.54    plan C 0.35, 0.52, 0.57    plan D 0.47, 0.49, 0.48
ENACTED = [0.40, 0.42, 0.62]
PLANS = np.array([[0.30, 0.48, 0.66], [0.44, 0.46, 0.54], [0.35, 0.52, 0.57], [0.47, 0.49, 0.48]])


def test_state_won_one_seat_on_the_enacted_map():
    # exactly 1 on the enacted map: 0.5 - 0.62 < swing <= 0.5 - 0.42, so (-0.12, +0.08]; midpoint -0.02.
    # At a swing of -0.02 the plans give A: 0.28, 0.46, 0.64 -> 1; B: 0.42, 0.44, 0.52 -> 1; C: 0.33, 0.50, 0.55 -> 1
    # (0.50 does not count); D: 0.45, 0.47, 0.46 -> 0. Seats 1, 1, 1, 0: median 1 (sample_percentile, lower value
    # at a tie of two middles is not needed: the sorted counts are 0, 1, 1, 1 and the median is 1).
    out = r.state_comparison(won=1, seats=3, enacted_shares=ENACTED, plan_shares=PLANS, state_share=0.48)
    assert out["won"] == 1
    assert out["swing"] == pytest.approx({"lo": -0.12, "hi": 0.08, "mid": -0.02})
    assert out["share"] == pytest.approx({"lo": 0.36, "hi": 0.56, "mid": 0.46})
    assert out["neutral"]["median"] == 1
    assert out["drawing"] == 0


def test_state_won_all_seats_has_no_midpoint_and_no_neutral_count():
    out = r.state_comparison(won=3, seats=3, enacted_shares=ENACTED, plan_shares=PLANS, state_share=0.48)
    assert out["swing"]["mid"] is None
    assert out["neutral"] is None
    assert out["drawing"] is None
    assert out["note"] == "one_party"


def test_state_with_an_uncalled_race_waits():
    out = r.state_comparison(won=None, seats=3, enacted_shares=ENACTED, plan_shares=PLANS, state_share=0.48)
    assert out["note"] == "pending"
    assert out["neutral"] is None


# --- national_comparison --------------------------------------------------------------------------------------------
# Two states: the one above, and a 2-district state with enacted shares 0.70, 0.45 and plans [[0.60, 0.55],
# [0.65, 0.50]]. All five enacted shares from high to low: 0.70, 0.62, 0.45, 0.42, 0.40.


def test_national_seats_match_a_swing_and_the_neutral_median_at_it():
    # Democrats won 2 districts: 0.5 - 0.62 < swing <= 0.5 - 0.45, so (-0.12, +0.05], midpoint -0.035.
    # At -0.035: state 1 plans A 0.265, 0.445, 0.625 -> 1; B 0.405, 0.425, 0.505 -> 1; C 0.315, 0.485, 0.535 -> 1;
    # D 0.435, 0.455, 0.445 -> 0, so counts 1,1,1,0 (pmf [1, 3, 0, 0] / 4). State 2 plans 0.565, 0.515 -> 2;
    # 0.615, 0.465 -> 1, so pmf [0, 1, 1] / 2. Convolved: P(1) = 1/4 * 1/2 = 0.125, P(2) = 1/4 * 1/2 + 3/4 * 1/2
    # = 0.5, P(3) = 3/4 * 1/2 = 0.375. Cumulative 0.125, 0.625, 1: the median (50%) is 2, the 5th percentile 1,
    # the 95th 3.
    out = r.national_comparison(
        won=2, enacted_shares=[ENACTED, [0.70, 0.45]], plan_shares=[PLANS, np.array([[0.60, 0.55], [0.65, 0.50]])],
        base_share=0.50)
    assert out["swing"] == pytest.approx({"lo": -0.12, "hi": 0.05, "mid": -0.035})
    assert out["share"] == pytest.approx({"lo": 0.38, "hi": 0.55, "mid": 0.465})
    assert out["neutral"] == {"median": 2, "p5": 1, "p95": 3}
    assert out["drawing"] == 0


# --- read_house_results ---------------------------------------------------------------------------------------------

HEADER = "state,district,winner,status,as_of,source\n"


def test_reads_winners_and_counts_called_democratic_seats(tmp_path):
    path = tmp_path / "house.csv"
    path.write_text(HEADER + "XX,01,D,called,2026-11-04,https://example.org/xx\n"
                             "XX,02,R,called,2026-11-04,https://example.org/xx\n"
                             "XX,03,,uncalled,2026-11-04,https://example.org/xx\n", encoding="utf-8")
    table = r.read_house_results(path, seats={"XX": 3})
    assert r.called_dem_seats(table, "XX", 3) is None       # one race is not called yet
    table.loc[table["district"] == "03", ["winner", "status"]] = ["D", "called"]
    assert r.called_dem_seats(table, "XX", 3) == 2


@pytest.mark.parametrize("rows, message", [
    ("XX,01,D,called,2026-11-04,https://x\nXX,01,R,called,2026-11-04,https://x\n", "twice"),
    ("XX,04,D,called,2026-11-04,https://x\n", "district"),
    ("XX,01,G,called,2026-11-04,https://x\n", "winner"),
    ("XX,01,D,maybe,2026-11-04,https://x\n", "status"),
    ("XX,01,,called,2026-11-04,https://x\n", "winner"),
    ("XX,01,D,called,04-11-2026,https://x\n", "as_of"),
    ("YY,01,D,called,2026-11-04,https://x\n", "state"),
])
def test_rejects_rows_that_cannot_be_right(tmp_path, rows, message):
    path = tmp_path / "house.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        r.read_house_results(path, seats={"XX": 3})


def test_a_state_with_a_district_missing_from_the_table_waits(tmp_path):
    path = tmp_path / "house.csv"
    path.write_text(HEADER + "XX,01,D,called,2026-11-04,https://x\nXX,02,R,called,2026-11-04,https://x\n",
                    encoding="utf-8")
    assert r.called_dem_seats(r.read_house_results(path, seats={"XX": 3}), "XX", 3) is None


def test_independents_count_against_neither_party_but_not_as_democrats(tmp_path):
    path = tmp_path / "house.csv"
    path.write_text(HEADER + "XX,01,D,called,2026-11-04,https://x\nXX,02,I,called,2026-11-04,https://x\n"
                             "XX,03,R,called,2026-11-04,https://x\n", encoding="utf-8")
    table = r.read_house_results(path, seats={"XX": 3})
    assert r.called_dem_seats(table, "XX", 3) == 1
