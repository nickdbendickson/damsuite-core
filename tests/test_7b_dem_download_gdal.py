"""H10: build_vrts keeps ND LiDAR tiles that span more than one CRS.

Ported from DamSafety_Screening/tests/test_7b_dem_download_gdal.py. The 10 m
and 1 m cases in that file call runner_dem and stay in the plugin until
runner is ported. Needs GDAL. No network. Expected checks are the plugin's.
"""
import os

import pytest

gdal = pytest.importorskip("osgeo.gdal")
osr = pytest.importorskip("osgeo.osr")
np = pytest.importorskip("numpy")
try:
    from osgeo import gdal_array  # noqa: F401
except Exception as exc:
    pytest.skip("GDAL's numpy bridge is not usable ({})".format(exc), allow_module_level=True)

from damsuite_core.screening import dem_download as dd  # noqa: E402


def _srs(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


def _tif(path, epsg, x0, y1, nx, ny, cell, z):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ds = gdal.GetDriverByName("GTiff").Create(path, nx, ny, 1, gdal.GDT_Float32)
    ds.SetProjection(_srs(epsg).ExportToWkt())
    ds.SetGeoTransform((x0, cell, 0.0, y1, 0.0, -cell))
    ds.GetRasterBand(1).WriteArray(np.full((ny, nx), z, dtype="float32"))
    ds = None
    return path


def test_build_vrts_keeps_tiles_across_crss(tmp_path):
    work = str(tmp_path)
    mixd = os.path.join(work, "h10", "ASCII_Grids_ft")
    os.makedirs(mixd)
    tA = _tif(os.path.join(mixd, "gftA.tif"), 2266, 1900000.0, 600000.0, 20, 20, 10.0, 2000.0)
    tB = _tif(os.path.join(mixd, "gftB.tif"), 2265, 1900000.0, 600000.0, 20, 20, 10.0, 3000.0)
    bare = gdal.BuildVRT(os.path.join(work, "h10_bare.vrt"), [tA, tB])
    nbare = len(bare.GetFileList())
    bare = None
    mout = os.path.join(work, "h10_out")
    os.makedirs(mout)
    dd.build_vrts([tA, tB], mout)
    ftv = gdal.Open(os.path.join(mout, "nd_lidar_ascii_ft.vrt"))
    assert ftv is not None and len(ftv.GetFileList()) > nbare, "H10: a CRS-mismatched tile was dropped"
    ftv = None
    assert os.path.isdir(os.path.join(mout, "nd_lidar_ascii_ft_tiles")), "H10: the minority tile was not warped"
    sout = os.path.join(work, "h10_one")
    os.makedirs(sout)
    tc = _tif(os.path.join(sout, "gftC.tif"), 2266, 1900000.0, 600000.0, 20, 20, 10.0, 1000.0)
    dd.build_vrts([tc], sout)
    assert not os.path.isdir(os.path.join(sout, "nd_lidar_ascii_ft_tiles")), "H10: single-CRS must not warp"
