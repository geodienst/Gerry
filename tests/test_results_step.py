"""pipeline/05_results.py on two small states, with the interim files replaced by their shares."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gerry import results as r

_PATH = Path(__file__).resolve().parents[1] / "pipeline" / "05_results.py"
_SPEC = importlib.util.spec_from_file_location("results_step", _PATH)
step = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(step)

HEADER = "state,district,winner,status,as_of,source\n"
CFG = SimpleNamespace(states={"XX": SimpleNamespace(seats=3), "YY": SimpleNamespace(seats=2)}, at_large={"ZZ": None})
# The two states of test_results.py: XX with 48 of 100 votes, YY with 55 of 100.
MAPS = {
    "XX": {"seats": 3, "enacted_shares": np.array([0.40, 0.42, 0.62]), "d": 48.0, "r": 52.0,
           "plan_shares": np.array([[0.30, 0.48, 0.66], [0.44, 0.46, 0.54], [0.35, 0.52, 0.57],
                                    [0.47, 0.49, 0.48]])},
    "YY": {"seats": 2, "enacted_shares": np.array([0.70, 0.45]), "d": 55.0, "r": 45.0,
           "plan_shares": np.array([[0.60, 0.55], [0.65, 0.50]])},
}
SEATS = {"XX": 3, "YY": 2, "ZZ": 1}


def table(tmp_path, rows):
    path = tmp_path / "house.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    return r.read_house_results(path, SEATS)


ALL = ("XX,01,R,called,2026-11-04,https://x\nXX,02,R,called,2026-11-05,https://x\n"
       "XX,03,D,called,2026-11-04,https://x\nYY,01,D,called,2026-11-04,https://x\n"
       "YY,02,R,called,2026-11-04,https://x\nZZ,00,D,called,2026-11-04,https://x\n")


def test_every_state_called_gives_the_nation(tmp_path):
    out = step.compare(CFG, MAPS, table(tmp_path, ALL))
    # 2 districts won as in test_national_seats_match_a_swing_and_the_neutral_median_at_it; base share 103 / 200
    n = out["national"]
    assert (n["won"], n["seats"], n["note"], n["pending"]) == (2, 5, None, [])
    assert n["neutral"] == {"median": 2, "p5": 1, "p95": 3}
    assert n["share"]["mid"] == pytest.approx(0.515 - 0.035)
    assert n["single_seat"] == {"won": 1, "pending": []}
    assert out["states"]["XX"]["won"] == 1
    assert out["as_of"] == "2026-11-05"


def test_an_uncalled_race_holds_back_its_state_and_the_nation(tmp_path):
    rows = ALL.replace("YY,02,R,called", "YY,02,,uncalled").replace("ZZ,00,D,called", "ZZ,00,,uncalled")
    out = step.compare(CFG, MAPS, table(tmp_path, rows))
    n = out["national"]
    assert (n["won"], n["note"], n["pending"], n["states"], n["won_so_far"]) == (None, "pending", ["YY"], 1, 1)
    assert out["states"]["YY"]["note"] == "pending"
    assert n["single_seat"] == {"won": 0, "pending": ["ZZ"]}
