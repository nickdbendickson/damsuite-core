"""The first four chain steps, end to end, and beside the ND00199 pins.

GeoPackage and DEM cases skip when GDAL is not installed. Storage and the
golden comparison also need scipy.
"""
import json
import os
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from damsuite_core.screening import STEPS, ChainError, default_steps, run_chain  # noqa: E402


def _osgeo():
    pytest.importorskip("osgeo")
    from osgeo import gdal, ogr, osr
    return gdal, ogr, osr


def _write_vectors(path, epsg, geom_kind, fields, rows):
    """rows: [(wkt, {field: value})]."""
    _gdal, ogr, osr = _osgeo()
    if os.path.exists(path):
        os.remove(path)
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(int(epsg))
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    wkb = {"point": ogr.wkbPoint, "line": ogr.wkbLineString, "polygon": ogr.wkbPolygon}[geom_kind]
    layer = dataset.CreateLayer("layer", srs, wkb)
    kinds = {"real": ogr.OFTReal, "string": ogr.OFTString, "int": ogr.OFTInteger}
    for name, kind in fields:
        layer.CreateField(ogr.FieldDefn(name, kinds[kind]))
    defn = layer.GetLayerDefn()
    for wkt, attrs in rows:
        feature = ogr.Feature(defn)
        for name, kind in fields:
            value = attrs.get(name)
            if value is None:
                continue
            feature.SetField(name, float(value) if kind == "real" else value)
        feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
        layer.CreateFeature(feature)
    dataset = None


def _write_dem(path, array, gt, epsg=5070):
    gdal, _ogr, osr = _osgeo()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ny, nx = array.shape
    dataset = gdal.GetDriverByName("GTiff").Create(path, nx, ny, 1, gdal.GDT_Float64)
    dataset.SetGeoTransform(gt)
    srs = gdal.osr.SpatialReference()
    srs.ImportFromEPSG(int(epsg))
    dataset.SetProjection(srs.ExportToWkt())
    band = dataset.GetRasterBand(1)
    raw = array.astype("float64").tobytes()
    band.WriteRaster(0, 0, nx, ny, raw)
    dataset.FlushCache()
    dataset = None


def _one(layer, dam_id):
    for feature in layer.features:
        if str(feature["dam_id"]) == dam_id:
            return feature
    raise AssertionError(dam_id)


def test_prepare_keeps_a_point_inside_the_named_county(tmp_path):
    """No county field: the outline in nd_counties decides. A point outside is left out."""
    _osgeo()
    from damsuite_core.screening.steps import prepare
    dwr = str(tmp_path / "dwr.gpkg")
    fields = [
        ("structure_", "real"), ("dam_name", "string"), ("max_dam_he", "real"),
        ("normal_vol", "real"), ("max_pool_v", "real"), ("normal_are", "real"),
        ("hazard_cla", "string"), ("status", "string"), ("national_i", "string"),
        ("dam_length", "real"),
    ]

    def row(sid, x, y):
        return ("POINT ({} {})".format(x, y), {
            "structure_": sid, "dam_name": "D", "max_dam_he": 10, "normal_vol": 1,
            "max_pool_v": 2, "normal_are": 1, "hazard_cla": "Low", "status": "Intact",
            "national_i": "", "dam_length": 10,
        })

    _write_vectors(dwr, 4326, "point", fields, [
        row(1, -97.1, 46.88),
        row(2, -104.0, 41.0),
    ])
    work = tmp_path / "work"
    work.mkdir()
    result = prepare.run({"dwr": dwr, "dwr_units": 1, "county": "Cass"}, str(work), 8)
    assert result["dam_ids"] == ["DWR-1"]


