"""Step 5: the House election of 2026 against the maps, from the winners alone (gerry/results.py).

Reads data/house-2026.csv (one row per district, kept by hand from the states' own sources), the interim files of
step 2 and pipeline/config.yaml. Writes data/interim/house_2026.json; what of it reaches the site is decided apart.
Not part of `make all`: run `make results` once winners are in.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from gerry.config import REPO_ROOT, Config, interim_dir, load_config
from gerry.results import called_dem_seats, national_comparison, read_house_results, state_comparison

RESULTS_CSV = REPO_ROOT / "data" / "house-2026.csv"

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


def compare(cfg: Config, maps: dict[str, dict], table: pd.DataFrame) -> dict:
    """Every multi-seat state, the single-seat states apart, and the nation once every multi-seat state is
    called."""
    states = {}
    for postal, m in maps.items():
        won = called_dem_seats(table, postal, m["seats"])
        states[postal] = state_comparison(won=won, seats=m["seats"], enacted_shares=m["enacted_shares"],
                                          plan_shares=m["plan_shares"], state_share=m["d"] / (m["d"] + m["r"]))
    single = {postal: called_dem_seats(table, postal, 1) for postal in sorted(cfg.at_large)}
    pending = sorted(p for p, s in states.items() if s["note"] == "pending")
    seats = sum(m["seats"] for m in maps.values())
    called = {"states": len(states) - len(pending), "pending": pending,
              "won_so_far": sum(s["won"] for s in states.values() if s["won"] is not None)}
    national = {"seats": seats, "won": None, "note": "pending", **called}
    if not pending:
        d = sum(m["d"] for m in maps.values())
        r = sum(m["r"] for m in maps.values())
        national = {"seats": seats, "note": None, **called, **national_comparison(
            won=called["won_so_far"], enacted_shares=[m["enacted_shares"] for m in maps.values()],
            plan_shares=[m["plan_shares"] for m in maps.values()], base_share=d / (d + r))}
    national["single_seat"] = {
        "won": sum(1 for w in single.values() if w == 1),
        "pending": sorted(p for p, w in single.items() if w is None),
    }
    as_of = table.loc[table["status"] == "called", "as_of"]
    return {"as_of": None if as_of.empty else str(as_of.max()), "national": national, "states": states}


def _clean(value):
    """numpy scalars to plain Python for json.dumps."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=Path, default=RESULTS_CSV, help="the table of winners")
    parser.add_argument("--interim", type=Path, default=None, help="interim files (default data/interim)")
    parser.add_argument("--out", type=Path, default=None, help="output (default <interim>/house_2026.json)")
    args = parser.parse_args(argv)
    cfg = load_config()
    idir = args.interim or interim_dir()
    seats = {postal: st.seats for postal, st in cfg.states.items()} | {postal: 1 for postal in cfg.at_large}
    table = read_house_results(args.results, seats)
    out = compare(cfg, read_maps(cfg, idir), table)
    path = args.out or idir / "house_2026.json"
    path.write_text(json.dumps(_clean(out), indent=1, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    n = out["national"]
    print(f"{n['states']} of {len(out['states'])} states called, {n['won_so_far']} Democratic districts so far")
    if n["note"] is None:
        print(f"US: {n['won']} of {n['seats']} districts, swing {n['swing']['lo']:+.4f} to {n['swing']['hi']:+.4f}, "
              f"share {n['share']['mid']:.4f}; neutral {n['neutral']['median']} "
              f"({n['neutral']['p5']}-{n['neutral']['p95']}); drawing {n['drawing']:+d}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
