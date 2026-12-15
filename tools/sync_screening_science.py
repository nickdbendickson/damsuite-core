"""Copy the QGIS-free Screening science files from a DWR_Plugins checkout.

    python tools/sync_screening_science.py /path/to/DWR_Plugins [REF]

REF defaults to origin/main. Each file is taken with `git show REF:path`, so
the working tree of the checkout does not matter. Writes
damsuite_core/screening/science/<name>.py and SOURCE.json (commit + sha256).

FILES live in DamSafety_Screening/core. OUTSIDE is the same kind of copy when
the file lives somewhere else in the plugins (damsuite/, the Runner). SOURCE.json
keeps `path` as the Screening core directory and records each outside file's
own path under `paths`, so the pin stays honest about where the bytes came from.
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(HERE, "damsuite_core", "screening", "science")
PLUGIN_DIR = "DamSafety_Screening/core"
FILES = ("gridutil", "breach_hydro", "breach_dir", "storage", "reservoir",
         "domain", "hydrocond", "triage", "estimate", "solver_io", "fv_engine",
         "errors", "dem_zunit", "nd_counties", "proj_offline", "terrain",
         "solve_gate", "warp_opts", "lidar_tnm",
         "inventory", "dugouts", "proposed",
         # tools 6 and 8: the ND hazard rules and the road traffic-count helpers
         "hazard", "nd_hazard", "road_aadt", "aadt_join")
# Non-Python bytes the modules above open from beside themselves.
DATA = ("nd_counties.geojson", "nd_outline_5070.json", "acer_tm11_charts.json")
# dest name -> path in the DWR_Plugins tree. Not under PLUGIN_DIR.
OUTSIDE = {
    "structure_flags.py": "DamSafety_Core/damsuite/structure_flags.py",
    "gdalsafe.py": "DamSafety_Core/damsuite/gdalsafe.py",
    "layout.py": "DamSafety_Core/damsuite/layout.py",
    "midcrest.py": "DamSafety_Core/damsuite/midcrest.py",
}
# dest name -> path. Written to damsuite_core/screening/damsuite/, because the
# pinned science files import them as `from ..damsuite import <name>`
# (nd_hazard: tm11_curves, nodata_sample; aadt_join: suitegpkg; lidar_tnm:
# gdalsafe). Hashes go in SOURCE.json under "damsuite".
DAMSUITE = {
    "gdalsafe.py": "DamSafety_Core/damsuite/gdalsafe.py",
    "tm11_curves.py": "DamSafety_Core/damsuite/tm11_curves.py",
    "nodata_sample.py": "DamSafety_Core/damsuite/nodata_sample.py",
    "suitegpkg.py": "DamSafety_Core/damsuite/suitegpkg.py",
}
SHIM_DEST = os.path.join(HERE, "damsuite_core", "screening", "damsuite")


def _take(repo, commit, rel):
    return subprocess.check_output(["git", "-C", repo, "show", "{}:{}".format(commit, rel)])


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    repo, ref = argv[1], (argv[2] if len(argv) > 2 else "origin/main")
    commit = subprocess.check_output(["git", "-C", repo, "rev-parse", ref], text=True).strip()
    files = {}
    for name in FILES:
        rel = "{}/{}.py".format(PLUGIN_DIR, name)
        data = _take(repo, commit, rel)
        with open(os.path.join(DEST, name + ".py"), "wb") as fh:
            fh.write(data)
        files[name + ".py"] = hashlib.sha256(data).hexdigest()
    for name in DATA:
        rel = "{}/{}".format(PLUGIN_DIR, name)
        data = _take(repo, commit, rel)
        with open(os.path.join(DEST, name), "wb") as fh:
            fh.write(data)
        files[name] = hashlib.sha256(data).hexdigest()
    paths = {}
    for name, rel in sorted(OUTSIDE.items()):
        data = _take(repo, commit, rel)
        with open(os.path.join(DEST, name), "wb") as fh:
            fh.write(data)
        files[name] = hashlib.sha256(data).hexdigest()
        paths[name] = rel
    shim = {}
    for name, rel in sorted(DAMSUITE.items()):
        data = _take(repo, commit, rel)
        with open(os.path.join(SHIM_DEST, name), "wb") as fh:
            fh.write(data)
        shim[name] = {"path": rel, "sha256": hashlib.sha256(data).hexdigest()}
    src = {
        "repo": "DWR_Plugins",
        "damsuite": shim,
        "path": PLUGIN_DIR,
        "commit": commit,
        "files": files,
        "paths": paths,
    }
    with open(os.path.join(DEST, "SOURCE.json"), "w", encoding="utf-8") as fh:
        json.dump(src, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("synced {} files ({} outside Screening core) and {} damsuite files from {}".format(
        len(files), len(paths), len(shim), commit[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
