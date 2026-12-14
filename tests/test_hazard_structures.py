"""Stage 1 rules, copied from the DWR plugin tests. No QGIS and no flood model.

The assertions are the ones in DamSafety_Core/tests/test_nodata_sample.py and
the habitable-only cases in DamSafety_Hazard/tests/test_dvchart.py. ACER zones
are not compared: that is stage 2.
"""

import math
import sys

from damsuite_core.hazard import structures as ND


US_FT = 0.3048006096012192


def test_threshold_is_strictly_greater_than_20():
    assert ND.NODATA_NEIGHBOURHOOD_MIN_CELL_M == 20.0
    assert ND.neighbourhood_from_cell(20.0) is False
    assert ND.neighbourhood_from_cell(20.0000001) is True
    assert ND.neighbourhood_from_cell(19.999) is False
    assert ND.neighbourhood_from_cell(None) is False
    assert ND.nodata_policy(10.0)["neighbourhood_allowed"] is False
    assert ND.nodata_policy(20.0)["neighbourhood_allowed"] is False
    assert ND.nodata_policy(30.0)["neighbourhood_allowed"] is True


def test_finite_zero_is_not_nodata():
    assert ND.is_nodata(0.0) is False
    assert ND.is_nodata(0) is False
    assert ND.is_wet_value(0.0) is False
    assert ND.is_nodata(float("nan")) is True
    assert ND.is_nodata(None) is True
    assert ND.is_wet_value(1.5) is True


def test_option_c_peaks_from_different_cells():
    got = ND.peak_wet_cells([3.0, 2.0, float("nan"), 0.0], [1.0, 4.0, 9.0, 8.0])
    assert got == (3.0, 4.0, 2)


def test_resolve_10m_and_20m_score_dry_when_neighbour_wet():
    peak = (3.0, 4.0, 2)
    for cell in (10.0, 20.0):
        r = ND.resolve_nodata(True, peak, ND.nodata_policy(cell))
        assert r["sampling"] == ND.SAMPLING_CENTRE_NODATA_DRY
        assert r["flag"] == ND.FLAG_DRY_REVIEW
        assert r["neighbourhood"] is False
        assert r["depth"] == 0.0
        assert r["cell_m"] == cell


def test_resolve_30m_uses_neighbourhood_peak():
    peak = (3.0, 4.0, 2)
    r = ND.resolve_nodata(True, peak, ND.nodata_policy(30.0))
    assert r["sampling"] == ND.SAMPLING_NEIGHBOURHOOD
    assert r["flag"] == ND.FLAG_NEIGHBOURHOOD
    assert r["neighbourhood"] is True
    assert r["depth"] == 3.0 and r["velocity"] == 4.0


def test_resolve_no_wet_neighbour_is_dry_and_unflagged():
    for cell in (10.0, 20.0, 30.0):
        r = ND.resolve_nodata(True, None, ND.nodata_policy(cell), plain_sampling="plain")
        assert r["sampling"] == "plain"
        assert r["flag"] is None
        assert r["depth"] == 0.0


def test_finite_centre_is_not_resolved_here():
    r = ND.resolve_nodata(False, (3.0, 4.0, 2), ND.nodata_policy(30.0), plain_sampling="centre")
    assert r["sampling"] == "centre" and r["flag"] is None and r["depth"] is None


def test_nonsquare_cell_uses_the_larger_side():
    assert abs(ND.cell_size_m(15.0, 25.0) - 25.0) < 1e-12
    assert ND.neighbourhood_from_cell(ND.cell_size_m(15.0, 25.0)) is True
    assert ND.neighbourhood_from_cell(ND.cell_size_m(15.0, 20.0)) is False


def test_cell_size_in_us_survey_feet_is_converted_to_metres():
    m50 = ND.cell_size_m(50.0, 50.0, linear_units=US_FT)
    m80 = ND.cell_size_m(80.0, 80.0, linear_units=US_FT)
    assert abs(m50 - 50.0 * US_FT) < 1e-12
    assert abs(m80 - 80.0 * US_FT) < 1e-12
    assert ND.neighbourhood_from_cell(m50) is False
    assert ND.neighbourhood_from_cell(m80) is True


