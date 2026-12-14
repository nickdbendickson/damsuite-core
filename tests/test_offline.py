"""County package download and project connect. No network and no QGIS.

GeoPackage reads and writes skip when GDAL is missing. The project fixture is
tests/fixtures/screening/project.json. The GeoPackage fixture is layers.gpkg.
"""

import io
import json
import os
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pytest

from damsuite_core.screening import offline as off

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "screening"
GPKG = FIXTURES / "layers.gpkg"
# EPSG:2266 feet for (-100.85, 46.75, -100.70, 46.85), same Lambert as dwrfiles.
MAPEXT = "1880768.586+395140.996+1918462.192+431742.032"


def _project_from_fixture():
    spec = json.loads((FIXTURES / "project.json").read_text(encoding="utf-8"))
    project = off.Project()
    root = project.layerTreeRoot()
    for name in spec["groups"]:
        root.addGroup(name)
    return project


def test_box_around_is_wider_in_longitude():
    w, s, e, n = off.box_around(-100.7, 46.8, 10)
    assert abs((n - s) / 2.0 - 10.0 / 69.0) < 1e-9
    assert (e - w) > (n - s)
    assert w < -100.7 < e and s < 46.8 < n
    w2, s2, e2, n2 = off.box_around(-100.7, 46.8, 0)
    assert n2 - s2 > 0 and e2 > w2


def test_county_boxes_cover_north_dakota():
    assert len(off.COUNTIES) == 53
    assert off.COUNTIES["Eddy"] == pytest.approx(
        (-99.41718, 47.46725, -98.37981, 47.96765))
    assert off.COUNTIES["Cass"][0] < -97.8 < off.COUNTIES["Cass"][2]


def test_dwr_form_matches_the_mapservice_request():
    form = off._dwr_request("Dams", (-100.85, 46.75, -100.70, 46.85), "spat")
    assert form["qlay"] == "Dams"
    assert form["whichextent"] == "partial"
    assert form["srid"] == "4269"
    assert form["downloadformat"] == "spat"
    assert form["mapext"] == MAPEXT
    assert form["map"] == off._DWR_MAPFILE
    assert off._dwr_request("Dams", None, "spat")["whichextent"] == "all"


def test_query_keeps_the_plugin_page_rule(monkeypatch):
    """A short page stops even when the service says more remain. A full page
    continues even when exceededTransferLimit is false. That is the plugin rule."""
    def short(url, bbox, offset, page_size):
        return {"features": [{}], "exceededTransferLimit": True}

    monkeypatch.setattr(off, "_query_page", short)
    assert len(off._query("https://example.test/query", (-1, -1, 1, 1))) == 1

    calls = []

    def full_then_short(url, bbox, offset, page_size):
        calls.append(offset)
        if offset == 0:
            return {"features": [{}] * 2000, "exceededTransferLimit": False}
        return {"features": [{}]}

    monkeypatch.setattr(off, "_query_page", full_then_short)
    assert len(off._query("https://example.test/query", (-1, -1, 1, 1))) == 2001
    assert calls == [0, 2000]


def test_query_pages_and_stops_on_a_short_page(monkeypatch):
    calls = []

    def page(url, bbox, offset, page_size):
        calls.append(offset)
        if offset == 0:
            return {"features": [{}] * 2000, "exceededTransferLimit": True}
        return {"features": [{}]}

    monkeypatch.setattr(off, "_query_page", page)
    assert len(off._query("https://example.test/query", (-1, -1, 1, 1))) == 2001
    assert calls == [0, 2000]

    def failed(url, bbox, offset, page_size):
        return {"error": {"message": "nope"}}

    monkeypatch.setattr(off, "_query_page", failed)
    with pytest.raises(RuntimeError, match="nope"):
        off._query("https://example.test/query", (-1, -1, 1, 1))


def test_download_county_normalises_3dhp_and_names_the_county(tmp_path, monkeypatch):
    captured = {}
    feat = {"type": "Feature", "properties": {
        "gnisidlabel": "Maple River", "featuretypelabel": "Stream", "id3dhp": "1"},
        "geometry": {"type": "Point", "coordinates": [-99.0, 47.7]}}

    def fake_to_gpkg(geo, gpkg, layer):
        captured["text"] = open(geo, encoding="utf-8").read()
        captured["layer"] = layer
        open(gpkg, "a").close()

    monkeypatch.setattr(off, "VECTOR_SOURCES", [{
        "layer": "flowlines",
        "name": "3DHP flowlines",
        "url": "https://hydro.nationalmap.gov/arcgis/rest/services/3DHP_all/MapServer/50",
    }])
    monkeypatch.setattr(off, "_query", lambda *a, **k: [feat])
    monkeypatch.setattr(off, "_to_gpkg", fake_to_gpkg)
    monkeypatch.setattr(off, "add_dwr_mapservice", lambda *a, **k: None)
    gpkg = tmp_path / "eddy.gpkg"
    gpkg.write_text("old", encoding="utf-8")
    result = off.download_county(str(gpkg), county="eddy")
    assert result["county"] == "Eddy"
    assert result["notes"] == ["flowlines: 1"]
    assert captured["layer"] == "flowlines"
    written = json.loads(captured["text"])
    props = written["features"][0]["properties"]
    assert props["gnis_name"] == "Maple River"
    assert props["ftype"] == 460
    side = json.loads(Path(result["servers"]).read_text(encoding="utf-8"))
    assert side["vectors"] == ["flowlines"]
    assert side["servers"][0]["id"] == "usgs_imagery"
    assert not gpkg.read_text(encoding="utf-8").startswith("old")