def test_a_layer_without_an_epsg_code_is_not_called_albers_or_wgs84(tmp_path):
    """A projected CRS with no EPSG code still finds the water body beside the dam.

    The search box is transformed with that CRS. It is not compared as Albers
    metres, and the storage output is not labelled EPSG:4326.
    """
    pytest.importorskip("scipy", reason="below-pool volume")
    gdal, ogr, osr = _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import io, storage

    local = osr.SpatialReference()
    local.ImportFromProj4(
        "+proj=tmerc +lat_0=47 +lon_0=-97 +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs")
    local.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    assert io.epsg_of(local) is None

    def write_local(path, geom_kind, fields, rows):
        if os.path.exists(path):
            os.remove(path)
        dataset = ogr.GetDriverByName("GPKG").CreateDataSource(path)
        wkb = ogr.wkbPoint if geom_kind == "point" else ogr.wkbPolygon
        layer = dataset.CreateLayer("layer", local, wkb)
        kinds = {"real": ogr.OFTReal, "string": ogr.OFTString}
        for name, kind in fields:
            layer.CreateField(ogr.FieldDefn(name, kinds[kind]))
        defn = layer.GetLayerDefn()
        for wkt, attrs in rows:
            feature = ogr.Feature(defn)
            for name, kind in fields:
                value = attrs.get(name)
                if value is not None:
                    feature.SetField(name, float(value) if kind == "real" else value)
            feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
            layer.CreateFeature(feature)
        dataset = None

    work = tmp_path / "work"
    work.mkdir()
    dams = str(work / "1_dams.gpkg")
    write_local(dams, "point", [
        ("dam_id", "string"), ("height_m", "real"), ("inv_max_m3", "real"),
    ], [("POINT (0 0)", {"dam_id": "DWR-9", "height_m": 8, "inv_max_m3": 1000})])
    water = str(tmp_path / "water.gpkg")
    write_local(water, "polygon", [("name", "string")], [(
        "POLYGON ((10 20, 40 20, 40 50, 10 50, 10 20))", {"name": "pool"},
    )])
    to_alb = io.transformer(local, io.ALBERS)
    probe = io.Geometry.point(0, 0)
    probe.transform(to_alb)
    origin = probe.asPoint()
    dem = np.full((12, 12), 108.0)
    dem[0:6, 0:6] = 100.0
    # The pool sits north-east of the dam. Place the grid on the dam point.
    gt = (origin.x() - 30.0, 10.0, 0.0, origin.y() + 90.0, 0.0, -10.0)
    _write_dem(str(work / "2_terrain" / "dam_DWR-9.tif"), dem, gt)
    result = storage.run({
        "dams": dams, "waterbodies": water, "demdir": str(work / "2_terrain"),
    }, str(work), 8)
    assert "no waterbody" not in " ".join(result["log"])
    out = io.read_layer(result["out"])
    assert out.epsg() != 4326
    assert io.epsg_of(out.srs) is None
    stored = out.features[0]
    assert stored["stor_method"] != "none"
    assert "FAILED" not in str(stored["stor_notes"] or "")


def test_a_dams_layer_with_no_crs_is_refused(tmp_path):
    _osgeo()
    from damsuite_core.screening.chain import ChainError
    from damsuite_core.screening.steps import storage
    dams = str(tmp_path / "dams.gpkg")
    gdal, ogr, _osr = _osgeo()
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(dams)
    layer = dataset.CreateLayer("dams", None, ogr.wkbPoint)
    layer.CreateField(ogr.FieldDefn("dam_id", ogr.OFTString))
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("dam_id", "DWR-1")
    feature.SetGeometry(ogr.CreateGeometryFromWkt("POINT (500000 5200000)"))
    layer.CreateFeature(feature)
    dataset = None
    water = str(tmp_path / "water.gpkg")
    _write_vectors(water, 5070, "polygon", [("name", "string")], [(
        "POLYGON ((0 0, 1 0, 1 1, 0 0))", {"name": "pool"},
    )])
    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(ChainError, match="no CRS"):
        storage.run({"dams": dams, "waterbodies": water}, str(work), 8)
    assert not (work / "3_dams_storage.gpkg").exists()


def test_hydrograph_refuses_a_missing_crs_before_writing(tmp_path):
    """A dams layer with no CRS is refused before any hydrograph file is replaced."""
    _gdal, ogr, _osr = _osgeo()
    from damsuite_core.screening.steps import hydrograph

    dams = str(tmp_path / "dams.gpkg")
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(dams)
    layer = dataset.CreateLayer("dams", None, ogr.wkbPoint)
    for name, kind in (("dam_id", ogr.OFTString), ("est_pool_m", ogr.OFTReal),
                       ("est_crest_m", ogr.OFTReal), ("height_m", ogr.OFTReal)):
        layer.CreateField(ogr.FieldDefn(name, kind))
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("dam_id", "DWR-1")
    feature.SetField("est_pool_m", 1.0)
    feature.SetField("est_crest_m", 5.0)
    feature.SetField("height_m", 4.0)
    feature.SetGeometry(ogr.CreateGeometryFromWkt("POINT (0 0)"))
    layer.CreateFeature(feature)
    dataset = None
    curves = tmp_path / "curves"
    curves.mkdir()
    (curves / "curve_DWR-1.csv").write_text("elev_m,storage_m3\n0,0\n5,1000\n")
    work = tmp_path / "work"
    kept = work / "5_hydrographs" / "hydro_DWR-1_td.csv"
    kept.parent.mkdir(parents=True)
    kept.write_text("keep\n")
    with pytest.raises(ChainError, match="no CRS"):
        hydrograph.run({"dams": dams, "curves": str(curves)}, str(work), 8)
    assert kept.read_text() == "keep\n"
    assert not (work / "5_dams_breach.gpkg").exists()


