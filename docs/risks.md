# Risks and open questions

## Open

- **Casselton gap.** Mac Boann on ND00199 stops about a mile short of Casselton (Significant). PC LISFLOOD-FP floods Casselton (High, LIJ 21.3). Same dam, datum and dam line ruled out, cloud Boann with the PC inputs still short. Do not close this by changing either engine inside a port PR.
- **US Runner CLI.** `ndbreach_cli.py` exists. `damit_runner` may not. Step 1's US half is a separate PR in `damit` if the search finds no CLI.
- **`feat/run-setup`.** In flight on `damit-desk`. Step 1 branches from `main`, not from that branch.
- **Review stores.** `Structure_Review_Decisions.csv`, `ReviewStore`, and `habitable_review.json` can disagree on whether a structure is habitable. Step 5 must pick one and show the disagreement before deleting a file.
- **Dam folder layout.** `damit/` and `nd_dam_suite/` are not the same tree. One dam record is a Step 5 decision, not a silent rename.

## Settled

- **Which Screening core files import qgis.** Checked 2026-12-14 on DWR_Plugins `105f509` (52 Python files in `DamSafety_Screening/core`). `rg -i qgis` names 36 files. Four import the qgis package: `more_layers.py` (`QgsVectorLayer`), `offline.py` (`QgsProject`, `QgsRasterLayer`, `QgsVectorLayer`), `runner.py` (`QgsMessageLog`), `dem_download.py` (`QgsSettings`, `QgsMessageLog`). `workflow.py` matches the word only. `more_layers`, `offline` and `runner` have QGIS-free copies in this package (`runner` uses Python logging and is not wired into `run_chain`). `dem_download` is still only in the plugin.

## Cost

- Hazard is about 72k lines of Python outside its tests, 91k with them (`DamSafety_Hazard`, 122 top-level modules, on DWR_Plugins `7e7a1cc`, 2026-12-15). It is written against QGIS layers. Step 3 is weeks.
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
