"""Copy the QGIS-free Screening science files from a DWR_Plugins checkout.

    python tools/sync_screening_science.py /path/to/DWR_Plugins [REF]

REF defaults to origin/main. Each file is taken with `git show REF:path`, so
the working tree of the checkout does not matter. Writes
damsuite_core/screening/science/<name>.py and SOURCE.json (commit + sha256).

FILES live in DamSafety_Screening/core. OUTSIDE is the same kind of copy when
the file lives somewhere else in the plugins (damsuite/, the Runner). SOURCE.json
keeps `path` as the Screening core directory and records each outside file's
own path under `paths`, so the pin stays honest about where the bytes came from.
DATA files sit beside the modules. nd_counties.geojson is listed with the
modules (it is text the pin test may read). nd_outline_5070.json is recorded
under `data`, because it is not a Python module.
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
         "inventory", "dugouts", "proposed")
# Beside the modules. geojson stays in "files"; the outline json stays in "data".
DATA_IN_FILES = ("nd_counties.geojson",)
DATA = ("nd_outline_5070.json",)
# dest name -> path in the DWR_Plugins tree. Not under PLUGIN_DIR.
OUTSIDE = {
    "structure_flags.py": "DamSafety_Core/damsuite/structure_flags.py",
    "gdalsafe.py": "DamSafety_Core/damsuite/gdalsafe.py",
    "layout.py": "DamSafety_Core/damsuite/layout.py",
    "midcrest.py": "DamSafety_Core/damsuite/midcrest.py",
}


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
    for name in DATA_IN_FILES:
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
    extra = {}
    for name in DATA:
        rel = "{}/{}".format(PLUGIN_DIR, name)
        data = _take(repo, commit, rel)
        with open(os.path.join(DEST, name), "wb") as fh:
            fh.write(data)
        extra[name] = hashlib.sha256(data).hexdigest()
    src = {
        "repo": "DWR_Plugins",
        "path": PLUGIN_DIR,
        "commit": commit,
        "files": files,
        "data": extra,
        "paths": paths,
    }
    with open(os.path.join(DEST, "SOURCE.json"), "w", encoding="utf-8") as fh:
        json.dump(src, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("synced {} files and {} data files from {}".format(len(files), len(extra), commit[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