def test_download_county_refuses_an_unknown_county_and_a_short_box(tmp_path, monkeypatch):
    monkeypatch.setattr(off, "VECTOR_SOURCES", [])
    monkeypatch.setattr(off, "add_dwr_mapservice", lambda *a, **k: None)
    with pytest.raises(ValueError, match="Atlantis"):
        off.download_county(str(tmp_path / "no.gpkg"), county="Atlantis")
    with pytest.raises(ValueError, match="bbox"):
        off.download_county(str(tmp_path / "no.gpkg"), bbox=(-1, -1, 1))
    result = off.download_county(
        str(tmp_path / "around.gpkg"), county="around a dam",
        bbox=(-100.8, 46.7, -100.6, 46.9))
    assert result["county"] == "around a dam"
    assert result["notes"] == []


def test_empty_vector_source_is_a_note(tmp_path, monkeypatch):
    monkeypatch.setattr(off, "VECTOR_SOURCES", [
        {"layer": "ponds", "name": "Ponds", "url": "https://example.test/0"}])
    monkeypatch.setattr(off, "_query", lambda *a, **k: [])
    monkeypatch.setattr(off, "add_dwr_mapservice", lambda *a, **k: None)
    result = off.download_county(str(tmp_path / "eddy.gpkg"), county="Eddy")
    assert result["notes"] == ["ponds: no features in Eddy"]


class _Resp(object):
    def __init__(self, raw):
        self.raw = raw

    def read(self):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _zip(member, payload=b"not a real spatialite"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(member, payload)
    return buf.getvalue()


def test_add_dwr_mapservice_posts_the_form_and_notes_a_bad_answer(tmp_path, monkeypatch):
    calls = []

    def urlopen(req, timeout=None):
        assert isinstance(req, urllib.request.Request)
        form = dict(urllib.parse.parse_qsl(req.data.decode()))
        calls.append(form)
        assert req.get_header("User-agent") == "nd-dam-offline"
        qlay = form.get("qlay")
        if qlay == "Dams":
            return _Resp(_zip("Dams.sqlite"))
        if qlay == "Damsline":
            return _Resp(b"<html>no</html>")
        raise AssertionError(qlay)

    written = []
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(off, "_sqlite_to_gpkg",
                        lambda path, table, gpkg, layer: written.append((table, layer, path)))
    gpkg = tmp_path / "county.gpkg"
    notes = off.add_dwr_mapservice(str(gpkg), (-100.85, 46.75, -100.70, 46.85), str(tmp_path))
    assert [c["qlay"] for c in calls] == ["Dams", "Damsline"]
    assert calls[0]["mapext"] == MAPEXT
    assert calls[0]["downloadformat"] == "spat"
    assert written[0][0] == "dams" and written[0][1] == "dwr_dams"
    assert written[0][2].endswith(os.path.join("Dams", "Dams.sqlite"))
    assert notes[0] == "dwr_dams: DWR MapService"
    assert "no file" in notes[1]
    slip = tmp_path / "slip"
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda req, timeout=None: _Resp(_zip("../evil.sqlite")))
    notes = off.add_dwr_mapservice(str(gpkg), (-100.85, 46.75, -100.70, 46.85), str(slip))
    assert any("no SpatiaLite" in note for note in notes)
    assert not (slip.parent / "evil.sqlite").exists()


def test_connect_package_reuses_the_project_fixture_group(tmp_path):
    project = _project_from_fixture()
    root = project.layerTreeRoot()
    added = off.connect_package(str(tmp_path / "missing.gpkg"), project)
    assert len(root.groups()) == 1
    group = root.findGroup("ND Dam offline")
    assert [ly.name() for ly in group.layers()] == added
    assert added == [s["name"] for s in off.SERVERS]
    assert len(project.mapLayers()) == len(added)
    xyz = group.layers()[0]
    assert xyz.source().startswith("type=xyz&url=")
    assert "{z}" in xyz.source()
    assert xyz.provider() == "wms"


