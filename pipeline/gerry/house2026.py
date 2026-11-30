"""The House election of November 3, 2026, as one fixed revision of Wikipedia's page lists the seats per state.

Unofficial and incomplete: a state whose row in the "Per state" table is still empty, or adds up to fewer seats than
the state has, has races open there. For those states PROVISIONAL holds the count so far. A separate layer on the
site, apart from the three counts on the 2016 and 2020 presidential votes (CLAUDE.md).
"""
from __future__ import annotations

import re

PAGE = "2026_United_States_House_of_Representatives_elections"
REVISION = 1388694893       # November 29, 2026, 14:50 UTC
AS_OF = "2026-11-29"
SHA256 = "271bdfb7ead948cab023764925ed363a5836d8a7db0b3d6e009cdbff47be31a3"
RAW_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}&action=raw"
PAGE_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}"

_WIKI = "https://en.wikipedia.org/w/index.php?title=2026_United_States_House_of_Representatives_"
# The states still open in that revision, kept by hand on the same day: per district the winner, or the candidate
# ahead where no winner is named, and the seats that go to a runoff.
PROVISIONAL = {
    # districts 1, 2, 3 and 4 decided; 5 and 6 go to a runoff on December 12, 2026
    "LA": {"dem": 1, "rep": 3, "runoff": 2, "source": "NBC News",
           "url": "https://www.nbcnews.com/politics/2026-elections/louisiana-house-results"},
    # districts 2 to 8 decided (4 D, 3 R); in district 1 Johnson (D) ahead of Finstad (R) by 324 votes, not called
    "MN": {"dem": 5, "rep": 3, "runoff": 0, "source": "Wikipedia",
           "url": f"{_WIKI}elections_in_Minnesota&oldid=1388722948"},
}

_TABLE = "=== Per state ==="
_ROW_NAME = re.compile(r"^!\[\[#([^|\]]+)\|")
_SHADING = re.compile(r"\{\{[Pp]arty shading/\w+\}\}\s*\|")


class HouseResultsError(ValueError):
    pass


def per_state(wikitext: str) -> dict[str, dict]:
    """State name -> {"seats", "dem", "rep", "open"} from the "Per state" table: dem and rep are None while the row is
    empty, and open is the seats not yet given to either party (all of them in an empty row).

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
        row = {"seats": int(seats), "dem": int(dem) if done else None, "rep": int(rep) if done else None}
        row["open"] = row["seats"] - row["dem"] - row["rep"] if done else row["seats"]
        if row["open"] < 0:
            raise HouseResultsError(f"{name.group(1)}: {dem} + {rep} is more than {seats}")
        rows[name.group(1)] = row
    return rows


def house_layer(rows: dict[str, dict], postal_of: dict[str, str], seats: dict[str, int],
                provisional: dict[str, dict] | None = None) -> dict:
    """The layer for results.json: per postal code {"dem", "rep"} from the table; for a state with seats still open
    there its entry in `provisional` with "provisional": True; None for a state in neither.

    `postal_of` maps every state name of the site to its postal code, `seats` the postal code to its seats; every
    state must be in the table with those seats, and a provisional count must add up to them. A provisional entry for
    a state that is complete in the table stops the step: it is out of date. So does one that gives a party fewer
    seats than the table already has."""
    provisional = PROVISIONAL if provisional is None else provisional
    missing = sorted(set(postal_of) - set(rows))
    if missing:
        raise HouseResultsError(f"not in the table: {missing}")
    unknown = sorted(set(provisional) - set(postal_of.values()))
    if unknown:
        raise HouseResultsError(f"provisional counts for states not on the site: {unknown}")
    states = {}
    for name, postal in sorted(postal_of.items(), key=lambda kv: kv[1]):
        row = rows[name]
        if row["seats"] != seats[postal]:
            raise HouseResultsError(f"{postal}: {row['seats']} seats in the table, {seats[postal]} on the site")
        if row["open"] == 0:
            if postal in provisional:
                raise HouseResultsError(f"{postal} is complete in the table; take it out of the provisional counts")
            states[postal] = {"dem": row["dem"], "rep": row["rep"]}
        elif postal in provisional:
            p = provisional[postal]
            if p["dem"] + p["rep"] + p["runoff"] != row["seats"]:
                raise HouseResultsError(f"{postal}: provisional {p['dem']} + {p['rep']} + {p['runoff']} in a runoff "
                                        f"is not {row['seats']}")
            if row["dem"] is not None and (p["dem"] < row["dem"] or p["rep"] < row["rep"]):
                raise HouseResultsError(f"{postal}: provisional {p['dem']} D and {p['rep']} R, but the table already "
                                        f"has {row['dem']} D and {row['rep']} R")
            states[postal] = {"dem": p["dem"], "rep": p["rep"], "runoff": p["runoff"], "provisional": True,
                              "source": p["source"], "url": p["url"]}
        else:
            states[postal] = None
    return {"source": "Wikipedia", "url": PAGE_URL, "revision": REVISION, "as_of": AS_OF, "states": states}
