"""Step 5: add the House election of November 3, 2026 to site/public/data/results.json (gerry/house2026.py).

Downloads one fixed revision of Wikipedia's page as raw wikitext to the data directory, checks its sha256, reads the
seats per state and writes results.json back with `house_2026` added. Run it after step 4, which writes results.json
without it.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path

from gerry.config import REPO_ROOT, data_dir
from gerry.house2026 import RAW_URL, REVISION, SHA256, HouseResultsError, house_layer, per_state
from gerry.sources import TIMEOUT, USER_AGENT

RESULTS = REPO_ROOT / "site" / "public" / "data" / "results.json"


def download(target: Path) -> bytes:
    """The raw wikitext, from the data directory when it is there with the pinned sha256."""
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == SHA256:
        return target.read_bytes()
    request = urllib.request.Request(RAW_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = response.read()
    sha = hashlib.sha256(body).hexdigest()
    if sha != SHA256:
        raise HouseResultsError(f"{RAW_URL}: sha256 {sha}, expected {SHA256}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return body


def main() -> None:
    wikitext = download(data_dir() / "wikipedia" / f"house-2026-{REVISION}.wikitext").decode("utf-8")
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    postal_of = {s["name"]: postal for postal, s in results["states"].items()}
    seats = {postal: s["seats"] for postal, s in results["states"].items()}
    for s in results["national"]["single_seat"]:
        postal_of[s["name"]] = s["postal"]
        seats[s["postal"]] = 1
    layer = house_layer(per_state(wikitext), postal_of, seats)
    results["house_2026"] = layer
    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
                       encoding="utf-8", newline="\n")
    counted = [v for v in layer["states"].values() if v is not None]
    provisional = [v for v in counted if v.get("provisional")]
    dem, rep = sum(v["dem"] for v in counted), sum(v["rep"] for v in counted)
    runoff = sum(v.get("runoff", 0) for v in counted)
    print(f"Wrote house_2026 to site/public/data/results.json: {len(counted) - len(provisional)} of "
          f"{len(layer['states'])} states complete, {len(provisional)} provisional; "
          f"D {dem}, R {rep}, in a runoff {runoff}")


if __name__ == "__main__":
    main()
