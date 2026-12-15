"""Stage 2 chart rules, from the DWR plugin tests. No QGIS and no PNG.

Expected values are the plugin's. The parts that are not this stage are
not ported: matplotlib drawing, source-file labels, the unverified
worklist, and the ND class (a judgment-zone house is not labelled MEDIUM
as a dam class here).

Sources, commit 7e7a1cc0d270059fed43919092762d06028b4fb9 (these files are
unchanged since 105f50917f41e302b886ae041c239fd49ad04943):

* DamSafety_Hazard/tests/test_dvchart.py — zone equals tm11_curves.zone,
  a depth on the high boundary is high, mobile vs house chart, and the
  high / MEDIUM / low summary.
* DamSafety_Hazard/tests/test_dvchart_smooth.py — the table hash, the
  smoothed line staying within the stated feet of the table, and zones
  still coming from the table. The PNG and the Runner/Screening SVG are
  not ported.
* DamSafety_Hazard/tests/test_dv_peak_pair.py — the zone is the peak
  depth and the peak velocity, not a DV raster cell. The QGIS sampler
  and the consequences DV product are not ported.
* DamSafety_Hazard/tests/test_judgment_zone_medium_rule.py — the two
  review houses are in the judgment zone, and 6 ft at 6 ft/s is high.
  classify_nd is not ported.
* DamSafety_Hazard/tests/test_zone_colors_reg05.py — the chart fills.
  The QML, helpers, styles, xlsx and chartsign copies are not in this
  package.
"""

import copy
import random
import sys

from damsuite_core.hazard import charts as CH
from damsuite_core.hazard.structures import peak_wet_cells, velocity_of


SHA_BEFORE = "2fb490ca2f08"  # table_sha256() prefix pinned by test_dvchart_smooth.py
TABLE_SHA256 = "2fb490ca2f082ff3939a7990351484a81f91f2ceee052e6331c4f0ab2c8a4a2f"

# test_zone_colors_reg05.py
STD_COLORS = {"high": "#EF9897", "judgment": "#F9F4A3", "low": "#C4E0AD"}
OLD_COLORS = ("#F44336", "#FFEB3B", "#4CAF50", "#FBE7B5", "#F4B6B0", "#E8F3E8",
              "244,67,54", "255,235,59", "76,175,80")
ZONE_NAMES = {1: "HIGH DANGER ZONE", 2: "JUDGMENT ZONE", 3: "LOW DANGER ZONE"}

# test_judgment_zone_medium_rule.py. (struct id, depth ft, velocity ft/s)
H2801 = (4010, 3.10, 0.11)   # DWR-2801 Absaraka r4, 82 15th Ave N
H4031 = (9953, 2.11, 6.95)   # DWR-4031 Washek toe run


def _rec(**kw):
    d = {"id": kw.pop("id", 1), "habitable": "Yes", "acer_type": "House on foundation",
         "max_depth": 1.5, "max_vel": 1.0, "families": set(), "sources": [], "reviewed": ""}
    d.update(kw)
    return d


def _nine(**kw):
    kw.setdefault("families", {"NDGISHUB"})
    kw.setdefault("sources", [{"family": "NDGISHUB", "addr_text": "100 MAIN ST"}])
    return _rec(**kw)


