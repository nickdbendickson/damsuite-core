"""Hazard stage 3: an overtopped road or railroad gets the pinned ND class.

The cases are the plugin's own checks in
DamSafety_Hazard/tests/test_highway_floor_reg05.py, applied through
nd_hazard.road_class and rail_class. A depth below 0.1 ft is dry.
"""

from damsuite_core.hazard.roads import classify_rail, classify_road, overtopped


def test_a_shallow_depth_is_dry():
    assert overtopped(0.09) is False
    assert overtopped(0.0) is False
    assert overtopped(None) is False
    assert overtopped(float("nan")) is False
    assert classify_road("r", 0.09, interstate=True) is None
    assert classify_rail("rr", 0.09, passenger=True) is None


def test_the_wet_threshold_is_a_tenth_of_a_foot():
    assert overtopped(0.1) is True
    level, _why, gap = classify_road("r", 0.1, aadt=100)
    assert level == "Low"
    assert gap == ""


def test_interstate_is_high_whatever_the_count():
    level, _why, gap = classify_road("i94", 1.0, aadt=10, interstate=True)
    assert level == "High"
    assert gap == ""


def test_aadt_above_2000_is_high():
    level, _why, _gap = classify_road("local", 2.0, aadt=8501)
    assert level == "High"
    level, _why, _gap = classify_road("local", 2.0, aadt=2000)
    assert level == "Medium"


def test_a_small_count_and_a_private_road_are_low():
    assert classify_road("local", 1.0, aadt=300)[0] == "Low"
    assert classify_road("drive", 1.0, private=True)[0] == "Low"
    assert classify_road("drive", 1.0, aadt=0, private=True)[0] == "Low"
    assert classify_road("county", 1.0)[0] == "Low"
    assert classify_road("county", 1.0, aadt=0)[0] == "Low"


def test_a_public_road_with_no_count_is_low_and_flagged():
    level, _why, gap = classify_road("county", 1.0, aadt=None)
    assert level == "Low"
    assert gap


def test_a_us_or_state_highway_is_at_least_medium():
    level, _why, gap = classify_road("us2", 1.0, aadt=100, us_state=True)
    assert level == "Medium"
    assert gap == ""
    level, _why, gap = classify_road("nd18", 1.0, us_state=True)
    assert level == "Medium"
    assert gap


def test_sole_access_lifts_a_low_road_to_medium():
    level, why, _gap = classify_road("local", 1.0, aadt=100, sole_access=True)
    assert level == "Medium"
    assert "sole access" in why


def test_passenger_rail_is_high_and_an_unknown_count_is_medium():
    assert classify_rail("amtrak", 1.0, passenger=True)[0] == "High"
    assert classify_rail("freight", 1.0, trains_per_day=10)[0] == "High"
    assert classify_rail("freight", 1.0, trains_per_day=3)[0] == "Medium"
    level, _why, gap = classify_rail("freight", 1.0)
    assert level == "Medium"
    assert gap
