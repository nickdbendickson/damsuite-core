"""ND00199 hazard stage-2 golden. No QGIS, no flood model, no PNG.

The fixture pins the ACER TM-11 zone of each stage-1 stand-in chart point.
A flipped zone fails. The published classes (Mac Boann Significant, PC
LISFLOOD-FP High) stay in the fixture even though the stand-in does not
produce them. FIND-3BCA9743 stays High by structures with no per-structure
zones. See tests/fixtures/nd00199/hazard_charts.json.
"""

import json
import sys
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import nd00199_charts as case  # noqa: E402
import nd00199_hazard as stage1  # noqa: E402


# Zones from charts.zone on the stage-1 depths and velocities. These
# literals are the pin. Updating the JSON without these is not enough.
# zone_csv is the cell dvchart.write_csv would write (judgment -> MEDIUM).
PLUGIN = {
    "nd00199-30m-911": {
        "chart": "house", "zone": "judgment", "zone_csv": "MEDIUM",
        "depth_ft": 3.0, "velocity_fps": 4.0, "role": "911", "trace_depth": False,
        "acer_type": "Habitable",
    },
    "nd00199-30m-east-911": {
        "chart": "house", "zone": "judgment", "zone_csv": "MEDIUM",
        "depth_ft": 3.0, "velocity_fps": 1.0, "role": "911", "trace_depth": False,
        "acer_type": "Habitable",
    },
    "nd00199-30m-lot12": {
        "chart": "mobile", "zone": "high", "zone_csv": "high",
        "depth_ft": 3.0, "velocity_fps": 1.0, "role": "911", "trace_depth": False,
        "acer_type": "Mobile home",
    },
    "nd00199-30m-reviewed": {
        "chart": "house", "zone": "judgment", "zone_csv": "MEDIUM",
        "depth_ft": 3.0, "velocity_fps": 1.0, "role": "reviewed_habitable",
        "trace_depth": False, "acer_type": "House on foundation",
    },
    "nd00199-15x25-911": {
        "chart": "house", "zone": "judgment", "zone_csv": "MEDIUM",
        "depth_ft": 3.0, "velocity_fps": 4.0, "role": "911", "trace_depth": False,
        "acer_type": "Habitable",
    },
    "nd00199-30m-footprint": {
        "chart": "house", "zone": "judgment", "zone_csv": "MEDIUM",
        "depth_ft": 3.0, "velocity_fps": 4.0, "role": "911", "trace_depth": False,
        "acer_type": "Habitable",
    },
}

# Stage 1 structures that are not chart points. They stay without a zone.
NO_ZONE = (
    "nd00199-10m-911",
    "nd00199-20m-911",
    "nd00199-30m-finite0",
    "nd00199-30m-nowet",
    "nd00199-15x20-911",
    "nd00199-30m-nsi",
    "nd00199-30m-fema",
    "nd00199-30m-barn",
    "nd00199-30m-tower",
    "nd00199-30m-singlewide",
)

SUMMARY = "6 plotted habitable structure(s): 1 high, 5 MEDIUM (judgment), 0 low"


