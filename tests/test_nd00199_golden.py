"""ND00199 golden screening run. No QGIS and no flood engine.

The science modules recompute the fixture. A shifted pin fails. Published
baselines in ``nd00199_case.REFERENCE`` stay at the numbers cited below even
when a module returns something else. See ``tests/fixtures/nd00199/golden.json``
for the provenance of each pin.
"""

import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import nd00199_case as case  # noqa: E402


pytest.importorskip("scipy.ndimage")


def _golden():
    with open(case.GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def test_golden_fixture_matches_the_science_modules():
    fresh = json.loads(case.canonical())
    assert _golden() == fresh
    assert case.canonical() == case.canonical()


def test_routed_curve_stays_on_the_toe(monkeypatch):
    """analyze_dam drops the bed to pool - 0.1 m. The golden call keeps the bed on the toe."""
    import damsuite_core.screening.science.breach_hydro as bh

    seen = []
    real = bh.extend_below_pool

    def wrapped(e, v, bed_elev, exponent=2.0, n=15):
        seen.append((float(e[0]), float(bed_elev), int(len(e))))
        return real(e, v, bed_elev, exponent, n)

    monkeypatch.setattr(bh, "extend_below_pool", wrapped)
    case.route(case._storage_m3(), case.INPUTS["curve_steps"], case.INPUTS["curve_exponent"])
    assert seen, "analyze_dam did not build a storage curve"
    toe, bed, n_points = seen[0]
    assert n_points == case.INPUTS["curve_steps"] + 1
    assert bed >= toe - 0.05
    assert bed == pytest.approx(toe, abs=1e-9)


def test_recorded_hydrograph_is_the_screening_router():
    text = case.hydrograph_text()
    recorded = Path(case.HYDROGRAPH_PATH).read_text(encoding="utf-8")
    assert recorded == text
    rows = [line.split(",") for line in recorded.strip().splitlines()[1:]]
    q = [float(pair[1]) for pair in rows]
    t = [float(pair[0]) for pair in rows]
    pinned = _golden()["computed"]["hydrograph"]
    assert q[0] == 0.0 and q[-1] == 0.0
    assert max(q) == pytest.approx(pinned["qp_m3s"], abs=5e-7)
    assert t[q.index(max(q))] == pytest.approx(pinned["tp_s"], abs=5e-5)
    assert pinned["series_sha256"] == case._sha256(text)
    assert "lisflood" not in recorded.lower()
    assert "anuga" not in recorded.lower()
    assert "hec-ras" not in recorded.lower()


def test_published_baselines_stay_put():
    """The baselines are the published numbers. They are not the module output."""
    ref = case.REFERENCE
    assert ref["runner_peak_cfs"] == 25801
    assert ref["runner_storage_m3"] == 1992690
    assert ref["runner_storage_exponent"] == 1.9
    assert ref["navd88_top_of_dam_ft"] == 1071.09
    assert ref["dem_top_of_dam_ft"] == 1069.1171681161313
    assert ref["screening_storage_acft"] == 1615.496
    assert ref["domain_storage_acft"] == 1615.5
    assert ref["inventory_storage_rounded_acft"] == 1616
    assert ref["unguarded_dem_storage_acft"] == 28701
    assert ref["normal_pool_area_ac"] == 111.643
    assert ref["max_pool_area_ac"] == 154.5
    assert ref["height_ft"] == 27.5
    assert ref["dam_length_ft"] == 1700
    assert ref["reach_length_mi"] == 16
    assert ref["max_extent_mi"] == 20
    assert ref["crs_reference_case"] == "EPSG:26914"
    assert ref["crs_screening_record"] == "EPSG:5070"
    assert ref["screening_record_triage"] == "not run"

    doc = _golden()
    assert doc["reference"] == ref
    peak = doc["computed"]["hydrograph"]["qp_cfs"]
    assert peak != ref["runner_peak_cfs"]
    assert doc["findings"]["hydrograph_peak"]["delta_cfs"] == round(peak - ref["runner_peak_cfs"], 3)
    assert doc["findings"]["hydrograph_peak"]["runner_baseline_cfs"] == 25801
    assert doc["computed"]["storage"]["standin_total_acft"] != ref["unguarded_dem_storage_acft"]
    assert doc["findings"]["storage_volume"]["runner_baseline_m3"] == 1992690
    assert doc["findings"]["top_of_dam"]["navd88_ft"] == 1071.09
    assert doc["findings"]["top_of_dam"]["dem_ft"] == 1069.1171681161313
    assert doc["findings"]["top_of_dam"]["delta_ft"] != 0
    assert doc["computed"]["breach_direction"]["flow_az_deg"] != (
        doc["computed"]["published_geometry"]["inflow_bearing_deg"]
    )
    assert doc["computed"]["domain"]["starting_radius_m"] == 1500
    assert doc["computed"]["domain"]["starting_radius_1615_5_acft_m"] == 1500


def test_provenance_names_the_source_of_each_pin():
    provenance = _golden()["provenance"]
    for key in (
        "breach_direction", "hydrograph", "storage", "reservoir",
        "domain", "triage", "top_of_dam", "where",
    ):
        assert provenance[key].strip()
    assert "25,801" in provenance["hydrograph"]
    assert "28,701" in provenance["storage"]
    assert "1,071.09" in provenance["top_of_dam"]
    assert "1,500 m" in provenance["domain"]
    assert "SOURCE.json" in provenance["where"]
    assert "curve_DWR-2801.csv" in provenance["hydrograph"]


def test_standin_grid_stays_small():
    _dem, _water, _gt, _cell, _pool, _crest, _elev = case._dem_arrays()
    assert _dem.size < 10000


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []
