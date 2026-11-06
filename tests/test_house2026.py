import pytest

from gerry.house2026 import HouseResultsError, house_layer, per_state

TABLE = """=== Per state ===
{| class="wikitable sortable" style="text-align:center"
! rowspan="2" |State
! rowspan="2" |Total<br>seats
|-
!Seats
!Change
!Seats
!Change
|-
![[#Alabama|Alabama]]
|7
|2
|{{steady}}
|{{party shading/Republican}}|'''5'''
|{{steady}}
|-
![[#Alaska|Alaska]]
|1
|
|
|
|
|-
![[#Maine|Maine]]
|2
|'''1'''
|{{loss}} 1
|'''1'''
|{{gain}} 1
|-
![[#Nevada|Nevada]]
|4
|{{Party shading/Democratic}}|'''4'''
|{{gain}} 1
|0
|{{loss}} 1
|- class="sortbottom"
!Total
|435
|
|}
"""
NAMES = {"Alabama": "AL", "Alaska": "AK", "Maine": "ME", "Nevada": "NV"}
SEATS = {"AL": 7, "AK": 1, "ME": 2, "NV": 4}


def test_per_state_reads_filled_and_empty_rows():
    assert per_state(TABLE) == {
        "Alabama": {"seats": 7, "dem": 2, "rep": 5},
        "Alaska": {"seats": 1, "dem": None, "rep": None},
        "Maine": {"seats": 2, "dem": 1, "rep": 1},
        "Nevada": {"seats": 4, "dem": 4, "rep": 0},
    }


def test_house_layer_keys_by_postal_code_and_leaves_open_states_empty():
    layer = house_layer(per_state(TABLE), NAMES, SEATS)
    assert layer["states"] == {"AK": None, "AL": {"dem": 2, "rep": 5}, "ME": {"dem": 1, "rep": 1},
                               "NV": {"dem": 4, "rep": 0}}
    assert layer["source"] == "Wikipedia"
    assert layer["url"].endswith("&oldid=1384049182")
    assert layer["as_of"] == "2026-11-06"


def test_a_state_of_the_site_missing_from_the_table_stops_the_step():
    with pytest.raises(HouseResultsError, match="Ohio"):
        house_layer(per_state(TABLE), {**NAMES, "Ohio": "OH"}, {**SEATS, "OH": 15})


def test_other_seat_counts_than_the_site_stop_the_step():
    with pytest.raises(HouseResultsError, match="AL: 7 seats"):
        house_layer(per_state(TABLE), NAMES, {**SEATS, "AL": 8})


def test_a_row_that_does_not_add_up_stops_the_step():
    with pytest.raises(HouseResultsError, match="2 \\+ 4 is not 7"):
        house_layer(per_state(TABLE.replace("'''5'''", "'''4'''")), NAMES, SEATS)


def test_a_row_with_one_party_only_stops_the_step():
    with pytest.raises(HouseResultsError, match="only one party"):
        per_state(TABLE.replace("|1\n|\n|\n", "|1\n|1\n|\n"))


def test_no_table_stops_the_step():
    with pytest.raises(HouseResultsError, match="Per state"):
        per_state("== Results ==")