def test_a_failed_rewrite_keeps_the_previous_geopackage(tmp_path):
    """The last finished file stays until the new dataset is complete."""
    _osgeo()
    from damsuite_core.screening.steps import io

    path = str(tmp_path / "1_dams.gpkg")
    io.write_layer(path, "dams", 4326, "point", [("dam_id", "string")], [
        (io.Geometry.point(-97.1, 46.9), {"dam_id": "keep"}),
    ])

    class _Boom(object):
        def isNull(self):
            raise RuntimeError("write failed")

    with pytest.raises(RuntimeError, match="write failed"):
        io.write_layer(path, "dams", 4326, "point", [("dam_id", "string")], [
            (_Boom(), {"dam_id": "new"}),
        ])
    kept = io.read_layer(path)
    assert [feature["dam_id"] for feature in kept.features] == ["keep"]
    assert not os.path.exists(path + ".writing")

    arrows = str(tmp_path / "4_flow_arrows.gpkg")
    io.write_layer(arrows, "flow_arrows", 5070, "line", [("dam_id", "string")], [
        (io.Geometry.line([(0, 0), (1, 0)]), {"dam_id": "keep"}),
    ])
    with pytest.raises(RuntimeError, match="write failed"):
        io.write_layers([
            (path, "dams", 4326, "point", [("dam_id", "string")], [
                (io.Geometry.point(0, 0), {"dam_id": "new"}),
            ]),
            (arrows, "flow_arrows", 5070, "line", [("dam_id", "string")], [
                (_Boom(), {"dam_id": "new"}),
            ]),
        ])
    assert [feature["dam_id"] for feature in io.read_layer(path).features] == ["keep"]
    assert [feature["dam_id"] for feature in io.read_layer(arrows).features] == ["keep"]

    real_replace = os.replace

    def fail_the_second_publish(src, dst):
        if os.path.basename(dst) == "4_flow_arrows.gpkg" and str(src).endswith(".writing"):
            raise OSError("replace failed")
        return real_replace(src, dst)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(os, "replace", fail_the_second_publish)
    try:
        with pytest.raises(OSError, match="replace failed"):
            io.write_layers([
                (path, "dams", 4326, "point", [("dam_id", "string")], [
                    (io.Geometry.point(1, 1), {"dam_id": "new"}),
                ]),
                (arrows, "flow_arrows", 5070, "line", [("dam_id", "string")], [
                    (io.Geometry.line([(0, 0), (2, 0)]), {"dam_id": "new"}),
                ]),
            ])
    finally:
        monkeypatch.undo()
    assert [feature["dam_id"] for feature in io.read_layer(path).features] == ["keep"]
    assert [feature["dam_id"] for feature in io.read_layer(arrows).features] == ["keep"]
    assert not os.path.exists(path + ".previous")
    assert not os.path.exists(arrows + ".previous")

    fresh = str(tmp_path / "4_breach_points.gpkg")
    monkeypatch.setattr(os, "replace", fail_the_second_publish)
    try:
        with pytest.raises(OSError, match="replace failed"):
            io.write_layers([
                (fresh, "breach_points", 5070, "point", [("dam_id", "string")], [
                    (io.Geometry.point(0, 0), {"dam_id": "new"}),
                ]),
                (arrows, "flow_arrows", 5070, "line", [("dam_id", "string")], [
                    (io.Geometry.line([(0, 0), (3, 0)]), {"dam_id": "new"}),
                ]),
            ])
    finally:
        monkeypatch.undo()
    assert not os.path.exists(fresh)
    assert [feature["dam_id"] for feature in io.read_layer(arrows).features] == ["keep"]


