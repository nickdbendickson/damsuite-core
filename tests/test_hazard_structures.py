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


def test_velocity_uses_its_own_geotransform():
    """A shifted velocity grid is sampled in world coordinates, not by index."""
    import numpy as np

    depth = np.zeros((3, 3))
    depth[1, 1] = 2.0
    gt_d = (0.0, 10.0, 0.0, 30.0, 0.0, -10.0)
    vel = np.full((3, 3), 1.0)
    vel[1, 0] = 9.0
    gt_v = (10.0, 10.0, 0.0, 30.0, 0.0, -10.0)
    rec = {"id": "v", "x": 15.0, "y": 15.0, "sources": [], "footprint": False,
           "area_ft2": None, "families": set(), "habitable": "Yes", "category": "Dwelling"}
    ND.evaluate_structures(
        [rec], depth, {"array": vel, "gt": gt_v, "nodata": -9999.0},
        gt=gt_d, nodata=-9999.0, point_radius_ft=1.0, edge_ft=0.0)
    assert rec["max_depth"] == 2.0
    assert rec["max_vel"] == 9.0


def test_geographic_cell_at_north_dakota_stays_at_20_m():
    """Latitude comes from the raster midpoint. Equator would call this coarser than 20 m."""
    import math
    import numpy as np

    lat = 47.0
    # Both sides are 19 m at 47 N, under the 20 m line. The longitude step
    # alone is over 20 m if it is measured at the equator.
    dx = 19.0 / (ND.M_PER_DEG_LON_EQ * math.cos(math.radians(lat)))
    dy = 19.0 / ND.M_PER_DEG_LAT
    assert ND.cell_size_m(dx, dy, geographic=True, lat=lat) < 20.0
    assert ND.neighbourhood_from_cell(ND.cell_size_m(dx, dy, geographic=True, lat=0.0))
    dep = np.full((3, 3), -9999.0)
    vel = np.zeros((3, 3))
    dep[1, 2], vel[1, 2] = 3.0, 1.0
    y_top = lat + 1.5 * dy
    gt = (0.0, dx, 0.0, y_top, 0.0, -dy)
    # centre of the middle cell
    x = 1.5 * dx
    y = y_top - 1.5 * dy
    rec = ND.make_structure("g", x, y, [("NDGISHUB", {
        "Add_Number": 1, "St_Name": "MAIN", "Place_Type": "Residence"})])
    ND.evaluate_structures(
        [rec], dep, vel, gt=gt, nodata=-9999.0, geographic=True, lat=None,
        point_radius_ft=1.0, edge_ft=0.0)
    assert rec["nodata_flag"] == ND.FLAG_DRY_REVIEW
    assert rec["max_depth"] is None
    assert rec["cell_m"] < 20.0


def test_a_newer_911_date_stays_counted():
    import datetime

    attrs = {"Add_Number": 10, "St_Name": "MAIN", "Place_Type": "unknown",
             "DateUpdate": "2024-06-01"}
    kept = ND.make_structure(
        "new", 0.0, 0.0, [("NDGISHUB", attrs)], lone_address=True, ms_none_within=True,
        ms_imagery=(datetime.date(2020, 1, 1), "test imagery"))
    assert kept["habitable"] == "Yes"
    old = dict(attrs)
    old["DateUpdate"] = "2010-01-01"
    dropped = ND.make_structure(
        "old", 0.0, 0.0, [("NDGISHUB", old)], lone_address=True, ms_none_within=True,
        ms_imagery=(datetime.date(2020, 1, 1), "test imagery"))
    assert dropped["habitable"] == "Unverified"


def test_nsi_sources_without_fd_id_are_not_one_unit():
    rec = ND.make_structure("two", 0.0, 0.0, [
        ("NSI", {"occtype": "RES1"}),
        ("NSI", {"occtype": "RES3", "pop2amu65": 8}),
    ])
    assert rec["persons"] >= 6
    assert "RES1" in rec["occupancy"] and "RES3" in rec["occupancy"]


def test_geographic_radius_grows_with_latitude():
    equator = ND.feet_to_map_units(20.0, geographic=True, lat=0.0)
    north = ND.feet_to_map_units(20.0, geographic=True, lat=47.0)
    assert north > equator


