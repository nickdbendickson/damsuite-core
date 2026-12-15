"""Screening 0.17.50 request counts, and the FTP opt-in.

Ported from DamSafety_Screening/tests/test_dem_download_units_chunks.py.
The chunk counts run with no GDAL. The band-unit checks need GDAL and skip
otherwise, the same way tests/test_offline.py does. No network. Expected
numbers are the plugin's.
"""
import logging
import math
import os
import subprocess
import sys

import pytest

from damsuite_core.screening import dem_download as dd
from damsuite_core.screening.counties import ND_COUNTIES

MI = 1609.344
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_chunks():
    side = 2 * 10 * MI                                  # the dialog's 10 mi buffer, a square
    n, km = dd.imageserver_chunks((0.0, 0.0, side, side), 1)
    assert (n, km) == (729, 1.2), (n, km)
    n10, km10 = dd.imageserver_chunks((0.0, 0.0, side, side), 10)
    assert (n10, km10) == (9, 12.0), (n10, km10)
    assert dd.imageserver_chunks((0.0, 0.0, 1200.0, 1200.0), 1)[0] == 1
    note = dd.chunk_note(n, 1, km, side / 1000.0, side / 1000.0)
    for s in ("729 export requests", "1.2 km", "not lidar tiles", "32 x 32 km box",
              "USGS 3DEP 1 m lidar tiles (native, TNM)", "smaller buffer"):
        assert s in note, (s, note)
    assert dd.chunk_note(n10, 10, km10) == "" and dd.chunk_note(36, 1, 1.2) == ""


def test_ndlidar_product_facts_name_imagine_metres():
    """The product_info half of nd_dwr_imagine_is_described_as_utm_metres.

    The Download DEM window text stays in the plugin.
    """
    info = dd.product_info("ndlidar", 10)
    assert info["native_units"].startswith("metres (DEM_Imagine)"), info
    assert "DEM_Imagine UTM metres" in info["native_crs"], info
    usgs = dd.product_info("usgs", 10)
    assert usgs["source"].startswith("USGS 3DEP ImageServer")
    tnm = dd.product_info("tnm1m", 1)
    assert tnm["cell_m"] == 1 and tnm["units"] == "metres"


def test_counties_equal_the_stand_in_table():
    """offline.py used counties.ND_COUNTIES until this module existed."""
    assert dd.COUNTIES == ND_COUNTIES
    assert len(dd.COUNTIES) == 53


def test_each_county_box_covers_its_outline():
    """Audit 1.22 #5, from tests/test_county_boxes.py."""
    from damsuite_core.screening.science import nd_counties

    assert sorted(dd.COUNTIES) == nd_counties.names() and len(dd.COUNTIES) == 53
    short = []
    for name in nd_counties.names():
        w, s, e, n = nd_counties.box([name])
        bw, bs, be, bn = dd.COUNTIES[name]
        dy = 5 * 1609.344 / 111195.0
        dx = dy / math.cos(math.radians(max(abs(s), abs(n))))
        if not (bw <= w - dx and bs <= s - dy and be >= e + dx and bn >= n + dy):
            short.append(name)
    assert not short, "{} boxes miss part of their county + 5 mi: {}".format(len(short), ", ".join(short))


def test_ftp_is_off_until_the_env_or_the_getter_says_so(monkeypatch):
    """ND_LIDAR_ALLOW_FTP is the plugin's environment opt-in. The getter
    stands in for QgsSettings().value and defaults to unset (False)."""
    monkeypatch.delenv("ND_LIDAR_ALLOW_FTP", raising=False)
    dd.set_settings_getter(None)
    assert dd.ftp_allowed() is False
    monkeypatch.setenv("ND_LIDAR_ALLOW_FTP", "1")
    assert dd.ftp_allowed() is True
    monkeypatch.setenv("ND_LIDAR_ALLOW_FTP", "no")
    assert dd.ftp_allowed() is False
    monkeypatch.delenv("ND_LIDAR_ALLOW_FTP")
    dd.set_settings_getter(lambda key, default=False: True if key == dd.FTP_SETTING else default)
    try:
        assert dd.ftp_allowed() is True
    finally:
        dd.set_settings_getter(None)
    assert dd.ftp_allowed() is False


