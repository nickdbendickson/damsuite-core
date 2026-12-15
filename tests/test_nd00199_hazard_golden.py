"""ND00199 hazard stage-1 golden. No QGIS and no flood model.

The fixture pins today's per-structure flags. A flipped flag fails. The
published wet counts (about 8-10, and 124) stay in the fixture even though
the stand-in does not produce them. See tests/fixtures/nd00199/hazard_structures.json
for where each pin came from.
"""

import json
import sys
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import nd00199_hazard as case  # noqa: E402


# Decision fields from the DWR tests named in the fixture provenance.
# These literals are the pin. Updating the JSON without these is not enough.
PLUGIN = {
    "nd00199-10m-911": {
        "habitable": "Yes", "nodata_flag": "nodata_dry_review",
        "sampling": "centre_nodata_dry", "max_depth": None, "max_vel": None,
        "chart_role": "dry", "listed": True, "cell_m": 10.0, "neighbourhood": False,
    },
    "nd00199-20m-911": {
        "habitable": "Yes", "nodata_flag": "nodata_dry_review",
        "sampling": "centre_nodata_dry", "max_depth": None, "max_vel": None,
        "chart_role": "dry", "listed": True, "cell_m": 20.0, "neighbourhood": False,
    },
    "nd00199-30m-911": {
        "habitable": "Yes", "nodata_flag": "nodata_neighbourhood",
        "sampling": "neighbourhood", "max_depth": 3.0, "max_vel": 4.0,
        "chart_role": "911", "listed": True, "cell_m": 30.0, "neighbourhood": True,
    },
    "nd00199-30m-finite0": {
        "habitable": "Yes", "nodata_flag": None, "sampling": "",
        "max_depth": None, "max_vel": None, "chart_role": "dry", "listed": False,
        "cell_m": None, "neighbourhood": False,
    },
    "nd00199-30m-nowet": {
        "habitable": "Yes", "nodata_flag": None,
        "sampling": "grid coarser than the area: the cell under its centre",
        "max_depth": None, "max_vel": None, "chart_role": "dry", "listed": False,
        "cell_m": 30.0, "neighbourhood": False,
    },
    "nd00199-15x25-911": {
        "habitable": "Yes", "nodata_flag": "nodata_neighbourhood",
        "sampling": "neighbourhood", "max_depth": 3.0, "max_vel": 4.0,
        "chart_role": "911", "listed": True, "cell_m": 25.0, "neighbourhood": True,
    },
    "nd00199-15x20-911": {
        "habitable": "Yes", "nodata_flag": "nodata_dry_review",
        "sampling": "centre_nodata_dry", "max_depth": None, "max_vel": None,
        "chart_role": "dry", "listed": True, "cell_m": 20.0, "neighbourhood": False,
    },
    "nd00199-30m-footprint": {
        "habitable": "Yes", "nodata_flag": "nodata_neighbourhood",
        "sampling": "neighbourhood", "max_depth": 3.0, "max_vel": 4.0,
        "chart_role": "911", "listed": True, "cell_m": 30.0, "neighbourhood": True,
    },
    "nd00199-30m-east-911": {
        "habitable": "Yes", "nodata_flag": None,
        "sampling": "GEOS region: cells whose centre lies in the area",
        "max_depth": 3.0, "max_vel": 1.0, "chart_role": "911", "listed": True,
        "cell_m": None, "neighbourhood": False,
    },
    "nd00199-30m-lot12": {
        "habitable": "Yes", "acer_type": "Mobile home", "mobile_rule": "park_lot",
        "nodata_flag": None, "max_depth": 3.0, "max_vel": 1.0,
        "chart_role": "911", "listed": True,
    },
    "nd00199-30m-nsi": {
        "habitable": "Yes", "category": "Dwelling", "chart_role": "unreviewed_non911",
        "habitability_status": "unverified", "listed": True,
        "max_depth": 3.0, "max_vel": 1.0, "nodata_flag": None,
    },
    "nd00199-30m-fema": {
        "habitable": "Unverified", "category": "Unverified",
        "chart_role": "unreviewed_non911", "listed": True, "persons": 0,
    },
    "nd00199-30m-barn": {
        "habitable": "No", "category": "Not habitable", "listed": False,
        "chart_role": "unreviewed_non911",
    },
    "nd00199-30m-reviewed": {
        "habitable": "Yes", "chart_role": "reviewed_habitable",
        "habitability_status": "yes", "habitability_basis": "reviewed_habitable",
        "listed": True,
    },
    "nd00199-30m-tower": {
        "habitable": "Unverified", "category": "Unverified",
        "chart_role": "not_plotted", "habitability_basis": "911_not_habitable",
        "listed": True,
    },
    "nd00199-30m-singlewide": {
        "habitable": "Unverified", "acer_type": "Mobile home", "mobile_rule": "shape",
        "chart_role": "dry", "listed": False, "max_depth": None,
    },
}