def _golden():
    with open(case.GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _by_id(rows):
    return {r["id"]: r for r in rows}


def test_golden_fixture_matches_the_stage2_rules():
    structs, _flags, _chart = stage1.build()
    fresh = case.canonical_document(structs)
    assert _golden() == fresh
    again = case.canonical_document(stage1.build()[0])
    assert again == fresh


def test_plugin_zones_are_the_ones_in_the_fixture():
    """Each stand-in chart point's zone is the plugin chart's zone."""
    doc = _golden()
    got = _by_id(doc["points"])
    assert set(got) == set(PLUGIN)
    for sid, expect in PLUGIN.items():
        for key, value in expect.items():
            assert got[sid][key] == value, "{} {}".format(sid, key)
    missing = _by_id(doc["no_zone"])
    assert set(missing) == set(NO_ZONE)
    for row in doc["no_zone"]:
        assert row["zone"] is None
    assert doc["summary"]["text"] == SUMMARY
    assert doc["summary"]["counts"]["high"] == 1
    assert doc["summary"]["counts"]["judgment"] == 5
    assert doc["summary"]["counts"]["low"] == 0
    assert doc["summary"]["counts"]["total"] == 6
    assert doc["summary"]["counts"]["911"] == 5
    assert doc["summary"]["counts"]["reviewed_habitable"] == 1
    assert doc["summary"]["left_out"] == {
        "dry": 0, "unreviewed_non911": 3, "unreviewed_non911_habitable": 1,
        "not_plotted": 1, "no_depth": 6,
    }


def test_a_changed_zone_does_not_match_the_fixture():
    structs, _flags, _chart = stage1.build()
    fresh = case.canonical_document(structs)
    fresh = json.loads(json.dumps(fresh))
    fresh["points"][0]["zone"] = "high"
    assert fresh != _golden()


def test_published_classes_are_not_the_stand_in():
    doc = _golden()
    ref = doc["reference"]
    assert ref == stage1.REFERENCE
    assert ref["mac_boann_class"] == "Significant"
    assert ref["mac_boann_habitable_wet"] == "about 8-10"
    assert ref["pc_lisflood_class"] == "High"
    assert ref["pc_lisflood_lij"] == 21.3
    assert ref["pc_lisflood_habitable_wet"] == 124
    for finding in doc["findings"].values():
        assert finding["absorbed"] is False
    for row in doc["side_by_side"]:
        assert row["absorbed"] is False
        assert row["this_stage"] != row["published_class"]
    klass = doc["findings"]["published_class"]
    assert klass["stand_in_summary"] == SUMMARY
    assert klass["stand_in_summary"] != "Significant"
    assert klass["published_mac_boann_class"] == "Significant"
    assert klass["published_pc_lisflood_class"] == "High"
    assert klass["stand_in_high"] == 1
    assert klass["stand_in_judgment"] == 5
    wet = doc["findings"]["habitable_wet_count"]
    assert wet["stand_in_chart_points"] == 6
    assert wet["stand_in_chart_points"] != 124
    assert wet["published_pc_lisflood_fp"] == 124
    assert wet["published_mac_boann"] == "about 8-10"
    assert "class" not in doc["summary"]


def test_the_second_dam_has_no_invented_zones():
    second = _golden()["second_dam"]
    assert second["id"] == "FIND-3BCA9743"
    assert second["published"] == "High by structures"
    assert second["pinned_zones"] is None
    assert "still missing" in second["why"]
    finding = _golden()["findings"]["second_dam_zones"]
    assert finding["absorbed"] is False
    assert finding["pinned_zones"] is None
    assert finding["published"] == "High by structures"


def test_stage1_golden_still_has_no_zone_on_its_rows():
    """Stage 2 does not absorb a zone into the stage 1 fixture."""
    with open(stage1.GOLDEN_PATH, encoding="utf-8") as fh:
        doc = json.load(fh)
    for row in doc["structures"]:
        assert "zone" not in row
    assert doc["findings"]["habitable_wet_count"]["absorbed"] is False
    assert doc["findings"]["habitable_wet_count"]["stand_in_chart_points"] == 6


def test_provenance_names_the_source_of_each_zone():
    doc = _golden()
    provenance = doc["provenance"]
    assert "tm11_curves.py" in provenance["where"]
    assert "dvchart.py" in provenance["where"]
    assert "7e7a1cc0d270059fed43919092762d06028b4fb9" in provenance["where"]
    assert "105f50917f41e302b886ae041c239fd49ad04943" in provenance["where"]
    assert "draw()" in provenance["where"]
    for sid, expect in PLUGIN.items():
        assert sid in provenance
        assert expect["zone"] in provenance[sid]
    assert "no_zone" in provenance["no_zone"] or "no zone" in provenance["no_zone"]
    assert "Significant" in provenance["published_classes"]
    assert "124" in provenance["published_classes"]
    assert "absorbed" in provenance["published_classes"]
    assert doc["plotting"].startswith("The chart PNG is not drawn")
    assert doc["files_unchanged_since_stage1_commit"] is True


def test_chart_does_not_write_a_zone_onto_the_stage1_record():
    structs, flags, _chart = stage1.build()
    case.canonical_document(structs)
    for rec in structs:
        assert "zone" not in rec
    for flag in flags:
        assert "zone" not in flag


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []
