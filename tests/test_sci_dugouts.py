"""Dugout matcher. The pure half of DamSafety_Screening/tests/test_dwr_dugouts.py.

The tool-1 half of that file drives the QGIS algorithm. The step test covers
the same exclude / keep decision on a GeoPackage.
"""
from damsuite_core.screening.science import dugouts as dg


def test_dugout_index_matches_points_polygons_and_protection():
    square = [[(0.0, 0.0), (40.0, 0.0), (40.0, 20.0), (0.0, 20.0), (0.0, 0.0)]]
    index = dg.DugoutIndex(points=[("7", 1000.0, 1000.0)], polygons=[("5", square)])
    assert index.buffer_m == dg.DEFAULT_BUFFER_M and len(index) == 2
    assert index.n_points == 1 and index.n_polygons == 1
    assert abs(dg.DEFAULT_BUFFER_FT * 0.3048 - dg.DEFAULT_BUFFER_M) < 0.5
    assert index.match(10.0, 10.0)[0] == "5" and "inside" in index.match(10.0, 10.0)[1]
    assert index.match(1020.0, 1000.0)[0] == "7" and "20 m" in index.match(1020.0, 1000.0)[1]
    assert index.match(1031.0, 1000.0) is None and index.match(60.0, 10.0) is None
    assert dg.DugoutIndex(points=[("7", 1000.0, 1000.0)], buffer_m=50.0).match(1031.0, 1000.0)
    nan = float("nan")
    empty = dg.DugoutIndex(points=[("8", nan, nan), ("9", None, 1.0)], polygons=[("6", [[(nan, nan)] * 4])])
    assert len(empty) == 0 and empty.match(nan, nan) is None and index.match(nan, 1.0) is None
    assert dg.reason("12") == "DWR dugout 12"
    assert dg.protected("Low", "") and dg.protected("", "ND00001") and dg.protected("High", "ND1")
    assert not dg.protected("Undetermined", "") and not dg.protected(None, None) and not dg.protected("", " ")
    excluded = dg.decide(index, 10.0, 10.0, "Undetermined", "")
    assert excluded[0] == "exclude" and excluded[1] == "5" and excluded[2].startswith("DWR dugout 5")
    kept = dg.decide(index, 10.0, 10.0, "Significant", "ND00999")
    assert kept[0] == "keep" and "kept" in kept[2] and "ND00999" in kept[2]
    assert dg.decide(index, 500.0, 500.0, "", "") is None
    assert index.summary() == "DWR dugouts: 1 point(s), 1 polygon(s), buffer 30 m"
    assert dg.above_grade_note(None, 1.0) == ("", False) and dg.above_grade_note(0.0, 1.0) == ("", False)
    note, warn = dg.above_grade_note(2.0, 1.8)
    assert "2.00 ac-ft" in note and "LiDAR value is released" in note and not warn
    assert dg.above_grade_note(12.0, 1.0)[1]
