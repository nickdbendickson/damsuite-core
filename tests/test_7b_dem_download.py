"""Cancel stops a 3DEP download at the next request.

Ported from DamSafety_Screening/tests/test_7b_dem_download.py. That file's
other cases drive the QGIS Runner Handoff tool and runner_dem, which stay
in the plugin until runner is ported. This case calls dem_download.download
with the download replaced, so it needs no network, no GDAL and no QGIS.
"""
import pytest

from damsuite_core.screening import dem_download as dd


def test_cancel_stops_the_3dep_download(tmp_path, monkeypatch):
    from damsuite_core.screening.science import terrain

    def fake_fetch3(extent, cell, out_dir, stem, log=None, progress=None, max_px=None, **kw):
        progress(0, 4)
        raise AssertionError("must not get here")

    monkeypatch.setattr(terrain, "fetch_3dep", fake_fetch3)

    class CancelFb(object):
        def pushInfo(self, m):
            pass

        def pushWarning(self, m):
            pass

        def setProgress(self, p):
            pass

        def isCanceled(self):
            return True

    box = (-166100.0, 2783900.0, -123900.0, 2821100.0)
    with pytest.raises(dd.Cancelled):
        dd.download(box, 10, str(tmp_path), "x", CancelFb())
