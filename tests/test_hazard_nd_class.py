"""Hazard stage 4. The dam class is the pinned nd_hazard.classify result.

These cases are the rule. They are not the published Absaraka classes.
"""

from damsuite_core.hazard.nd_class import dam_class
from damsuite_core.screening.science.nd_hazard import (
    DownstreamDam, Lifeline, Railroad, Road, Settings, Structure,
)

ONE_D = Settings(lethality="depth_2ft")


def test_nothing_reached_is_low():
    result = dam_class(settings=ONE_D)
    assert result.hazard_class == "Low"
    assert result.governing == []


def test_a_dry_structure_does_not_raise_the_class():
    result = dam_class([Structure("barn-wet-noise", 0.05)], settings=ONE_D)
    assert result.hazard_class == "Low"
    assert result.counts["structures_wet"] == 0


def test_one_d_depth_rule():
    shallow = dam_class([Structure("house", 1.0)], settings=ONE_D)
    assert shallow.hazard_class == "Medium"
    deep = dam_class([Structure("house", 3.0)], settings=ONE_D)
    assert deep.hazard_class == "High"
    assert deep.counts["habitable_lethal"] == 1


def test_chart_house_is_medium_and_mobile_home_is_high():
    """Same depths as the stage 2 stand-in: 3 ft and 1 ft/s."""
    house = dam_class([Structure("house", 3.0, vel_fts=1.0)])
    assert house.hazard_class == "Medium"
    mobile = dam_class([Structure("mobile", 3.0, vel_fts=1.0, mobile=True)])
    assert mobile.hazard_class == "High"


def test_an_interstate_sets_high():
    result = dam_class(roads=[Road("i94", 1.0, interstate=True)])
    assert result.hazard_class == "High"
    assert result.counts["roads_overtopped"] == 1


def test_a_lifeline_alone_is_medium():
    result = dam_class(lifelines=[Lifeline("plant", 1.0, kind="water")])
    assert result.hazard_class == "Medium"
    assert result.counts["lifelines_wet"] == 1
    assert any("Engineer judge" in note for note in result.notes)


def test_a_downstream_high_dam_sets_high():
    result = dam_class(downstream_dams=[DownstreamDam("nd2", "High")])
    assert result.hazard_class == "High"
    assert result.counts["downstream_dams"] == 1


def test_passenger_rail_sets_high():
    result = dam_class(railroads=[Railroad("amtrak", 0.5, passenger=True)])
    assert result.hazard_class == "High"
    assert result.counts["railroads_overtopped"] == 1
