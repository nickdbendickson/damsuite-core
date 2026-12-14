"""QGIS-free extra-layer URIs. GeoPackage cases skip when GDAL is missing."""

import json
from pathlib import Path

import pytest

from damsuite_core.screening.more_layers import (
    _select_layer, layer_name, open_uris, pick, uris)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "screening"
GPKG = FIXTURES / "layers.gpkg"


def test_uris_splits_on_double_semicolon_and_drops_blanks():
    assert uris(" a.gpkg|layername=a ;;  ;; b.gpkg ") == [
        "a.gpkg|layername=a", "b.gpkg"]
    assert uris(None) == []
    assert uris("   ") == []


def test_pick_keeps_the_layers_own_spelling():
    assert pick(["AADT", "RoadClass"], "", "aadt", "AADT") == "AADT"
    assert pick(["sole_access"], None, "nope") is None
    assert pick(None, "aadt") is None


def test_layer_name_accepts_a_method_a_string_and_a_failure():
    assert layer_name(type("L", (), {"name": lambda self: "roads"})()) == "roads"
    assert layer_name(type("L", (), {"name": "ponds"})()) == "ponds"

    def boom():
        raise RuntimeError("no name")

    assert layer_name(type("L", (), {"name": staticmethod(boom)})()) == "layer"
    assert layer_name(object()) == "layer"


def test_open_uris_with_a_reader_keeps_valid_layers_and_records_the_rest():
    class _Layer(object):
        def __init__(self, uri, name, valid):
            self._uri, self._name, self._valid = uri, name, valid

        def name(self):
            return self._name

        def source(self):
            return self._uri

        def isValid(self):
            if "boom" in self._uri:
                raise RuntimeError("isValid failed")
            return self._valid

    def reader(uri, name):
        if uri.endswith("raise"):
            raise RuntimeError("reader failed")
        return _Layer(uri, name, "bad" not in uri)

    layers, bad = open_uris(" good.gpkg ;; bad.gpkg ;; boom.gpkg ", reader)
    assert [ly.source() for ly in layers] == ["good.gpkg"]
    assert layer_name(layers[0]) == "good"
    assert bad == ["bad.gpkg", "boom.gpkg"]
    assert open_uris("", reader) == ([], [])
    with pytest.raises(RuntimeError, match="reader failed"):
        open_uris("x.raise", reader)


class _Dataset(object):
    def __init__(self, count):
        self._count = count

    def GetLayerCount(self):
        return self._count

    def GetLayer(self, index):
        return "layer-{}".format(index)

    def GetLayerByName(self, name):
        return "named-{}".format(name)


def test_a_bad_layer_id_does_not_open_the_first_layer():
    dataset = _Dataset(2)
    assert _select_layer(dataset, None, None, True) is None
    assert _select_layer(dataset, None, 9, True) is None
    assert _select_layer(dataset, None, -1, True) is None
    assert _select_layer(dataset, None, 1, True) == "layer-1"
    assert _select_layer(dataset, None, None, False) == "layer-0"
    assert _select_layer(dataset, "roads", None, True) == "named-roads"


def test_open_uris_rejects_a_non_numeric_layer_id():
    pytest.importorskip("osgeo.ogr")
    uri = "{}|layerid=nope".format(GPKG)
    layers, bad = open_uris(uri)
    assert layers == [] and bad == [uri]
    named = "{}|layername=roads|layerid=nope".format(GPKG)
    layers, bad = open_uris(named)
    assert bad == []
    assert "aadt" in layers[0].fields().names()


def test_open_uris_reads_the_geopackage_fixture():
    """layers.gpkg: layer dams (dam_id) then roads (aadt). Written with GDAL."""
    pytest.importorskip("osgeo.ogr")
    assert GPKG.is_file()
    dams = "{}|layername=dams".format(GPKG)
    roads = "{}|layername=roads".format(GPKG)
    missing = "{}|layername=missing".format(GPKG)
    layers, bad = open_uris("{};; {};; {}".format(dams, missing, roads))
    assert bad == [missing]
    assert [layer_name(ly) for ly in layers] == ["layers", "layers"]
    assert [ly.source() for ly in layers] == [dams, roads]
    assert "dam_id" in layers[0].fields().names()
    assert "aadt" in layers[1].fields().names()
    first, none = open_uris(str(GPKG))
    assert len(first) == 1 and none == []
    assert "dam_id" in first[0].fields().names()
    by_id, bad_id = open_uris("{}|layerid=1".format(GPKG))
    assert bad_id == []
    assert "aadt" in by_id[0].fields().names()
    gone, bad_gone = open_uris(str(GPKG.with_name("no-such.gpkg")))
    assert gone == [] and bad_gone == [str(GPKG.with_name("no-such.gpkg"))]
    out_of_range, bad_range = open_uris("{}|layerid=9".format(GPKG))
    assert out_of_range == [] and bad_range == ["{}|layerid=9".format(GPKG)]


def test_project_fixture_names_the_offline_group():
    spec = json.loads((FIXTURES / "project.json").read_text(encoding="utf-8"))
    assert spec["groups"] == ["ND Dam offline"]
