"""Step 6: the House election of November 3, 2026 against the maps, from the seats won alone (gerry/results.py).

Reads the seats won per state that step 5 put in site/public/data/results.json (`house_2026.states`), the interim
files of step 2 and pipeline/config.yaml, and writes results.json back with `house_2026.compare`: per state and for
the nation the swing at which the enacted map gives the seats won, and there the neutral median and 90% band and the
vote-proportional seats. Seats in a runoff count for neither party: a state with one waits, and the nation counts the
seats decided. Run it after step 5.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from gerry.config import REPO_ROOT, Config, interim_dir, load_config
from gerry.metrics import largest_remainder, swing_point
from gerry.results import national_comparison, state_comparison

RESULTS = REPO_ROOT / "site" / "public" / "data" / "results.json"

_SPEC = importlib.util.spec_from_file_location("metrics_step", Path(__file__).resolve().parent / "03_metrics.py")
metrics_step = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(metrics_step)


def read_maps(cfg: Config, idir: Path) -> dict[str, dict]:
    """Per multi-seat state the enacted district shares (01 first), the plan shares (plans as rows) and the
    statewide share, all on the 2016+2020 composite, as 03_metrics.py reads them."""
    enacted_all = pd.read_parquet(idir / "enacted_districts.parquet")
    ensemble_all = pd.read_parquet(idir / "ensemble_districts.parquet")
    maps = {}
    for postal in sorted(cfg.states):
        st = cfg.states[postal]
        units = pd.read_parquet(idir / "units" / f"{postal}.parquet", columns=["d", "r"])
        d, r = float(units["d"].sum()), float(units["r"].sum())
        rows = metrics_step.map_rows(enacted_all[enacted_all["state"] == postal], "enacted")
        maps[postal] = {
            "seats": st.seats,
            "enacted_shares": metrics_step.map_result(rows, st, "enacted")["shares"],
            "plan_shares": metrics_step.plan_shares(ensemble_all[ensemble_all["state"] == postal], st),
            "d": d,
            "r": r,
        }
    return maps


def won_seats(entry: dict | None) -> int | None:
    """The Democratic seats of a state in the layer of step 5, or None while it has no count or a seat in a runoff."""
    if entry is None or entry.get("runoff"):
        return None
    return entry["dem"]


def compare(cfg: Config, maps: dict[str, dict], won: dict[str, dict | None]) -> dict:
    """Every multi-seat state, the single-seat states apart, and the nation once every state has a count."""
    states = {}
    for postal, m in maps.items():
        share = m["d"] / (m["d"] + m["r"])
        c = state_comparison(won=won_seats(won[postal]), seats=m["seats"], enacted_shares=m["enacted_shares"],
                             plan_shares=m["plan_shares"], state_share=share)
        mid = c["share"]["mid"] if c["share"] else None
        c["proportional"] = None if mid is None else largest_remainder(mid, 1 - mid, m["seats"])
        states[postal] = c
    missing = sorted(p for p in list(maps) + sorted(cfg.at_large) if won[p] is None)
    seats = sum(m["seats"] for m in maps.values())
    decided = sum(won[p]["dem"] for p in maps if won[p] is not None)
    runoff = sum(won[p].get("runoff", 0) for p in maps if won[p] is not None)
    national = {"seats": seats, "won": None, "runoff": runoff, "note": "pending", "missing": missing}
    if not missing:
        d = sum(m["d"] for m in maps.values())
        r = sum(m["r"] for m in maps.values())
        plan_shares = [m["plan_shares"] for m in maps.values()]
        enacted = [m["enacted_shares"] for m in maps.values()]
        national = {**national, "note": None, **national_comparison(
            won=decided, enacted_shares=enacted, plan_shares=plan_shares, base_share=d / (d + r))}
        mid = national["swing"]["mid"]
        if mid is not None:
            point = swing_point(mid, state_shares=[m["d"] / (m["d"] + m["r"]) for m in maps.values()],
                                state_seats=[m["seats"] for m in maps.values()], plan_shares=plan_shares,
                                enacted_shares=np.concatenate([np.asarray(s, dtype=float) for s in enacted]))
            if point["neutral"] != national["neutral"] or point["enacted"] != decided:
                raise ValueError(f"swing_point at {mid} disagrees with national_comparison: {point}, {national}")
            national["proportional"] = point["proportional"]
            national["more"] = point["more"]
    national["single_seat"] = {
        "won": sum(won[p]["dem"] for p in cfg.at_large if won[p] is not None),
        "missing": sorted(p for p in cfg.at_large if won[p] is None),
    }
    return {"national": national, "states": states}


def _clean(value):
    """numpy scalars to plain Python for json.dumps."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def main() -> None:
    cfg = load_config()
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    layer = results.get("house_2026")
    if layer is None:
        raise SystemExit("results.json has no house_2026: run step 5 (pipeline/05_house_2026.py) first")
    out = compare(cfg, read_maps(cfg, interim_dir()), layer["states"])
    layer["compare"] = _clean(out)
    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
                       encoding="utf-8", newline="\n")
    n = out["national"]
    if n["note"] is None:
        print(f"US: {n['won']} of {n['seats']} districts and {n['single_seat']['won']} single seats Democratic, "
              f"{n['runoff']} in a runoff; share {n['share']['mid']:.4f}; proportional {n['proportional']}, "
              f"neutral {n['neutral']['median']} ({n['neutral']['p5']}-{n['neutral']['p95']}), "
              f"drawing {n['drawing']:+d}")
    else:
        print(f"US: waiting for {', '.join(n['missing'])}")
    print("Wrote house_2026.compare to site/public/data/results.json")


if __name__ == "__main__":
    main()