def _golden():
    with open(case.GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _by_id(flags):
    return {f["id"]: f for f in flags}


def test_golden_fixture_matches_the_stage1_rules():
    _structs, flags, chart = case.build()
    fresh = case.canonical_document(flags, chart)
    assert _golden() == fresh
    again = case.canonical_document(*case.build()[1:])
    assert again == fresh


def test_plugin_flags_are_the_ones_in_the_fixture():
    """Each decision field is the DWR test's value. A changed flag fails."""
    doc = _golden()
    got = _by_id(doc["structures"])
    assert set(got) == set(PLUGIN)
    for sid, expect in PLUGIN.items():
        for key, value in expect.items():
            assert got[sid][key] == value, "{} {}".format(sid, key)
    for row in doc["structures"]:
        assert "zone" not in row


def test_a_changed_flag_does_not_match_the_fixture():
    _structs, flags, chart = case.build()
    flags = [dict(f) for f in flags]
    flags[0]["nodata_flag"] = "not-the-plugin"
    assert case.canonical_document(flags, chart) != _golden()


def test_published_wet_counts_are_not_the_stand_in():
    doc = _golden()
    ref = doc["reference"]
    assert ref == case.REFERENCE
    assert ref["pc_lisflood_habitable_wet"] == 124
    assert ref["pc_lisflood_lij"] == 21.3
    assert ref["mac_boann_habitable_wet"] == "about 8-10"
    assert ref["mac_boann_class"] == "Significant"
    finding = doc["findings"]["habitable_wet_count"]
    assert finding["absorbed"] is False
    assert finding["published_pc_lisflood_fp"] == 124
    assert finding["published_mac_boann"] == "about 8-10"
    assert finding["stand_in_chart_points"] == 6
    assert finding["stand_in_chart_points"] != 124
    assert doc["chart"]["left_out"] == {
        "dry": 0, "unreviewed_non911": 3, "unreviewed_non911_habitable": 1,
        "not_plotted": 1, "no_depth": 6,
    }


def test_the_second_dam_is_not_given_invented_flags():
    second = _golden()["second_dam"]
    assert second["id"] == "FIND-3BCA9743"
    assert second["published"] == "High by structures"
    assert second["pinned_flags"] is None


def test_provenance_names_the_source_of_each_pin():
    doc = _golden()
    provenance = doc["provenance"]
    assert "nodata_sample.py" in provenance["where"]
    assert "test_nodata_receptors.py" in provenance["where"]
    assert "test_dvchart.py" in provenance["where"]
    assert "105f50917f41e302b886ae041c239fd49ad04943" in provenance["where"]
    for sid in PLUGIN:
        assert sid in provenance
        assert provenance[sid].strip()
    assert "124" in provenance["published_counts"]
    assert "8-10" in provenance["published_counts"] or "8–10" in provenance["published_counts"]
    assert doc["call"]["point_radius_ft"] == 1.0
    assert doc["call"]["edge_ft"] == 0.0


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []
