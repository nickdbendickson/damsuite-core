"""Screening 0.20.1: a LiDAR tile download and its zip are bounded.

Ported from DamSafety_Screening/tests/test_dem_download_caps.py. No network
(the transfers are fakes), no large file (the limit is lowered for the test),
no QGIS. Expected checks are the plugin's.
"""
import io
import os
import stat
import zipfile

import pytest

from damsuite_core.damsuite import zipsafe as ZS
from damsuite_core.screening import dem_download as dd


def _ok_dir(tmp_path):
    return tmp_path


def _make(folder, name, entries):
    p = os.path.join(folder, name)
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for item, data in entries:
            z.writestr(item, data)
    return p


def _refused(path, dest):
    with zipfile.ZipFile(path) as z:
        try:
            dd._safe_extract(z, dest)
        except ValueError as e:
            return str(e)
    return ""


def _files(folder):
    return sorted(f for _d, _s, fs in os.walk(folder) for f in fs) if os.path.isdir(folder) else []


def test_tile_reader_uses_zipsafe():
    assert dd._zipsafe() is ZS
    assert dd.MAX_TILE_UNPACKED_BYTES == 8 * 1024 ** 3
    assert dd.MAX_TILE_DOWNLOAD_BYTES == 4 * 1024 ** 3


def test_ordinary_tile_zip_unpacks(tmp_path):
    tile = _make(str(tmp_path), "tile.zip", [("t/dem.img", b"\1" * 5000), ("t/dem.prj", b"p")])
    dest = str(tmp_path / "d1")
    with zipfile.ZipFile(tile) as z:
        dd._safe_extract(z, dest)
    assert _files(dest) == ["dem.img", "dem.prj"]


def test_zip_past_the_tile_limit_is_refused(tmp_path):
    tile = _make(str(tmp_path), "tile.zip", [("t/dem.img", b"\1" * 5000), ("t/dem.prj", b"p")])
    old = dd.MAX_TILE_UNPACKED_BYTES
    dd.MAX_TILE_UNPACKED_BYTES = 1000
    try:
        why = _refused(tile, str(tmp_path / "d2"))
    finally:
        dd.MAX_TILE_UNPACKED_BYTES = old
    assert "limit" in why and _files(str(tmp_path / "d2")) == []


def test_zip_that_climbs_out_is_refused(tmp_path):
    climb = _make(str(tmp_path), "climb.zip", [("t/dem.img", b"x"), ("../../evil.txt", b"x")])
    why = _refused(climb, str(tmp_path / "d3"))
    assert "'..'" in why and _files(str(tmp_path / "d3")) == []
    assert not os.path.exists(os.path.join(os.path.dirname(str(tmp_path)), "evil.txt"))


def test_symbolic_link_in_the_zip_is_refused(tmp_path):
    link = str(tmp_path / "link.zip")
    with zipfile.ZipFile(link, "w") as z:
        info = zipfile.ZipInfo("t/out")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(info, "/etc")
    why = _refused(link, str(tmp_path / "d4"))
    assert "symbolic link" in why


def test_capped_write_stops_past_the_limit():
    buf = io.BytesIO()
    write = dd._capped_write(buf, "tile.zip", limit=2500)
    write(b"a" * 1000)
    write(b"b" * 1500)
    with pytest.raises(dd.TileTooLarge) as caught:
        write(b"c")
    e = caught.value
    assert isinstance(e, IOError) and "NDSUITE_ZIP_MAX_GB" in str(e)
    assert buf.getvalue() == b"a" * 1000 + b"b" * 1500


class _FakeFtp(object):
    def __init__(self, blocks):
        self.blocks = blocks

    def retrbinary(self, cmd, callback):
        for b in self.blocks:
            callback(b)


def test_ftp_transfer_up_to_the_limit_is_kept(tmp_path):
    old = dd.MAX_TILE_DOWNLOAD_BYTES
    dd.MAX_TILE_DOWNLOAD_BYTES = 3000
    try:
        local = str(tmp_path / "ftp_ok.zip")
        dd._ftp_retr(_FakeFtp([b"z" * 1000] * 3), "a/ok.zip", local)
        assert os.path.getsize(local) == 3000
    finally:
        dd.MAX_TILE_DOWNLOAD_BYTES = old


def test_ftp_transfer_past_the_limit_keeps_no_file(tmp_path):
    old = dd.MAX_TILE_DOWNLOAD_BYTES
    dd.MAX_TILE_DOWNLOAD_BYTES = 3000
    try:
        local = str(tmp_path / "ftp_big.zip")
        with pytest.raises(dd.TileTooLarge):
            dd._ftp_retr(_FakeFtp([b"z" * 1000] * 50), "a/big.zip", local)
        assert not os.path.exists(local)
    finally:
        dd.MAX_TILE_DOWNLOAD_BYTES = old


def test_https_body_and_oversize_body(tmp_path, monkeypatch):
    import time
    import urllib.request

    calls, sleeps = [], []

    class Body(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(time, "sleep", lambda s: sleeps.append(s))
    old = dd.MAX_TILE_DOWNLOAD_BYTES
    dd.MAX_TILE_DOWNLOAD_BYTES = 3000
    try:
        monkeypatch.setattr(
            urllib.request, "urlopen",
            lambda req, timeout=None: (calls.append(1), Body(b"q" * 2500))[1])
        local = str(tmp_path / "https_ok.zip")
        dd._https_get("https://example.invalid/ok.zip", local)
        assert os.path.getsize(local) == 2500 and not os.path.exists(local + ".part")
        assert len(calls) == 1

        calls.clear()
        sleeps.clear()
        monkeypatch.setattr(
            urllib.request, "urlopen",
            lambda req, timeout=None: (calls.append(1), Body(b"q" * 90000))[1])
        local = str(tmp_path / "https_big.zip")
        with pytest.raises(dd.TileTooLarge):
            dd._https_get("https://example.invalid/big.zip", local)
        assert len(calls) == 1 and not sleeps
        assert not os.path.exists(local) and not os.path.exists(local + ".part")
    finally:
        dd.MAX_TILE_DOWNLOAD_BYTES = old
