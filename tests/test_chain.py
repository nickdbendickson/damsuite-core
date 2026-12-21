"""The chain orchestration. No QGIS and no flood."""

import os

import pytest

from damsuite_core.screening.chain import STEPS, ChainError, retry_3dep, run_chain


def _steps(log):
    def make(name):
        def fn(dam, work, reach):
            log.append((name, reach))
            return {"ok": True}
        return fn
    return {name: make(name) for name in STEPS}


def test_a_missing_reach_does_not_run(tmp_path):
    with pytest.raises(ChainError):
        run_chain({"dam_id": "ND00199"}, str(tmp_path), None, _steps([]))


def test_a_closed_dem_does_not_run(tmp_path):
    log = []
    with pytest.raises(ChainError, match="did not open"):
        run_chain(
            {"dam_id": "ND00199", "dem": "/no/such.tif"},
            str(tmp_path),
            8,
            _steps(log),
            dem_ok=lambda path: False,
        )
    assert log == []


def test_resume_reruns_when_the_reach_changes(tmp_path):
    log = []
    steps = _steps(log)
    dam = {"dam_id": "ND00199", "dem": "/data/dem.tif"}
    run_chain(dam, str(tmp_path), 8, steps, dem_ok=lambda p: True)
    assert [name for name, _ in log] == list(STEPS)
    log.clear()
    run_chain(dam, str(tmp_path), 8, steps, dem_ok=lambda p: True)
    assert log == []
    run_chain(dam, str(tmp_path), 6, steps, dem_ok=lambda p: True)
    assert [name for name, reach in log] == list(STEPS)
    assert {reach for _, reach in log} == {6}


@pytest.mark.parametrize("key, value", [
    ("height_ft", 21.0),
    ("storage_acft", 1700.0),
    ("breach_method", "macdonald"),
    ("manning_n", 0.06),
    ("z_units", "ft"),
])
def test_resume_reruns_when_a_dam_input_changes(tmp_path, key, value):
    log = []
    steps = _steps(log)
    dam = {
        "dam_id": "ND00199", "dem": "/data/dem.tif", "height_ft": 20.0,
        "storage_acft": 1615.496, "breach_method": "froehlich",
        "manning_n": 0.05, "z_units": "auto",
    }
    run_chain(dam, str(tmp_path), 8, steps)
    log.clear()
    run_chain(dict(dam), str(tmp_path), 8, steps)
    assert log == []
    changed = dict(dam, **{key: value})
    run_chain(changed, str(tmp_path), 8, steps)
    assert [name for name, _ in log] == list(STEPS)


def test_resume_reruns_when_the_dem_file_is_replaced(tmp_path):
    dem = tmp_path / "dem.tif"
    dem.write_bytes(b"first")
    work = str(tmp_path / "work")
    log = []
    steps = _steps(log)
    dam = {"dam_id": "ND00199", "dem": str(dem)}
    run_chain(dam, work, 8, steps)
    log.clear()
    run_chain(dam, work, 8, steps)
    assert log == []
    dem.write_bytes(b"second, longer")
    run_chain(dam, work, 8, steps)
    assert [name for name, _ in log] == list(STEPS)


def test_a_missing_step_is_not_skipped(tmp_path):
    with pytest.raises(ChainError, match="flood"):
        run_chain({"dam_id": "ND00199"}, str(tmp_path), 8, {"prepare": lambda *a: None})


def test_3dep_retries_an_oserror_and_not_a_bad_request():
    calls = {"n": 0}

    def fetch():
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError("reset")
        return "tile"

    assert retry_3dep(fetch) == "tile"
    assert calls["n"] == 3
    with pytest.raises(ValueError):
        retry_3dep(lambda: (_ for _ in ()).throw(ValueError("bad box")))


def test_no_qgis_name_in_the_package():
    root = os.path.join(os.path.dirname(__file__), "..", "damsuite_core")
    for dirpath, _, names in os.walk(root):
        for name in names:
            if name.endswith(".py"):
                text = open(os.path.join(dirpath, name), encoding="utf-8").read()
                assert "import qgis" not in text
                assert "from qgis" not in text


def test_resume_reruns_a_step_whose_output_was_deleted(tmp_path):
    """Deleting a step's output ("delete it to have it made again") reruns it and the later steps (#49)."""
    log = []
    steps = _steps(log)
    work = tmp_path / "work"

    def terrain(dam, work_, reach):
        log.append(("terrain", reach))
        folder = os.path.join(work_, "2_terrain")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "dam_ND00199.tif"), "wb") as fh:
            fh.write(b"clip")
        return {"out": folder, "n": 1}

    steps["terrain"] = terrain
    dam = {"dam_id": "ND00199", "dem": "/data/dem.tif"}
    run_chain(dam, str(work), 8, steps)
    log.clear()
    run_chain(dam, str(work), 8, steps)
    assert log == []
    os.remove(work / "2_terrain" / "dam_ND00199.tif")
    results = run_chain(dam, str(work), 8, steps)
    assert [name for name, _ in log] == list(STEPS)[1:]
    assert results["prepare"] == {"skipped": True} and results["terrain"]["n"] == 1
    assert (work / "2_terrain" / "dam_ND00199.tif").exists()
    log.clear()
    assert all(v == {"skipped": True} for v in run_chain(dam, str(work), 8, steps).values())
    assert log == []
    # a manifest from a core that recorded no outputs still skips on the digest alone
    import json
    manifest_path = work / "chain-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert manifest["outputs"]["terrain"] == [os.path.join("2_terrain", "dam_ND00199.tif")]
    del manifest["outputs"]
    manifest_path.write_text(json.dumps(manifest))
    os.remove(work / "2_terrain" / "dam_ND00199.tif")
    run_chain(dam, str(work), 8, steps)
    assert log == []