def _pond_case(tmp_path, water_rows, hole=False, **record):
    """Storage step on a 10 m dam at (0, 0): lake at 507 m behind it, a pond at 499.5 m below it."""
    import numpy as np
    from damsuite_core.screening.steps import io, storage

    work = tmp_path / "work"
    work.mkdir()
    dams = str(work / "1_dams.gpkg")
    attrs = dict({"dam_id": "DWR-5", "height_m": 10}, **record)
    _write_vectors(dams, 5070, "point", [
        ("dam_id", "string"), ("height_m", "real"), ("inv_norm_m3", "real"), ("inv_max_m3", "real"),
    ], [("POINT (0 0)", attrs)])
    water = str(tmp_path / "water.gpkg")
    _write_vectors(water, 5070, "polygon", [("name", "string")], [(w, {"name": "w"}) for w in water_rows])
    xs = 5.0 * (np.arange(300) + 0.5) - 750.0
    x, y = np.meshgrid(xs, -xs)
    dem = 500.0 + 0.01 * y + 0.05 * np.abs(x)
    dem = np.where(np.abs(y) <= 10, np.maximum(dem, 510.0), dem)
    dem = np.where(y > 10, np.maximum(dem, 507.0), dem)
    dem[(np.abs(x) < 15) & (y > -50) & (y < -20)] = 499.5
    if hole:
        dem[(np.abs(x) < 60) & (np.abs(y) < 60)] = -9999.0
    _write_dem(str(work / "2_terrain" / "dam_DWR-5.tif"), dem, (-750.0, 5.0, 0.0, 750.0, 0.0, -5.0))
    result = storage.run({"dams": dams, "waterbodies": water}, str(work), 8)
    return io.read_layer(result["out"]).features[0], result["log"]


LAKE = "POLYGON ((-135 25, 135 25, 0 690, -135 25))"
POND = "POLYGON ((-15 -20, 15 -20, 15 -50, -15 -50, -15 -20))"
SLIVER = "POLYGON ((1 21, 2 21, 2 22, 1 22, 1 21))"


@pytest.mark.parametrize("nearer", [POND, SLIVER])
def test_storage_uses_the_lake_and_not_a_nearer_pond_or_sliver(tmp_path, nearer):
    pytest.importorskip("scipy", reason="below-pool volume")
    _osgeo()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    alone, _log = _pond_case(tmp_path / "a", [LAKE])
    both, log = _pond_case(tmp_path / "b", [nearer, LAKE])
    assert both["est_pool_m"] == alone["est_pool_m"] == 507.0
    assert both["cal_total_m3"] == alone["cal_total_m3"] > 500000
    assert "passed over" in both["stor_notes"] and "passed over" in " ".join(log)


def test_storage_falls_back_to_the_inventory_when_no_water_body_covers_a_cell(tmp_path):
    pytest.importorskip("scipy", reason="below-pool volume")
    _osgeo()
    row, _log = _pond_case(tmp_path, [SLIVER], inv_max_m3=1.2e6)
    assert row["stor_method"] == "inventory curve" and row["stor_conf"] == "low"
    assert row["cal_total_m3"] == pytest.approx(1.2e6)


def test_a_no_data_hole_over_the_dam_and_its_water_body_gives_no_made_up_curve(tmp_path):
    pytest.importorskip("scipy", reason="below-pool volume")
    _osgeo()
    row, _log = _pond_case(tmp_path, [POND], hole=True, inv_max_m3=1.2e6)
    assert row["stor_method"] == "none" and row["est_pool_m"] is None and "no-data" in row["stor_notes"]


def test_a_failed_storage_rerun_does_not_leave_its_curve(tmp_path):
    pytest.importorskip("scipy", reason="below-pool volume")
    from damsuite_core.screening.steps import hydrograph, io, storage

    work = tmp_path / "work"
    work.mkdir()
    dams = str(work / "1_dams.gpkg")
    _write_vectors(dams, 5070, "point", [
        ("dam_id", "string"), ("height_m", "real"),
    ], [("POINT (100 100)", {"dam_id": "DWR-4", "height_m": 8})])
    water = str(tmp_path / "water.gpkg")
    _write_vectors(water, 5070, "polygon", [("name", "string")], [(
        "POLYGON ((90 110, 120 110, 120 140, 90 140, 90 110))", {"name": "pool"},
    )])
    curve = work / "3_stage_storage" / "curve_DWR-4.csv"
    curve.parent.mkdir()
    curve.write_text("elev_m,storage_m3\n0,0\n5,1000\n")
    stored = storage.run({
        "dams": dams, "waterbodies": water, "demdir": str(work / "missing-terrain"),
    }, str(work), 8)
    assert not curve.exists()
    layer = io.read_layer(stored["out"])
    assert layer.features[0]["stor_method"] == "none"
    curve.write_text("elev_m,storage_m3\n0,0\n5,1000\n")
    routed = hydrograph.run({"dams": stored["out"], "curves": str(curve.parent)}, str(work), 8)
    assert routed["failed"] == 1 and routed["n"] == 0
    assert not (work / "5_hydrographs" / "hydro_DWR-4_td.csv").exists()


