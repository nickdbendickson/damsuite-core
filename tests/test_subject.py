"""Subject-dam exclusion. The count of other dams is what can move a class."""

from damsuite_core.hazard.subject import mark_subject, series_dams


def test_the_subject_nid_is_not_a_dam_in_series():
    dams = [
        {"nid": "ND00199", "name": "Absaraka"},
        {"nid": "ND00999", "name": "Other"},
    ]
    mark_subject(dams, subject_nid="nd00199")
    assert [d["nid"] for d in series_dams(dams)] == ["ND00999"]


def test_the_same_name_is_part_of_the_subject():
    dams = [
        {"nid": "ND00199", "name": "Absaraka"},
        {"nid": "ND00199-D", "name": "Absaraka"},
    ]
    mark_subject(dams, subject_nid="ND00199", dam_name="Absaraka")
    assert series_dams(dams) == []


def test_a_nid_that_matches_nothing_does_not_drop_the_same_name():
    """Today's rule. Documented so a later change has to show a side-by-side."""
    dams = [{"nid": "", "name": "Absaraka"}]
    assert mark_subject(dams, subject_nid="ND00199", dam_name="Absaraka") is None
    assert series_dams(dams) == dams
