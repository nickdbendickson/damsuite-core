"""The scaffold imports nothing from QGIS and refuses to invent a result."""

import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = ROOT / "damsuite_core"


def test_no_qgis_import():
    bad = []
    for path in PKG.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                if name == "qgis" or name.startswith("qgis."):
                    bad.append("{}: {}".format(path.relative_to(ROOT), name))
    assert bad == []


def test_version_is_independent_of_the_plugins():
    import damsuite_core
    assert damsuite_core.__version__ == "0.1.0"


def test_pyproject_deps_match_landed_imports():
    """F18: packaging must declare what the landed code imports."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # Ignore comments: only quoted package names count as declared deps.
    declared = set()
    for line in text.splitlines():
        code = line.split("#", 1)[0]
        for token in ('"numpy"', '"scipy"', '"shapely"', '"gdal"', '"GDAL"'):
            if token in code:
                declared.add(token.strip('"').lower())
    assert declared == {"numpy", "scipy", "gdal"}
    required, optional = text.split("[project.optional-dependencies]", 1)
    assert '"numpy"' in required
    assert '"scipy"' not in required
    assert '"GDAL"' not in required and '"gdal"' not in required
    assert 'storage = ["scipy"]' in optional
    assert 'gdal = ["GDAL"]' in optional


def test_qgis_coupled_names_the_unported_screening_files():
    """Fresh rg on DWR_Plugins 7e7a1cc: four Screening core files import QGIS.

    more_layers, offline, runner and dem_download are all ported in this
    package. runner is not wired into run_chain. workflow.py does not
    import the qgis package.
    """
    from damsuite_core.screening.chain import QGIS_COUPLED

    assert QGIS_COUPLED == ()


def test_hazard_structures_and_charts_have_landed():
    """All seven hazard stage modules have landed. The map book has not."""
    from damsuite_core.hazard import STAGES

    hazard_dir = PKG / "hazard"
    assert (hazard_dir / "structures.py").is_file()
    assert (hazard_dir / "subject.py").is_file()
    assert (hazard_dir / "charts.py").is_file()
    assert (hazard_dir / "roads.py").is_file()
    assert (hazard_dir / "nd_class.py").is_file()
    assert (hazard_dir / "network.py").is_file()
    assert (hazard_dir / "eap.py").is_file()
    assert (hazard_dir / "report.py").is_file()
    landed = {"structures", "charts", "roads", "nd_class", "network", "eap", "report"}
    for name in STAGES:
        path = hazard_dir / "{}.py".format(name)
        if name in landed:
            assert path.is_file()
        else:
            assert not path.exists()
            assert not (hazard_dir / name).is_dir()


def test_chain_does_not_run_without_its_steps():
    from damsuite_core.screening.chain import ChainError, run_chain
    with pytest.raises(ChainError):
        run_chain({"dam_id": "ND00199"}, "/tmp/work", max_extent_mi=8, steps={})


def test_config_requires_the_three_fields():
    from damsuite_core.cli import build_config
    with pytest.raises(ValueError, match="dem"):
        build_config({"dam_id": "ND00199", "output": "/tmp/out"})


def test_config_does_not_invent_a_reach():
    from damsuite_core.cli import build_config
    cfg = build_config({
        "dam_id": "ND00199",
        "dem": "/data/dem.tif",
        "output": "/tmp/out",
        "point": [0, 0],
        "height_ft": 20,
    })
    assert "max_extent_mi" not in cfg["model"]
    assert cfg["breach"]["method"] == "froehlich"
    assert cfg["dem"]["z_units"] == "auto"


def test_config_passes_a_reach_the_desk_set():
    from damsuite_core.cli import build_config
    cfg = build_config({
        "dam_id": "ND00199",
        "dem": "/data/dem.tif",
        "output": "/tmp/out",
        "max_extent_mi": 6,
        "tier": "lisflood",
    })
    assert cfg["model"]["max_extent_mi"] == 6
    assert cfg["model"]["tier"] == "lisflood"
