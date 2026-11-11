"""The House election of November 3, 2026, as one fixed revision of Wikipedia's page lists the seats per state.

Unofficial and incomplete: a state whose row in the "Per state" table is still empty has races open there. For those
states PROVISIONAL holds the count so far. A separate layer on the site, apart from the three counts on the 2016 and
2020 presidential votes (CLAUDE.md).
"""
from __future__ import annotations

import re

PAGE = "2026_United_States_House_of_Representatives_elections"
REVISION = 1384996922       # November 11, 2026, 08:18 UTC
AS_OF = "2026-11-11"
SHA256 = "8494dc5d9a733f73097d1dd7fbdb369e591c60c2b3a62f208720f497583eecfd"
RAW_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}&action=raw"
PAGE_URL = f"https://en.wikipedia.org/w/index.php?title={PAGE}&oldid={REVISION}"

_WIKI = "https://en.wikipedia.org/w/index.php?title=2026_United_States_House_of_Representatives_"
# The states still empty in that revision, kept by hand on the same day: per district the winner, or the candidate
# ahead where no winner is named, and the seats that go to a runoff. Wikipedia's state pages where they give the count
# per district; NBC News for Tennessee and Louisiana, whose Wikipedia pages have no general-election results yet.
PROVISIONAL = {
    # Begich (R) ahead with 48.9% of first choices; the ranked-choice count is still to come
    "AK": {"dem": 0, "rep": 1, "runoff": 0, "source": "Wikipedia",
           "url": f"{_WIKI}election_in_Alaska&oldid=1384977105"},
    # districts 1, 2, 3 and 4 decided; 5 and 6 go to a runoff
    "LA": {"dem": 1, "rep": 3, "runoff": 2, "source": "NBC News",
           "url": "https://www.nbcnews.com/politics/2026-elections/louisiana-house-results"},
    # a winner in every district; in district 1 by 322 votes
    "MN": {"dem": 5, "rep": 3, "runoff": 0, "source": "Wikipedia",
           "url": f"{_WIKI}elections_in_Minnesota&oldid=1384953281"},
    # winners in ten districts; ahead in 3 and 5 (D, by about 300 votes) and in 7 and 10 (R, by about 2,400)
    "NC": {"dem": 11, "rep": 3, "runoff": 0, "source": "Wikipedia",
           "url": f"{_WIKI}elections_in_North_Carolina&oldid=1385002366"},
    # ahead in district 4: Broderick (D) 48.9%, DesJarlais (R) 48.7%
    "TN": {"dem": 1, "rep": 8, "runoff": 0, "source": "NBC News",
           "url": "https://www.nbcnews.com/politics/2026-elections/tennessee-house-results"},
}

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


def house_layer(rows: dict[str, dict], postal_of: dict[str, str], seats: dict[str, int],
                provisional: dict[str, dict] | None = None) -> dict:
    """The layer for results.json: per postal code {"dem", "rep"} from the table; for a state still empty there its
    entry in `provisional` with "provisional": True; None for a state in neither.

    `postal_of` maps every state name of the site to its postal code, `seats` the postal code to its seats; every
    state must be in the table with those seats, and its seats must add up. A provisional entry for a state that is
    complete in the table stops the step: it is out of date."""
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
        if row["dem"] is not None:
            if postal in provisional:
                raise HouseResultsError(f"{postal} is complete in the table; take it out of the provisional counts")
            if row["dem"] + row["rep"] != row["seats"]:
                raise HouseResultsError(f"{postal}: {row['dem']} + {row['rep']} is not {row['seats']}")
            states[postal] = {"dem": row["dem"], "rep": row["rep"]}
        elif postal in provisional:
            p = provisional[postal]
            if p["dem"] + p["rep"] + p["runoff"] != row["seats"]:
                raise HouseResultsError(f"{postal}: provisional {p['dem']} + {p['rep']} + {p['runoff']} in a runoff "
                                        f"is not {row['seats']}")
            states[postal] = {"dem": p["dem"], "rep": p["rep"], "runoff": p["runoff"], "provisional": True,
                              "source": p["source"], "url": p["url"]}
        else:
            states[postal] = None
    return {"source": "Wikipedia", "url": PAGE_URL, "revision": REVISION, "as_of": AS_OF, "states": states}
