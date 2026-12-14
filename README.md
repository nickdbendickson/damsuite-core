# damsuite-core

Plain-Python core for DamIT Desk. The desk runs a dam-breach screening end to end without QGIS. QGIS stays an optional tool for reviewing and editing results.

Private. Do not merge a pull request until PierreD says "merge."

## Ground rules

- One PR per step. PierreD merges, on his explicit "merge."
- Any change that can move a result carries side-by-side numbers against today's results. See [docs/reference-case.md](docs/reference-case.md).
- The existing QGIS plugins keep working throughout. The desk path and the QGIS path share this core. They do not fork.
- Windows path rules: short install root, no spaces, no `~`. Avoid `file://` package caching.
- Do not collide with the in-flight `feat/run-setup` branch on `damit-desk`.

## Repos this touches

| Repo | Role |
|---|---|
| `damsuite-core` (this) | The plain-Python package and the plan |
| `damit-desk` | The desktop app. Step 1 lands here, off `feat/run-setup` |
| `DWR_Plugins` (private) | ND plugins. Steps 2 and 3 thin the Processing wrappers |
| `damit` | US plugins and the installer. Step 1 adds a CLI if `damit_runner` lacks one |

## Status (2026-12-14)

What is on `main` is the contract for each step plus the first screening science files (copies of the plugin's, not yet the plugin's source). Hazard stage 1 (structures and habitability) samples depth and velocity and decides habitability. It does not assign an ACER zone. Stages 2-7 are not implemented.

| Step | What | Where the PR lands | Status |
|---|---|---|---|
| 1 | Desk calls the Runner CLI by default | `damit-desk` | Desk finds `ndbreach_cli.py` / `damit_cli.py` (`algorithms.py`). `damsuite_core.cli.config` builds the CLI JSON |
| 2 | `damsuite_core.screening` | this repo, then a thin wrapper in `DWR_Plugins` | Chain contract on main (`screening/chain.py`). The nine QGIS-free science files (grid helpers, breach direction and hydrograph, storage, reservoir, domain, hydro-conditioning, triage, estimate) are byte-identical copies in `screening/science/`, pinned by `SOURCE.json` and synced with `tools/sync_screening_science.py`, with the plugin's own tests. The ND00199 golden screening run is `tests/test_nd00199_golden.py`. Not yet ported: the five files that import QGIS |
| 3 | Port Hazard onto the core | this repo, then a thin wrapper in `DWR_Plugins` | Stage 1 is `hazard/structures.py` (habitability and the 20 m NoData-receptor rule), pinned by `tests/test_nd00199_hazard_golden.py`. No ACER zone. Stages 2-7 are not started. Weeks |
| 4 | Package the desk as its own app | `damit-desk` + installer | Install-root rules on main (`install/paths.py`). Packaging blocked on 2-3. Desk release workflow: damit-desk PR 41 |
| 5 | QGIS as the review/edit tool | all three | Review-file compare and record-layout check on main (`review/`). Blocked on 2-3 |

Next for step 2: the five Screening `core` files that import QGIS (`more_layers`, `offline`, `runner`, `dem_download`, `workflow`) onto GDAL/OGR here, before the plugin wrapper changes. The ND00199 golden run that pins today's screening numbers is `tests/test_nd00199_golden.py` (`tests/fixtures/nd00199/`).

## Docs

- [PLAN.md](PLAN.md) — the five steps, files, interfaces, tests, and where a result can move
- [docs/reference-case.md](docs/reference-case.md) — ND00199 (Absaraka) and the Casselton gap
- [docs/risks.md](docs/risks.md) — open questions

## Package

`damsuite_core` imports no QGIS. Declared dependencies match what the landed code imports: `numpy` is required (screening science); `scipy` is an optional extra (`pip install damsuite-core[storage]`) used only for above/below-pool volume in `storage.py`. GDAL/OGR and shapely are planned for later Screening/Hazard ports and are not declared yet. The QGIS plugins become thin wrappers over the same functions, so the desk and QGIS cannot drift.

Nothing in this package runs a flood model or assigns an ND or TM 11 class. Hazard stage 1 samples structures and decides habitability; the ACER zone is stage 2 and has not started. The plugin's files stay the source of the science until the step 2 wrapper PR in `DWR_Plugins` imports this package instead, with side-by-side numbers on ND00199.