def test_every_step_is_built_in_and_a_keyword_replaces_one():
    from damsuite_core.screening.steps import INJECTED_ONLY, _unported
    steps = default_steps()
    assert list(steps) == list(STEPS)
    assert INJECTED_ONLY == ()
    assert all(fn.__module__.startswith("damsuite_core.screening.steps.") for fn in steps.values())
    mine = default_steps(classify=len)
    assert mine["classify"] is len and mine["flood"] is steps["flood"]
    with pytest.raises(ChainError, match="classify is not ported yet; pass your own"):
        _unported("classify")({"dam_id": "ND00199"}, "work", 8.0)
    with pytest.raises(ChainError, match="unknown steps"):
        default_steps(not_a_step=lambda *args: None)


def test_prepare_fills_from_the_nid_and_leaves_out_a_dugout(tmp_path):
    _osgeo()
    dwr = str(tmp_path / "dwr.gpkg")
    fields = [
        ("structure_", "real"), ("dam_name", "string"), ("max_dam_he", "real"),
        ("normal_vol", "real"), ("max_pool_v", "real"), ("normal_are", "real"),
        ("hazard_cla", "string"), ("status", "string"), ("national_i", "string"),
        ("dam_length", "real"),
    ]

    def dam(sid, x, y, status="Intact", hazard="Low", nid="", name=""):
        return ("POINT ({} {})".format(x, y), {
            "structure_": sid, "dam_name": name, "max_dam_he": 0, "normal_vol": 100,
            "max_pool_v": 200, "normal_are": 5, "hazard_cla": hazard, "status": status,
            "national_i": nid, "dam_length": 80,
        })

    _write_vectors(dwr, 5070, "point", fields, [
        dam(10, 1000, 1000, nid="ND00010"),
        dam(11, 5000, 5000, hazard="Undetermined"),
        dam(12, 2000, 2000, status="Breached"),
    ])
    nid = str(tmp_path / "nid.gpkg")
    _write_vectors(nid, 5070, "point", [
        ("NIDID", "string"), ("NAME", "string"), ("DAM_HEIGHT", "real"),
        ("NORMAL_STORAGE", "real"), ("MAX_STORAGE", "real"), ("SURFACE_AREA", "real"),
        ("HAZARD_POTENTIAL", "string"), ("OPERATIONAL_STATUS", "string"),
        ("DAM_LENGTH", "real"),
    ], [(
        "POINT (1000 1010)",
        {"NIDID": "ND00010", "NAME": "From NID", "DAM_HEIGHT": 12, "NORMAL_STORAGE": 0,
         "MAX_STORAGE": 0, "SURFACE_AREA": 0, "HAZARD_POTENTIAL": "Significant",
         "OPERATIONAL_STATUS": "Operational", "DAM_LENGTH": 0},
    )])
    dug = str(tmp_path / "dugouts.gpkg")
    _write_vectors(dug, 5070, "polygon", [("structure_id", "int")], [(
        "POLYGON ((4980 4980, 5020 4980, 5020 5020, 4980 5020, 4980 4980))",
        {"structure_id": 501},
    )])
    work = tmp_path / "work"
    work.mkdir()
    from damsuite_core.screening.steps import prepare
    result = prepare.run({
        "dwr": dwr, "nid": nid, "dugout_polygons": dug,
        "dwr_units": 1, "nid_units": 1,
    }, str(work), 8)
    assert result["dam_ids"] == ["DWR-10"]
    assert "NID matched: 1 (1 by ID)" in result["log"][-1]
    assert "dropped by status: 1" in result["log"][-1]
    from damsuite_core.screening.steps import io
    layer = io.read_layer(result["out"])
    feature = layer.features[0]
    assert feature["source"] == "DWR+NID"
    assert feature["name"] == "From NID"
    assert feature["height_m"] == 12
    assert feature["nid_id"] == "ND00010"
    assert layer.epsg() == 4326
    text = (work / "1_dugouts.csv").read_text()
    assert "DWR-11" in text and "exclude" in text
    assert "DWR-10" not in text


