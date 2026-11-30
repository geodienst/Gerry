"""pipeline/06_results_2026.py on two small states, with the interim files replaced by their shares."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

_PATH = Path(__file__).resolve().parents[1] / "pipeline" / "06_results_2026.py"
_SPEC = importlib.util.spec_from_file_location("results_2026_step", _PATH)
step = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(step)

CFG = SimpleNamespace(states={"XX": SimpleNamespace(seats=3), "YY": SimpleNamespace(seats=2)}, at_large={"ZZ": None})
# The two states of test_results.py: XX with 48 of 100 votes, YY with 55 of 100.
MAPS = {
    "XX": {"seats": 3, "enacted_shares": np.array([0.40, 0.42, 0.62]), "d": 48.0, "r": 52.0,
           "plan_shares": np.array([[0.30, 0.48, 0.66], [0.44, 0.46, 0.54], [0.35, 0.52, 0.57],
                                    [0.47, 0.49, 0.48]])},
    "YY": {"seats": 2, "enacted_shares": np.array([0.70, 0.45]), "d": 55.0, "r": 45.0,
           "plan_shares": np.array([[0.60, 0.55], [0.65, 0.50]])},
}
# the layer of step 5: XX complete, YY provisional, ZZ (one seat) complete
WON = {"XX": {"dem": 1, "rep": 2}, "YY": {"dem": 1, "rep": 1, "runoff": 0, "provisional": True},
       "ZZ": {"dem": 1, "rep": 0}}


def test_every_state_counted_gives_the_nation():
    out = step.compare(CFG, MAPS, WON)
    # 2 districts won as in test_national_seats_match_a_swing_and_the_neutral_median_at_it; base share 103 / 200
    n = out["national"]
    assert (n["won"], n["seats"], n["note"], n["missing"], n["runoff"]) == (2, 5, None, [], 0)
    assert n["neutral"] == {"median": 2, "p5": 1, "p95": 3}
    assert n["share"]["mid"] == pytest.approx(0.515 - 0.035)
    assert n["single_seat"] == {"won": 1, "missing": []}
    assert out["states"]["XX"]["won"] == 1


def test_the_nation_adds_vote_proportional_seats_at_its_swing():
    # at the swing -0.035: XX 0.445 of 3 seats -> 1.335, YY 0.515 of 2 -> 1.03; largest remainder 1 and 1
    n = step.compare(CFG, MAPS, WON)["national"]
    assert n["proportional"] == 2
    assert 0 <= n["more"] <= 1


def test_a_state_gets_vote_proportional_seats_at_the_middle_of_its_share_range():
    xx = step.compare(CFG, MAPS, WON)["states"]["XX"]
    # 1 seat on 0.40, 0.42, 0.62: swing (-0.12, +0.08], middle -0.02, share 0.48 - 0.02 = 0.46 of 3 seats -> 1.38 -> 1
    assert xx["share"]["mid"] == pytest.approx(0.46)
    assert xx["proportional"] == 1


def test_seats_in_a_runoff_hold_back_their_state_but_the_nation_counts_the_seats_decided():
    out = step.compare(CFG, MAPS, {**WON, "YY": {"dem": 1, "rep": 0, "runoff": 1, "provisional": True}})
    assert out["states"]["YY"]["note"] == "pending"
    n = out["national"]
    assert (n["won"], n["runoff"], n["note"]) == (2, 1, None)


def test_a_state_without_a_count_holds_back_the_nation():
    out = step.compare(CFG, MAPS, {**WON, "YY": None, "ZZ": None})
    n = out["national"]
    assert (n["won"], n["note"], n["missing"]) == (None, "pending", ["YY", "ZZ"])
    assert n["single_seat"] == {"won": 0, "missing": ["ZZ"]}
