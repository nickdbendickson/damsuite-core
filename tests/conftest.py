import os

# The GDAL CI job sets this. Without it, a broken GDAL install would turn the
# GeoPackage tests into silent skips (pytest.importorskip) and the job would
# still pass.
if os.environ.get("DAMSUITE_REQUIRE_GDAL") == "1":
    from osgeo import gdal, ogr, osr  # noqa: F401
