"""Hazard stage 5. Series dams use today's subject match. The self-match is not fixed."""

from damsuite_core.hazard.network import in_series, network_class, self_match_fixed
from damsuite_core.screening.science.nd_hazard import DownstreamDam, Lifeline


def test_the_subject_nid_is_not_a_dam_in_series():
    dams = [
        {"nid": "ND00199", "name": "Absaraka"},
        {"nid": "ND00199", "name": "Absaraka"},
        {"nid": "ND00200", "name": "Other"},
    ]
    series = in_series(dams, subject_nid="ND00199")
    assert [d["nid"] for d in series] == ["ND00200"]
    assert dams[0].get("subject") is None


def test_a_name_match_is_used_only_when_no_nid_was_given():
    dams = [{"nid": "", "name": "Absaraka"}, {"nid": "ND00200", "name": "Other"}]
    series = in_series(dams, dam_name="Absaraka")
    assert [d["name"] for d in series] == ["Other"]


def test_self_match_is_not_fixed():
    """NID was given and no record carries it. The same name stays in series.

    subject.py lines 7-10. absorbed stays false: this is not a new count.
    """
    dams = [{"nid": "ND00999", "name": "Absaraka"}]
    series = in_series(dams, subject_nid="ND00199", dam_name="Absaraka")
    assert [d["name"] for d in series] == ["Absaraka"]
    assert self_match_fixed is False


def test_a_wet_lifeline_is_medium_and_a_shallow_one_is_not_counted():
    wet = network_class(lifelines=[Lifeline("plant", 1.0, kind="water")])
    assert wet.hazard_class == "Medium"
    assert wet.counts["lifelines_wet"] == 1
    dry = network_class(lifelines=[Lifeline("plant", 0.05, kind="water")])
    assert dry.hazard_class == "Low"
    assert dry.counts["lifelines_wet"] == 0


def test_an_affected_downstream_dam_uses_its_class():
    high = network_class(downstream_dams=[DownstreamDam("nd2", "High")])
    assert high.hazard_class == "High"
    spared = network_class(downstream_dams=[DownstreamDam("nd2", "High", affected=False)])
    assert spared.hazard_class == "Low"
    assert spared.counts["downstream_dams"] == 0