def _res(x, y, sid="r"):
    return ND.make_structure(sid, x, y, [("NDGISHUB", {
        "Add_Number": 1, "St_Name": "MAIN", "Place_Type": "Residence"})])


def test_point_reach_is_the_radius_plus_the_edge_buffer():
    """The plugin reads a point over r_disc + edge (structures.py line 3024).

    A 20 ft point with the default 5 ft edge reaches 25 ft. The wet cell
    centre is 7.2 m (23.6 ft) away: read at edge_ft 5, not read at edge_ft 0.
    """
    import numpy as np

    dep = np.zeros((5, 5))
    dep[2, 4] = 2.0
    gt = (0.0, 2.0, 0.0, 10.0, 0.0, -2.0)
    x, y = 9.0 - 7.2, 5.0
    assert 20.0 < 7.2 * ND.FT_PER_M <= 25.0
    wide = _res(x, y, "wide")
    narrow = _res(x, y, "narrow")
    ND.evaluate_structures([wide], dep, gt=gt, point_radius_ft=20.0, edge_ft=5.0)
    ND.evaluate_structures([narrow], dep, gt=gt, point_radius_ft=20.0, edge_ft=0.0)
    assert wide["max_depth"] == 2.0
    assert narrow["max_depth"] is None


def _nodata_grid(wet_rc):
    import numpy as np

    dep = np.full((5, 5), -9999.0)
    dep[wet_rc] = 3.0
    return dep, (0.0, 10.0, 0.0, 50.0, 0.0, -10.0)


def test_point_one_cell_outside_the_raster_reads_the_edge_neighbourhood():
    """Outside the raster is NoData (values_at returns NaN), as in the plugin.

    The 3x3 is clipped to the raster, so only a point within one cell of the
    edge can see a wet cell. A 10 m grid is not coarser than 20 m, so it is
    listed for review, not filled.
    """
    dep, gt = _nodata_grid((2, 0))
    rec = _res(-3.0, 25.0, "edge")
    ND.evaluate_structures([rec], dep, gt=gt, point_radius_ft=1.0, edge_ft=0.0)
    assert rec["nodata_flag"] == ND.FLAG_DRY_REVIEW
    assert rec["max_depth"] is None


def test_point_far_outside_the_raster_stays_dry_and_unflagged():
    dep, gt = _nodata_grid((2, 0))
    rec = _res(-500.0, 25.0, "far")
    ND.evaluate_structures([rec], dep, gt=gt, point_radius_ft=1.0, edge_ft=0.0)
    assert rec["nodata_flag"] is None
    assert rec["max_depth"] is None
    assert not ND.listed_for_review(rec)


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []


def test_dv_num_reads_us_thousands_groups_and_a_decimal_comma():
    """'2,000' is two thousand, not 2.0, and '1,234.5' parses (#44)."""
    assert ND._dv_num("2,000") == 2000.0
    assert ND._dv_num("1,234.5") == 1234.5
    assert ND._dv_num("12,345,678.25") == 12345678.25
    assert ND._dv_num("-1,234", 0) == -1234.0
    assert ND._dv_num("2,5") == 2.5                            # a decimal comma stays readable
    assert ND._dv_num("1234,56") == 1234.56
    assert ND._dv_num("1,2345") == 1.2345
    assert ND._dv_num("12,34.5", 0) == 0                       # neither form: the default
    assert ND._dv_num(" 1.5 ") == 1.5 and ND._dv_num(3) == 3.0 and ND._dv_num(2.25) == 2.25
    assert ND._dv_num("", 7) == 7 and ND._dv_num(None) is None and ND._dv_num("abc", 0) == 0
    assert ND.depth_of({"Max_Depth_ft": "1,250.25"}) == 1250.25
    assert ND.velocity_of({"Max_Vel_fps": "2,000"}) == 2000.0
    assert ND.velocity_of({"max_vel": 3.5}) == 3.5 and ND.velocity_of({}) == 0.0
    assert ND.depth_of({"max_depth": 1.25}) == 1.25 and ND.depth_of({}) is None