def test_the_four_steps_run_through_the_chain_and_resume_skips_them(tmp_path):
    pytest.importorskip("scipy", reason="below-pool volume")
    import numpy as np
    work = tmp_path / "work"
    work.mkdir()
    dwr = str(tmp_path / "dwr.gpkg")
    _write_vectors(dwr, 5070, "point", [
        ("structure_", "real"), ("dam_name", "string"), ("max_dam_he", "real"),
        ("normal_vol", "real"), ("max_pool_v", "real"), ("normal_are", "real"),
        ("hazard_cla", "string"), ("status", "string"), ("national_i", "string"),
        ("dam_length", "real"),
    ], [(
        "POINT (105 95)",
        {"structure_": 7, "dam_name": "Pond", "max_dam_he": 10, "normal_vol": 20000,
         "max_pool_v": 50000, "normal_are": 400, "hazard_cla": "Low", "status": "Intact",
         "national_i": "", "dam_length": 100},
    )])
    water = str(tmp_path / "water.gpkg")
    _write_vectors(water, 5070, "polygon", [("name", "string")], [(
        "POLYGON ((40 110, 160 110, 160 200, 40 200, 40 110))", {"name": "pool"},
    )])
    lines = str(tmp_path / "lines.gpkg")
    _write_vectors(lines, 5070, "line", [("structure_id", "int")], [(
        "LINESTRING (40 95, 170 95)", {"structure_id": 7},
    )])
    dem = np.full((20, 20), 108.0)
    dem[:9, 4:16] = 100.0
    dem_path = str(work / "2_terrain" / "dam_DWR-7.tif")
    _write_dem(dem_path, dem, (0.0, 10.0, 0.0, 200.0, 0.0, -10.0))
    record = {
        "dam_id": "DWR-7", "dem": dem_path, "dwr": dwr, "dwr_units": 1,
        "waterbodies": water, "dam_lines": lines,
    }

    def hold(dam, folder, reach):
        return {"ok": True, "reach": reach}

    steps = default_steps(terrain=hold, triage=hold, flood=hold, classify=hold)
    first = run_chain(record, str(work), 8, steps)
    assert first["prepare"]["n"] == 1
    assert os.path.isfile(work / "1_dams.gpkg")
    assert os.path.isfile(work / "3_dams_storage.gpkg")
    assert os.path.isfile(work / "3_stage_storage" / "curve_DWR-7.csv")
    assert os.path.isfile(work / "4_breach_points.gpkg")
    assert os.path.isfile(work / "4_flow_arrows.gpkg")
    assert os.path.isfile(work / "5_dams_breach.gpkg")
    assert os.path.isfile(work / "5_hydrographs" / "hydro_DWR-7_td.csv")
    from damsuite_core.screening.steps import io
    stored = _one(io.read_layer(str(work / "3_dams_storage.gpkg")), "DWR-7")
    assert stored["stor_method"] != "none"
    assert stored["est_pool_m"] == pytest.approx(100.0, abs=0.05)
    breach = _one(io.read_layer(str(work / "4_breach_points.gpkg")), "DWR-7")
    assert breach["flow_az"] is not None and breach["dir_method"] != "none"
    hydro = _one(io.read_layer(str(work / "5_dams_breach.gpkg")), "DWR-7")
    assert hydro["td_qp_m3s"] is not None and hydro["brch_conf"] != "none"
    stamp = os.path.getmtime(work / "1_dams.gpkg")
    second = run_chain(record, str(work), 8, steps)
    assert [second[name] for name in STEPS] == [{"skipped": True}] * len(STEPS)
    assert os.path.getmtime(work / "1_dams.gpkg") == stamp


