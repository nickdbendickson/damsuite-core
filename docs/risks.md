# Risks and open questions

## Open

- **Casselton gap.** Mac Boann on ND00199 stops about a mile short of Casselton (Significant). PC LISFLOOD-FP floods Casselton (High, LIJ 21.3). Same dam, datum and dam line ruled out, cloud Boann with the PC inputs still short. Do not close this by changing either engine inside a port PR.
- **Which four Screening core files import qgis.** The 2026-12-01 count is 4 of 52. `offline.py` is one (it opens a QGIS project). Name the other three in the Step 2 PR from a fresh search, not from memory.
- **US Runner CLI.** `ndbreach_cli.py` exists. `damit_runner` may not. Step 1's US half is a separate PR in `damit` if the search finds no CLI.
- **`feat/run-setup`.** In flight on `damit-desk`. Step 1 branches from `main`, not from that branch.
- **Review stores.** `Structure_Review_Decisions.csv`, `ReviewStore`, and `habitable_review.json` can disagree on whether a structure is habitable. Step 5 must pick one and show the disagreement before deleting a file.
- **Dam folder layout.** `damit/` and `nd_dam_suite/` are not the same tree. One dam record is a Step 5 decision, not a silent rename.

## Cost

- Hazard is on the order of 66k lines and is written against QGIS layers. Step 3 is weeks.
- Two front ends over one core drift unless this package has its own tests and its own version. `damsuite_core.__version__` is that version. It is not the plugin version.
- GDAL is still required. It is a library, not a 2.9 GB / 243-package QGIS env.

## What does not move a result by itself

- Calling `ndbreach_cli.py run` instead of `qgis_process` with the same JSON keys.
- Importing a function from this package instead of from the plugin, when the function body is unchanged.
- A PyInstaller freeze of an already-pinned env.

## What does

- A different `max_extent_mi`, Manning n, breach method, DEM z-unit, or cell size.
- A different sampler (edge ring, point radius, NoData rule).
- A different road rule (interstate substring vs route number, missing AADT as Low vs Medium).
- Resume that skips a step whose inputs changed.
- A GDAL build that reads a vertical unit differently.
