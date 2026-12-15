"""Flagged structures. The lookup half of DamSafety_Screening/tests/test_flagged_structures.py.

The rest of that file drives QGIS tools (handoff, hazard, prepare's sink).
"""
from damsuite_core.screening.science import structure_flags as sf

NOTE = "road fill over backwater; breach analysis not applicable; hazard Low (DWR record)"


def test_lookup_dwr_3161():
    assert sf.problems() == []
    entry = sf.lookup("DWR-3161")
    assert entry and entry["nid_id"] == "ND00597" and entry["hazard"] == "Low"
    assert sf.note(entry) == NOTE
    for ids in (("dwr-3161",), ("3161",), (None, "ND00597"), ("NID-ND00597",), ("X", "nd00597")):
        assert sf.lookup(*ids), ids
    assert sf.lookup("DWR-31610") is None
    assert sf.lookup("ND00598") is None
    assert sf.lookup("") is None
    assert sf.short_ref(entry) == "DWR-3161 / ND00597"