def test_side_file_servers_replace_the_builtin_list(tmp_path):
    gpkg = tmp_path / "county.gpkg"
    gpkg.write_bytes(b"")
    side = tmp_path / "county_servers.json"
    side.write_text(json.dumps({"servers": [{
        "name": "Only", "kind": "xyz", "url": "https://example.test/{z}/{y}/{x}",
    }]}), encoding="utf-8")
    project = off.Project()
    added = off.connect_package(str(gpkg), project)
    assert added == ["Only"]
    assert len(project.layerTreeRoot().groups()) == 1


def test_an_empty_side_file_keeps_the_builtin_servers(tmp_path):
    gpkg = tmp_path / "county.gpkg"
    (tmp_path / "county_servers.json").write_text('{"servers": []}', encoding="utf-8")
    added = off.connect_package(str(gpkg), off.Project())
    assert added == [s["name"] for s in off.SERVERS]


def test_arcgis_server_falls_back_to_wms(tmp_path):
    seen = []

    def reader(uri, name, provider):
        seen.append(provider)
        return off.RasterLayer(uri, name, provider, valid=provider != "arcgismapserver")

    gpkg = tmp_path / "county.gpkg"
    (tmp_path / "county_servers.json").write_text(json.dumps({"servers": [{
        "name": "Elevation", "kind": "arcgis",
        "url": "https://elevation.example.test/ImageServer",
    }]}), encoding="utf-8")
    project = off.Project()
    added = off.connect_package(str(gpkg), project, reader)
    assert seen == ["arcgismapserver", "wms"]
    assert added == ["Elevation"]
    layer = project.layerTreeRoot().findGroup("ND Dam offline").layers()[0]
    assert layer.provider() == "wms"
    assert layer.source() == "url=https://elevation.example.test/ImageServer"


def test_connect_package_without_a_project_reuses_one_group(tmp_path):
    off._PROJECT = None
    gpkg = str(tmp_path / "missing.gpkg")
    first = off.connect_package(gpkg)
    second = off.connect_package(gpkg)
    group = off.current_project().layerTreeRoot().findGroup("ND Dam offline")
    assert len(off.current_project().layerTreeRoot().groups()) == 1
    assert first == second
    assert len(group.layers()) == len(first) + len(second)
    off._PROJECT = None


def test_sqlite_lists_the_fixture_layers_without_ogr():
    assert off._sqlite_feature_names(str(GPKG)) == ["dams", "roads"]


def test_a_non_package_has_no_sqlite_layer_names(tmp_path):
    path = tmp_path / "county.gpkg"
    path.write_bytes(b"not a geopackage")
    assert off._sqlite_feature_names(str(path)) == []


def test_a_reader_opens_vectors_when_ogr_is_not_installed(monkeypatch):
    monkeypatch.setattr(off, "_ogr_layer_names", lambda path: (False, []))
    seen = []

    def reader(uri, name, provider):
        seen.append((name, provider))
        return off.RasterLayer(uri, name, provider, valid=True)

    project = off.Project()
    added = off.connect_package(str(GPKG), project, reader)
    assert [(name, provider) for name, provider in seen if provider == "ogr"] == [
        ("dams", "ogr"), ("roads", "ogr")]
    assert added[:2] == ["dams", "roads"]
    assert "|layername=dams" in project.layerTreeRoot().findGroup("ND Dam offline").layers()[0].source()


def test_connect_package_adds_the_geopackage_fixture():
    pytest.importorskip("osgeo.ogr")
    project = _project_from_fixture()
    added = off.connect_package(str(GPKG), project)
    assert added[:2] == ["dams", "roads"]
    assert added[2:] == [s["name"] for s in off.SERVERS]
    group = project.layerTreeRoot().findGroup("ND Dam offline")
    assert [ly.name() for ly in group.layers()[:2]] == ["dams", "roads"]
    assert group.layers()[0].source().endswith("|layername=dams")
    assert len(project.layerTreeRoot().groups()) == 1


def test_to_gpkg_and_sqlite_copy_roundtrip(tmp_path):
    gdal = pytest.importorskip("osgeo.gdal")
    pytest.importorskip("osgeo.ogr")
    geo = tmp_path / "ponds.geojson"
    geo.write_text(json.dumps({"type": "FeatureCollection", "features": [{
        "type": "Feature",
        "properties": {"name": "A"},
        "geometry": {"type": "Point", "coordinates": [-99.1, 47.6]},
    }]}), encoding="utf-8")
    dest = tmp_path / "county.gpkg"
    off._to_gpkg(str(geo), str(dest), "ponds")
    off._sqlite_to_gpkg(str(GPKG), "roads", str(dest), "dwr_roads")
    dataset = gdal.OpenEx(str(dest), gdal.OF_VECTOR)
    assert dataset is not None
    names = [dataset.GetLayer(i).GetName() for i in range(dataset.GetLayerCount())]
    assert names == ["ponds", "dwr_roads"]
    ponds = dataset.GetLayerByName("ponds")
    assert ponds.GetFeatureCount() == 1
    dataset = None
