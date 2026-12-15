"""Work-folder layout. The layout.py half of DamSafety_Screening/tests/test_layout.py.

Whether an empty folder counts as a finished Screening step is the plugin
window (workflow.is_done). That check is not ported.
"""
import json
import os

from damsuite_core.screening.science import layout as ly


def test_step_folders_and_ensure_layout(tmp_path):
    assert ly.step_folders() == [
        "2_terrain", "3_stage_storage", "5_hydrographs", "6_triage_envelopes",
        "7_simulations", "9_sensitivity", "10_reports", "11_benchmark"]
    assert "16_terrain" in ly.step_folders(optional=True)
    assert ly.STEP_OUTPUTS["1"]["OUT"] == "1_dams.gpkg"
    assert ly.STEP_OUTPUTS["3"]["CURVES"] == "3_stage_storage"
    assert ly.STEP_OUTPUTS["4"]["OUTP"] == "4_breach_points.gpkg"
    assert ly.STEP_OUTPUTS["5"]["OUT"] == "5_dams_breach.gpkg"

    work = tmp_path / "County"
    made = ly.ensure_layout(str(work))
    for rel in ly.step_folders() + ["_downloads", "_logs", "Dams", "README.txt", "_layout.json"]:
        assert (work / rel).exists(), rel
    assert os.listdir(work / "Dams") == []
    assert json.load(open(work / "_layout.json"))["dams_folder"] == "Dams"
    assert len(made) == 1 + 8 + 2 + 1 + 2

    (work / "README.txt").write_text("mine")
    (work / "2_terrain" / "tile.tif").write_text("x")
    os.rmdir(work / "_logs")
    (work / "_logs").write_text("keep")
    assert ly.ensure_layout(str(work)) == []
    assert (work / "README.txt").read_text() == "mine"
    assert (work / "_logs").read_text() == "keep"
    assert os.listdir(work / "2_terrain") == ["tile.tif"]

    other = tmp_path / "elsewhere" / "dams"
    ly.ensure_layout(str(tmp_path / "W2"), str(other))
    assert other.is_dir() and os.listdir(other) == []
    assert not (tmp_path / "W2" / "Dams").exists()


def test_layout_refuses_a_pack_a_reproduction_and_a_dam_folder(tmp_path):
    def refused(fn, *args):
        try:
            fn(*args)
        except ly.LayoutRefused:
            return True
        return False

    pack = tmp_path / "ND_Dam_Suite_Pack" / "x"
    assert refused(ly.ensure_layout, str(pack))
    assert not (tmp_path / "ND_Dam_Suite_Pack").exists()
    assert refused(ly.ensure_dams_folder, str(pack))
    repro = tmp_path / "repro"
    repro.mkdir()
    (repro / ly.REPRO_MARKER).write_text("")
    assert refused(ly.ensure_layout, str(repro))
    assert refused(ly.ensure_layout, str(repro / "sub"))
    dam = tmp_path / "one"
    dam.mkdir()
    (dam / "dam.json").write_text("{}")
    assert refused(ly.ensure_layout, str(dam))
    assert refused(ly.ensure_layout, "")