def _filter_structs():
    """test_dvchart.py lines 64-77."""
    return [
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


def _roughness(pts):
    """Sum of |second difference| of depth. test_dvchart_smooth.py."""
    d = [p[1] for p in pts]
    return sum(abs(d[i - 1] - 2 * d[i] + d[i + 1]) for i in range(1, len(d) - 1))


def _table_on_grid(kind, level, n=CH.DRAW_POINTS):
    vmax = CH.AXES[kind][0]
    return [(vmax * k / (n - 1), CH.depth_at(kind, level, vmax * k / (n - 1))) for k in range(n)]


def test_table_sha256_is_the_signed_off_table():
    assert CH.table_sha256() == TABLE_SHA256
    assert CH.table_sha256().startswith(SHA_BEFORE)
    assert CH.check() == []


def test_chart_zone_matches_zone_on_800_points_and_on_the_boundary():
    """test_dvchart.py: the zone stored on the point is tm11_curves.zone.

    A depth on the high boundary is high (the higher zone, ND 5.3), not judgment.
    """
    rng = random.Random(20261112)
    n = 800
    for i in range(n):
        kind = CH.KIND_HOUSE if i % 2 == 0 else CH.KIND_MOBILE
        vm, dm = CH.AXES[kind]
        v = rng.random() * vm
        d = rng.random() * dm
        acer = "Mobile home" if kind == CH.KIND_MOBILE else "House on foundation"
        got = CH.assign_zones([{
            "id": str(i), "depth_ft": d, "velocity_fps": v, "acer_type": acer,
        }])[0]
        assert got["zone"] == CH.zone(kind, d, v)
        assert got["chart"] == kind
    _lo, hi = CH.thresholds("house", 5.0)
    on = CH.assign_zones([{
        "id": "9", "depth_ft": hi, "velocity_fps": 5.0, "acer_type": "House on foundation",
    }])[0]
    assert on["zone"] == CH.HIGH == "high"


def test_house_and_mobile_charts_and_the_summary_text():
    """test_dvchart.py plotted ids, chart kind, and the high / MEDIUM / low line."""
    structs = _filter_structs()
    got = CH.chart(structs)
    ids = {p["id"] for p in got["points"]}
    assert ids == {"1", "3", "7"}
    by_id = {p["id"]: p for p in got["points"]}
    assert by_id["1"]["chart"] == CH.KIND_HOUSE
    assert by_id["7"]["chart"] == CH.KIND_MOBILE
    assert by_id["1"]["zone"] == "low"
    assert by_id["3"]["zone"] == "low"
    assert by_id["7"]["zone"] == "low"
    assert by_id["3"]["role"] == "reviewed_habitable"
    assert got["text"] == "3 plotted habitable structure(s): 0 high, 0 MEDIUM (judgment), 3 low"
    assert got["note"] == (
        "2 unreviewed non-911 wet structure(s) are not plotted (ND 911 address "
        "points are the only habitable points on this chart until an engineer "
        "reviews them in Hazard); 1 of them Hazard already flags as habitable - "
        "they appear here only after that review"
    )
    assert structs[1]["habitable"] == "Yes"
    assert "zone" not in structs[0]

    deep = _nine(id=10, max_depth=8.0, max_vel=10.0)
    mid = _nine(id=11, max_depth=3.5, max_vel=1.0)
    meta = {"dam_id": "DWR-0000", "dam_name": "Test Dam", "source": "Runner",
            "run_date": "2026-11-12"}
    built = CH.chart([deep, mid, structs[1], structs[2], structs[6]], meta=meta)
    assert {p["id"] for p in built["points"]} == {"10", "11", "3", "7"}
    zones = {p["id"]: p["zone"] for p in built["points"]}
    assert zones == {"10": "high", "11": "judgment", "3": "low", "7": "low"}
    assert built["text"] == "4 plotted habitable structure(s): 1 high, 1 MEDIUM (judgment), 2 low"
    assert "MEDIUM (judgment)" in built["text"] and "high" in built["text"]
    assert "unreviewed non-911" in " ".join(built["title"])
    csv_zone = {p["id"]: CH.zone_csv(p["zone"]) for p in built["points"]}
    assert csv_zone == {"10": "high", "11": "MEDIUM", "3": "low", "7": "low"}
    assert CH.CSV_ZONE_COLUMN == "zone"
    assert any(p["role"] == "reviewed_habitable" for p in built["points"])


def test_no_velocity_title_uses_zero_feet_per_second():
    """dvchart.py title_lines: a missing velocity raster is drawn at 0 ft/s."""
    meta = {"dam_id": "X", "source": "Runner", "run_date": "2026-11-12", "no_velocity": True}
    got = CH.chart([_nine(id=1, max_depth=3.0, max_vel=0.0)], meta=meta)
    assert got["points"][0]["zone"] == "judgment"
    assert got["points"][0]["zone"] == CH.zone("house", 3.0, 0.0)
    assert "No velocity raster; points are shown at 0 ft/s (depth only)" in got["title"][2]


def test_smoothed_lines_do_not_change_the_zone():
    """test_dvchart_smooth.py, the classification and the drawing geometry.

    The PNG assertion and the nd_hazard SVG load are not this stage. The
    four house zones that test prints are pinned here.
    """
    assert [CH.zone("house", d, v) for d, v in (
        (1.0, 2.0), (4.0, 3.0), (7.0, 3.0), (0.5, 21.0))] == [
            "low", "judgment", "high", "judgment"]
    curves_before = copy.deepcopy(CH.CURVES)
    for kind in ("house", "mobile"):
        vmax, dmax = CH.AXES[kind]
        for level in ("low", "high"):
            line = CH.drawn_line(kind, level)
            assert len(line) == CH.DRAW_POINTS
            assert line[0][0] == 0.0 and abs(line[-1][0] - vmax) < 1e-9
            assert all(0.0 <= d <= dmax for _v, d in line)
            worst = max(abs(d - CH.depth_at(kind, level, v)) for v, d in line)
            lim = 0.03 if kind == "house" else 0.01
            assert worst <= lim, (kind, level, worst)
            r_s, r_t = _roughness(line), _roughness(_table_on_grid(kind, level))
            assert r_s < 0.8 * r_t, (kind, level, r_s, r_t)
        lo, hi = CH.drawn_line(kind, "low"), CH.drawn_line(kind, "high")
        assert all(a[1] <= b[1] for a, b in zip(lo, hi))
        worst_both = max(
            max(abs(d - CH.depth_at(kind, lv, v)) for v, d in CH.drawn_line(kind, lv))
            for lv in ("low", "high"))
        assert abs(CH.drawn_offset_ft(kind) - worst_both) < 1e-12
        poly = CH.drawn_polygons(kind)
        assert set(poly) == {"low", "judgment", "high"}
        assert poly["high"][-2:] == [(vmax, dmax), (0.0, dmax)]
        drawn = CH.drawn_zone_polygons(kind)
        assert drawn["judgment"] == CH.drawn_polygons(kind)["judgment"]
        assert (drawn["v_max"], drawn["d_max"]) == CH.AXES[kind]
        for level in ("low", "high"):
            for v in (1.25, 7.3, 12.6):
                t = CH.depth_at(kind, level, v)
                z_on = CH.zone(kind, t, v)
                want = CH.HIGH if level == "high" else CH.JUDGMENT
                assert z_on == want or (t <= 0 and z_on == CH.LOW), (kind, level, v, z_on)
    tail = [(v, d) for v, d in CH.drawn_line("house", "low") if v >= 19.0]
    assert tail and all(d == 0.0 for _v, d in tail)
    near = [d for v, d in CH.drawn_line("house", "low") if 18.0 <= v < 19.0]
    assert near and near[-1] <= 0.03
    assert CH.CURVES == curves_before
    pts = CH.smooth_points(
        [0, 1, 2, 3, 4, 5, 6, 7, 8], [2, 1.95, 1.8, 1.5, 1.0, 0.5, 0.0, 0.0, 0.0],
        d_max=3.0, n=81)
    assert all(d == 0.0 for v, d in pts if v >= 6.0)
    assert abs(pts[0][1] - 2.0) < 0.05
    assert CH.smooth_points([0, 1], [1, 0]) == [(0.0, 1.0), (1.0, 0.0)]
    note = CH.smoothing_note()
    assert "smoothed" in note and "0.02 ft" in note


def test_older_core_without_smoothed_lines_draws_the_table():
    """test_dvchart_smooth.py: no drawn_polygons means the table segments, and no note."""
    saved_poly = CH.drawn_polygons
    saved_off = CH.drawn_offset_ft
    try:
        del CH.drawn_polygons
        del CH.drawn_offset_ft
        assert CH.drawn_zone_polygons("house")["judgment"] == CH.zone_polygons("house")["judgment"]
        assert CH.smoothing_note() == ""
        assert CH.zone("house", 4.0, 3.0) == "judgment"
    finally:
        CH.drawn_polygons = saved_poly
        CH.drawn_offset_ft = saved_off


def test_zone_colours_are_the_reg05_figure_fills():
    """test_zone_colors_reg05.py: the fills the chart would paint.

    helpers.py, styles.py, the QML files, xlsx_zone_fill.py, chartsign.py
    and nd_hazard.py are not in this package, so the source scan is not
    ported. The colours themselves are.
    """
    assert CH.COLORS == STD_COLORS
    assert CH.ZONE_NAMES_REG05 == ZONE_NAMES
    assert CH.ZONE_LABELS[1] == "HIGH"
    assert CH.ZONE_LABELS[2] == "JUDGMENT"
    assert CH.ZONE_LABELS[3] == "LOW"
    blob = " ".join(CH.COLORS.values()).lower()
    for old in OLD_COLORS:
        assert old.lower() not in blob


def test_review_houses_are_judgment_and_a_deep_house_is_high():
    """test_judgment_zone_medium_rule.py: the zone of the two review houses.

    The ND rule that labels a judgment-zone house MEDIUM, and TM 11 lives
    in jeopardy, are stage 4 (nd_class). This stage does not assign them.
    """
    for sid, depth, vel in (H2801, H4031):
        assert CH.zone("house", depth, vel) == "judgment", sid
    assert CH.zone("house", 6.0, 6.0) == "high"
    assert not hasattr(CH, "classify_nd")
    assert not hasattr(CH, "classify_tm11")


def test_zone_reads_the_peak_pair_not_a_dv_raster():
    """test_dv_peak_pair.py: zone the pair (3 ft, 4 ft/s), not a DV cell of 999.

    Option C peaks of 3 and 4 from different cells are stage 1
    (peak_wet_cells). The chart zones that pair. A DV raster value is not
    an input. Consequences leaves DV unset when velocity is unknown at
    every wet cell; the chart's own rule (velocity_of) reads that as
    0 ft/s. Both are the plugin's. The QGIS sampler and the Notes strings
    are not ported.
    """
    depth, vel, n_wet = peak_wet_cells([3.0, 2.0, float("nan"), 0.0], [1.0, 4.0, 9.0, 8.0])
    assert (depth, vel, n_wet) == (3.0, 4.0, 2)
    got = CH.assign_zones([{
        "id": "1", "depth_ft": depth, "velocity_fps": vel,
        "acer_type": "House on foundation", "dv_raster": 999.0,
    }])[0]
    assert got["zone"] == "judgment"
    assert got["zone"] == CH.zone("house", 3.0, 4.0)
    assert CH.zone("house", 999.0, 999.0) == "high"
    assert got["zone"] != CH.zone("house", 999.0, 999.0)
    assert velocity_of({"max_depth": 3.0, "max_vel": None}) == 0.0
    assert CH.zone("house", 3.0, 0.0) == "judgment"


def test_assign_zones_does_not_mutate_the_point_or_draw():
    point = {"id": "1", "depth_ft": 3.0, "velocity_fps": 4.0, "acer_type": "House on foundation"}
    original = dict(point)
    got = CH.assign_zones([point])[0]
    assert point == original
    assert got["zone"] == "judgment"
    assert "png" not in CH.chart([_nine(id=1)])
    assert "matplotlib" in CH.PLOTTING_LEFT_OUT
    assert not hasattr(CH, "draw")
    assert "matplotlib" not in sys.modules


def test_no_qgis_or_flood_engine_loaded():
    bad = [
        name for name in sys.modules
        if name == "qgis" or name.startswith("qgis.")
        or "lisflood" in name.lower() or "anuga" in name.lower() or "hecras" in name.lower()
    ]
    assert bad == []