def test_geographic_cell_uses_metres_per_degree():
    dx = dy = 0.0002
    lat = 47.0
    w, h = ND.cell_sides_m(dx, dy, geographic=True, lat=lat)
    assert abs(h - dy * ND.M_PER_DEG_LAT) < 1e-9
    assert abs(w - dx * ND.M_PER_DEG_LON_EQ * math.cos(math.radians(lat))) < 1e-9
    assert ND.cell_size_m(dx, dy, geographic=True, lat=lat) == max(w, h)


def test_neighbourhood_centres_are_the_3x3():
    gt = (0.0, 30.0, 0.0, 150.0, 0.0, -30.0)
    xs, ys = ND.neighbourhood_centres(gt, 5, 5, [(75.0, 75.0)])
    assert len(xs) == 9
    assert (75.0, 75.0) in list(zip(xs, ys))
    assert (45.0, 75.0) in list(zip(xs, ys))
    assert (105.0, 105.0) in list(zip(xs, ys))


def test_notes():
    n = ND.note_for_flag(ND.FLAG_NEIGHBOURHOOD, cell_m=30.0)
    assert "nodata_neighbourhood" in n and "30 m" in n
    n = ND.note_for_flag(ND.FLAG_DRY_REVIEW, cell_m=10.0)
    assert "nodata_dry_review" in n and "10 m" in n
    assert ND.note_for_flag(None) is None


def _rec(**kw):
    d = {"id": kw.pop("id", 1), "habitable": "Yes", "acer_type": "House on foundation",
         "max_depth": 1.5, "max_vel": 1.0, "families": set(), "sources": [], "reviewed": ""}
    d.update(kw)
    return d


def _nine(**kw):
    kw.setdefault("families", {"NDGISHUB"})
    kw.setdefault("sources", [{"family": "NDGISHUB", "addr_text": "100 MAIN ST"}])
    return _rec(**kw)


def test_911_detection_matches_the_chart_test():
    assert ND.has_911(_nine())
    assert ND.has_911({"ND_Address_Points": "2", "Sources": "NSI"})
    assert ND.has_911({"Sources": "FEMA_STRUCTURES;NDGISHUB;NSI", "ND_Address_Points": "0"})
    assert not ND.has_911(_rec(
        families={"NSI", "FEMA_STRUCTURES"}, sources=[{"family": "NSI"}],
        Address="15681 35TH STREET SOUTHEAST", Sources="FEMA_STRUCTURES;NSI"))
    assert not ND.has_911({})


def test_habitable_only_filter_matches_the_chart_test():
    """test_dvchart.py select() cases. Zones are not part of this stage."""
    structs = [
        _nine(id=1, max_depth=2.0, max_vel=1.0),
        _rec(id=2, families={"NSI"}, habitable="Yes", max_depth=3.0, max_vel=2.0),
        _rec(id=3, families={"NSI", "FEMA_STRUCTURES"}, habitable="Yes",
             max_depth=2.5, max_vel=1.2,
             reviewed="pierred 2026-11-12 (category: Dwelling)"),
        _rec(id=4, families={"NSI"}, habitable="Unverified", max_depth=1.0, max_vel=0.5),
        _nine(id=5, habitable="Unverified", max_depth=1.2, max_vel=0.4),
        _rec(id=6, families={"NSI"}, habitable="Yes", max_depth=0.0, max_vel=0.0),
        _nine(id=7, acer_type="Mobile home", max_depth=1.8, max_vel=2.0),
    ]
    sel = ND.habitable_only(structs)
    ids = {p["id"] for p in sel["points"]}
    assert ids == {"1", "3", "7"}
    roles = {p["id"]: p["role"] for p in sel["points"]}
    assert roles["3"] == ND.ROLE_REVIEWED
    assert roles["1"] == ND.ROLE_911
    assert "zone" not in sel["points"][0]
    assert sel["left_out"]["unreviewed_non911"] == 2
    assert sel["left_out"]["unreviewed_non911_habitable"] == 1
    assert sel["left_out"]["not_plotted"] == 1
    assert sel["left_out"]["dry"] == 1
    assert structs[1]["habitable"] == "Yes"
    assert structs[2]["reviewed"].startswith("pierred")


def test_a_review_of_no_keeps_a_911_point_off_the_chart():
    rec = _nine(id=9, max_depth=2.0, reviewed_habitable="no")
    assert ND.habitability_status(rec) == (ND.NO, ND.BASIS_REVIEWED_NOT)
    assert ND.role_of(rec) == "not_plotted"
    assert ND.habitable_only([rec])["points"] == []


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []
