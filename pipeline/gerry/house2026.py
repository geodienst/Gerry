"""The House election of November 3, 2026, as one fixed revision of Wikipedia's page lists the seats per state.

Unofficial and incomplete: a state whose row in the "Per state" table is still empty has races open there. A separate
layer on the site, apart from the three counts on the 2016 and 2020 presidential votes (CLAUDE.md).
"""
from __future__ import annotations

import re

PAGE = "2026_United_States_House_of_Representatives_elections"
REVISION = 1384049182       # November 6, 2026, 08:21 UTC
AS_OF = "2026-11-06"
SHA256 = "f90d80e6f377d119974e5b5c8369f326acc7e375d399135333dfb290067c2378"
RAW_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}&action=raw"
PAGE_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}"

_TABLE = "=== Per state ==="
_ROW_NAME = re.compile(r"^!\[\[#([^|\]]+)\|")
_SHADING = re.compile(r"\{\{[Pp]arty shading/\w+\}\}\s*\|")


class HouseResultsError(ValueError):
    pass


def per_state(wikitext: str) -> dict[str, dict]:
    """State name -> {"seats", "dem", "rep"} from the "Per state" table; dem and rep are None while the row is empty.

    A row reads: the state, its seats, Democratic seats, their change, Republican seats, their change."""
    start = wikitext.find(_TABLE)
    if start < 0:
        raise HouseResultsError("no 'Per state' table")
    end = wikitext.find("\n|}", start)
    rows: dict[str, dict] = {}
    for row in wikitext[start:end].split("\n|-"):
        lines = row.strip("\n").split("\n")
        name = _ROW_NAME.match(lines[0])
        if not name:
            continue
        cells = [_SHADING.sub("", line[1:]).replace("'''", "").strip() for line in lines[1:] if line.startswith("|")]
        if len(cells) < 4:
            raise HouseResultsError(f"{name.group(1)}: {len(cells)} cells")
        seats, dem, rep = cells[0], cells[1], cells[3]
        if not seats.isdigit():
            raise HouseResultsError(f"{name.group(1)}: seats {seats!r}")
        done = dem.isdigit() and rep.isdigit()
        if not done and (dem or rep):
            raise HouseResultsError(f"{name.group(1)}: only one party filled in ({dem!r}, {rep!r})")
        rows[name.group(1)] = {"seats": int(seats), "dem": int(dem) if done else None,
                               "rep": int(rep) if done else None}
    return rows


def house_layer(rows: dict[str, dict], postal_of: dict[str, str], seats: dict[str, int]) -> dict:
    """The layer for results.json: per postal code {"dem", "rep"}, or None while the state is not complete.

    `postal_of` maps every state name of the site to its postal code, `seats` the postal code to its seats; every
    state must be in the table with those seats, and a complete row must add up to them."""
    missing = sorted(set(postal_of) - set(rows))
    if missing:
        raise HouseResultsError(f"not in the table: {missing}")
    states = {}
    for name, postal in sorted(postal_of.items(), key=lambda kv: kv[1]):
        row = rows[name]
        if row["seats"] != seats[postal]:
            raise HouseResultsError(f"{postal}: {row['seats']} seats in the table, {seats[postal]} on the site")
        if row["dem"] is None:
            states[postal] = None
            continue
        if row["dem"] + row["rep"] != row["seats"]:
            raise HouseResultsError(f"{postal}: {row['dem']} + {row['rep']} is not {row['seats']}")
        states[postal] = {"dem": row["dem"], "rep": row["rep"]}
    return {"source": "Wikipedia", "url": PAGE_URL, "revision": REVISION, "as_of": AS_OF, "states": states}
