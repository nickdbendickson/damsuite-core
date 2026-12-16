"""Hazard stage 6. The notification list order is the plugin's, without QGIS."""

from damsuite_core.hazard.eap import hhmm, notification_list, structure_priority


def test_hhmm_keeps_a_negative_sign():
    assert hhmm(1.5) == "1:30"
    assert hhmm(-1.5) == "-1:30"
    assert hhmm(None) == ""


def test_a_school_is_a_vulnerable_priority():
    assert structure_priority({"occupancy": "Elementary school"}) == "1 - vulnerable occupants"
    assert structure_priority({"lifeline": True, "occupancy": "Fire station"}) == (
        "2 - emergency response / lifeline")
    assert structure_priority({"occupancy": "House"}) == ""


def test_who_is_on_the_list():
    rows = notification_list([
        {"id": 1, "habitable": "No", "max_depth": 4, "outcome": "Wet", "x": 0, "y": 0},
        {"id": 2, "habitable": "Yes", "max_depth": 0, "outcome": "Not inundated", "x": 1, "y": 1},
        {"id": 3, "habitable": "Yes", "max_depth": 2, "outcome": "Wet", "arrival": 1.5,
         "zone": "high", "occupancy": "School", "x": 2, "y": 2},
        {"id": 4, "habitable": "Yes", "max_depth": 0, "outcome": "Not inundated",
         "cut_off": True, "arrival": 0.5, "x": 3, "y": 3},
        {"id": 5, "habitable": "Yes", "max_depth": 3, "outcome": "Wet"},
    ])
    assert [row["ref"] for row in rows] == ["Struct 4", "Struct 3"]
    assert rows[0]["type"] == "Structure - road access cut"
    assert rows[1]["priority"] == "1 - vulnerable occupants"
    assert rows[1]["arrival_hhmm"] == "1:30"


def test_a_missing_arrival_is_listed_after_a_known_one():
    rows = notification_list([
        {"id": 1, "habitable": "Yes", "max_depth": 1, "outcome": "Wet", "x": 0, "y": 0},
        {"id": 2, "habitable": "Yes", "max_depth": 1, "outcome": "Wet", "arrival": 2, "x": 1, "y": 1},
    ], roads=[{"name": "56th", "max_depth": 0.4, "arrival": 0.25, "length_ft": 80, "x": 2, "y": 2}])
    assert [row["type"] for row in rows] == [
        "Road - closure", "Structure", "Structure"]
    assert rows[0]["ref"] == "80 ft overtopped"