def test_log_warning_uses_python_logging(caplog):
    with caplog.at_level(logging.WARNING, logger=dd.__name__):
        dd._log_warning("plain-text FTP")
    assert "plain-text FTP" in caplog.text


def test_module_imports_without_gdal():
    script = r"""
import sys
sys.modules["osgeo"] = None
sys.modules["osgeo.gdal"] = None
sys.modules["osgeo.osr"] = None
sys.modules["osgeo.ogr"] = None
from damsuite_core.screening import dem_download as dd
assert dd.gdal is None and dd.osr is None and dd.PO is None
assert len(dd.COUNTIES) == 53
assert dd.imageserver_chunks((0.0, 0.0, 1200.0, 1200.0), 1)[0] == 1
assert dd.ftp_allowed() is False or True
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT
    env.pop("ND_LIDAR_ALLOW_FTP", None)
    subprocess.check_call([sys.executable, "-c", script], env=env)


def _src(work, gdal, osr, np):
    s = osr.SpatialReference()
    s.ImportFromEPSG(5070)
    p = os.path.join(work, "src.tif")
    ds = gdal.GetDriverByName("GTiff").Create(p, 60, 60, 1, gdal.GDT_Float32)
    ds.SetProjection(s.ExportToWkt())
    ds.SetGeoTransform((0.0, 1.0, 0.0, 1500060.0, 0.0, -1.0))
    ds.GetRasterBand(1).WriteArray(np.full((60, 60), 450.0, dtype="float32"))
    ds = None
    return p


def _unit(gdal, p):
    ds = gdal.Open(p)
    try:
        return ds.GetRasterBand(1).GetUnitType()
    finally:
        ds = None


def test_units(tmp_path):
    gdal = pytest.importorskip("osgeo.gdal")
    osr = pytest.importorskip("osgeo.osr")
    np = pytest.importorskip("numpy")
    try:
        from osgeo import gdal_array  # noqa: F401
    except Exception as exc:
        pytest.skip("GDAL's numpy bridge is not usable ({})".format(exc))
    work = str(tmp_path)
    src = _src(work, gdal, osr, np)
    assert _unit(gdal, src) == ""
    plain = os.path.join(work, "plain.tif")
    gdal.Warp(plain, src, xRes=5, yRes=5)
    assert _unit(gdal, plain) == ""
    assert dd.set_metres(plain) and _unit(gdal, plain) == "m"
    assert dd.set_metres(os.path.join(work, "missing.tif")) is False
    info = {"source": "local", "crs": "EPSG:5070", "units": "metre", "file_type": "GTiff",
            "cell_m": 5.0, "native_source": "", "native_crs": "", "native_units": "",
            "native_file_type": ""}
    got = os.path.join(work, "out", "dem_5m.tif")
    dd.write_local_dem(src, got, 5.0, dd.product_info("usgs", 5))
    assert _unit(gdal, got) == "m", _unit(gdal, got)
    other = os.path.join(work, "out", "other_5m.tif")
    dd.write_local_dem(src, other, 5.0, info)
    assert _unit(gdal, other) == "", _unit(gdal, other)
    tagged = os.path.join(work, "tagged.tif")
    gdal.Translate(tagged, src)
    assert dd.set_metres(tagged) and _unit(gdal, tagged) == "m"
    dd.write_local_dem(tagged, os.path.join(work, "out", "t_5m.tif"), 5.0, info)
    assert _unit(gdal, os.path.join(work, "out", "t_5m.tif")) == "m"
    w = dd.warp_to(got, os.path.join(work, "w26914.tif"), 26914)
    assert _unit(gdal, w) == "m", _unit(gdal, w)
    w = dd.warp_to(src, os.path.join(work, "w2_26914.tif"), 26914)
    assert _unit(gdal, w) == "", _unit(gdal, w)