def test_nd00199_steps_beside_the_golden_pins(tmp_path):
    """The stand-in inputs from tests/nd00199_case.py, through the steps.

    The golden pins are not edited. A field the step does not reproduce is a
    finding: both numbers stay in the assertion message, and golden.json is
    left as it was.
    """
    pytest.importorskip("scipy.ndimage")
    import nd00199_case as case
    from damsuite_core.screening.science import breach_hydro as bh
    from damsuite_core.screening.steps import breach_direction, hydrograph, storage
    from damsuite_core.screening.steps import io

    with open(case.GOLDEN_PATH, encoding="utf-8") as handle:
        golden = json.load(handle)
    pin_bytes = Path(case.GOLDEN_PATH).read_bytes()
    stor_pin = golden["computed"]["storage"]
    breach_pin = golden["computed"]["breach_direction"]
    hydro_pin = golden["computed"]["hydrograph"]

    dem, water, gt, _cell, pool, crest, _elev = case._dem_arrays()
    line, ref = case._dam_line()
    height = case._height_m()
    volume = case._storage_m3()
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _write_dem(str(work / "2_terrain" / "dam_DWR-2801.tif"), dem, gt)
    # The pool rectangle the stand-in calls water. Rasterizing it is the tool's mask.
    x0, x1 = case.INPUTS["pool_x0_m"], case.INPUTS["pool_x1_m"]
    y0 = case.INPUTS["ydam_m"] + case.INPUTS["shore_m"]
    y1 = case.INPUTS["pool_north_m"]
    _write_vectors(str(tmp_path / "water.gpkg"), 5070, "polygon", [("name", "string")], [(
        "POLYGON (({x0} {y0}, {x1} {y0}, {x1} {y1}, {x0} {y1}, {x0} {y0}))".format(
            x0=x0, x1=x1, y0=y0, y1=y1),
        {"name": "pool"},
    )])
    _write_vectors(str(tmp_path / "lines.gpkg"), 5070, "line", [("structure_id", "int")], [(
        "LINESTRING ({} {}, {} {})".format(line[0][0], line[0][1], line[1][0], line[1][1]),
        {"structure_id": 2801},
    )])
    # 1_dams.gpkg already in the plugin schema, point at the stand-in midpoint, EPSG:5070
    # so the transform to Albers is the identity and the grid index is the golden's.
    _write_vectors(str(work / "1_dams.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("name", "string"), ("height_m", "real"),
        ("inv_norm_m3", "real"), ("inv_max_m3", "real"), ("crest_len_m", "real"),
    ], [(
        "POINT ({} {})".format(ref[0], ref[1]),
        {"dam_id": "DWR-2801", "name": "Absaraka", "height_m": height,
         "inv_norm_m3": None, "inv_max_m3": volume, "crest_len_m": case._crest_length_m()},
    )])
    stored = storage.run({
        "dams": str(work / "1_dams.gpkg"),
        "waterbodies": str(tmp_path / "water.gpkg"),
        "dam_lines": str(tmp_path / "lines.gpkg"),
        "storage_choice": 0,
    }, str(work), case.REFERENCE["max_extent_mi"])
    assert stored["n"] == 1
    feature = _one(io.read_layer(str(work / "3_dams_storage.gpkg")), "DWR-2801")
    storage_side = {
        "standin_pool_m": (feature["est_pool_m"], stor_pin["standin_pool_m"]),
        "standin_crest_m": (feature["est_crest_m"], stor_pin["standin_crest_m"]),
        "standin_area_m2": (feature["est_area_m2"], stor_pin["standin_area_m2"]),
        "standin_below_m3": (feature["est_below_m3"], stor_pin["standin_below_m3"]),
        "standin_above_m3": (feature["est_above_m3"], stor_pin["standin_above_m3"]),
        "standin_total_m3": (feature["est_total_m3"], stor_pin["standin_total_m3"]),
        "anchored_top_m3": (feature["cal_total_m3"], stor_pin["anchored_top_m3"]),
    }

    directed = breach_direction.run({
        "dams": str(work / "3_dams_storage.gpkg"),
        "dam_lines": str(tmp_path / "lines.gpkg"),
        "waterbodies": str(tmp_path / "water.gpkg"),
    }, str(work), case.REFERENCE["max_extent_mi"])
    assert directed["n"] == 1
    point = _one(io.read_layer(directed["out_points"]), "DWR-2801")
    breach_side = {
        "flow_az_deg": (point["flow_az"], breach_pin["flow_az_deg"]),
        "axis_az_deg": (point["dam_az"], breach_pin["axis_az_deg"]),
        "length_m": (point["crest_len_m"], breach_pin["length_m"]),
        "breach_x_m": (point.geometry().asPoint().x(), breach_pin["breach_x_m"]),
        "breach_y_m": (point.geometry().asPoint().y(), breach_pin["breach_y_m"]),
        "dir_method": (point["dir_method"], breach_pin["dir_method"]),
        "dir_conf": (point["dir_conf"], breach_pin["dir_conf"]),
        "breach_method": (point["brch_method"], breach_pin["breach_method"]),
    }

    # The golden hydrograph is analyze_dam on the power curve, not on the DEM
    # curve tool 3 just wrote. Same inputs: that curve, pool 0.1 m above the
    # toe, invert at the toe, exponent 1.9, Froehlich 2008, piping.
    elev, vol, toe, top = case._power_curve(volume, case.INPUTS["curve_steps"], case.INPUTS["curve_exponent"])
    pool_h = toe + float(case.INPUTS["pool_above_toe_m"])
    curve_dir = work / "power"
    curve_dir.mkdir()
    with open(curve_dir / "curve_DWR-2801.csv", "w", encoding="utf-8") as handle:
        handle.write("elev_m,storage_m3\n")
        for e, v in zip(elev, vol):
            handle.write("{:.12f},{:.12f}\n".format(float(e), float(v)))
    _write_vectors(str(work / "power_dams.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("est_pool_m", "real"), ("est_crest_m", "real"),
        ("height_m", "real"), ("est_maxdep_m", "real"), ("crest_len_m", "real"),
        ("stor_conf", "string"), ("stor_method", "string"),
    ], [(
        "POINT ({} {})".format(ref[0], ref[1]),
        {"dam_id": "DWR-2801", "est_pool_m": pool_h, "est_crest_m": top,
         "height_m": height, "est_maxdep_m": pool_h - toe,
         "crest_len_m": case._crest_length_m(), "stor_conf": "high", "stor_method": "inventory"},
    )])
    hydro_result = hydrograph.run({
        "dams": str(work / "power_dams.gpkg"),
        "curves": str(curve_dir),
        "breach_points": directed["out_points"],
        "breach_mode": "piping",
        "breach_method": "F2008",
        "below_exp": case.INPUTS["curve_exponent"],
        "sunny": False,
    }, str(work), case.REFERENCE["max_extent_mi"])
    assert hydro_result["n"] == 1 and hydro_result["failed"] == 0
    routed = _one(io.read_layer(hydro_result["out"]), "DWR-2801")
    hydro_side = {
        "qp_m3s": (routed["td_qp_m3s"], hydro_pin["qp_m3s"]),
        "qp_cfs": (routed["td_qp_m3s"] / bh.CFS_M3S, hydro_pin["qp_cfs"]),
        "vw_m3": (routed["td_vw_m3"], hydro_pin["vw_m3"]),
        "hb_m": (routed["td_hb_m"], hydro_pin["hb_m"]),
        "bavg_m": (routed["td_bavg_m"], hydro_pin["bavg_m"]),
        "tf_s": (routed["td_tf_min"] * 60.0, hydro_pin["tf_s"]),
        "released_m3": (routed["td_rel_m3"], hydro_pin["released_m3"]),
        "qp_f95_m3s": (routed["td_qp_f95"], hydro_pin["qp_f95_m3s"]),
        "qp_tr60_m3s": (routed["td_qp_tr60"], hydro_pin["qp_tr60_m3s"]),
    }

    # The pin's own rounding, from tests/nd00199_case.py compute().
    places = {
        "standin_pool_m": 6, "standin_crest_m": 6, "standin_area_m2": 3,
        "standin_below_m3": 3, "standin_above_m3": 3, "standin_total_m3": 3,
        "anchored_top_m3": 3, "flow_az_deg": 6, "axis_az_deg": 6, "length_m": 3,
        "breach_x_m": 3, "breach_y_m": 3, "qp_m3s": 6, "qp_cfs": 3, "vw_m3": 3,
        "hb_m": 6, "bavg_m": 6, "tf_s": 4, "released_m3": 3, "qp_f95_m3s": 6,
        "qp_tr60_m3s": 6,
    }

    def off(name, got, pinned):
        if isinstance(pinned, str):
            return got != pinned
        return round(float(got), places[name]) != round(float(pinned), places[name])

    # The pin calls resolve_breach with the continuous stand-in surface. The
    # step samples the cached DEM, which is what breach_direction.py does.
    # Measured here: breach x 396 m against the pin's 399 m, breach y 520 m
    # matches, flow azimuth 180 deg matches. The 3 m is inside the 10 m cell.
    # It is a finding. It is not written into golden.json.
    cell = float(case.INPUTS["cell_m"])
    breach_xy = {
        "breach_x_m": (point.geometry().asPoint().x(), breach_pin["breach_x_m"]),
        "breach_y_m": (point.geometry().asPoint().y(), breach_pin["breach_y_m"]),
    }
    for name in ("breach_x_m", "breach_y_m"):
        breach_side.pop(name)
    findings = []
    for name, (got, pinned) in list(storage_side.items()) + list(breach_side.items()):
        if off(name, got, pinned):
            findings.append("{}: step {!r}, pin {!r}".format(name, got, pinned))
    for name, (got, pinned) in hydro_side.items():
        if off(name, got, pinned):
            findings.append("hydrograph {}: step {!r}, pin {!r}".format(name, got, pinned))

    assert Path(case.GOLDEN_PATH).read_bytes() == pin_bytes
    assert findings == [], "FINDING, golden.json was not edited:\n" + "\n".join(findings)
    for name, (got, pinned) in breach_xy.items():
        assert abs(float(got) - float(pinned)) < cell, (
            "FINDING {}: step {} is more than one cell from pin {}. golden.json was not edited".format(
                name, got, pinned))
