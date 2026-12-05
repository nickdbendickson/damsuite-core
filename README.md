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

## Status (2026-12-05)

What is on `main` is the contract for each step: interfaces and their tests (23 pass, no QGIS). No screening or hazard science has moved here yet; it still lives in `DWR_Plugins`.

| Step | What | Where the PR lands | Status |
|---|---|---|---|
| 1 | Desk calls the Runner CLI by default | `damit-desk` | Desk finds `ndbreach_cli.py` / `damit_cli.py` (`algorithms.py`). `damsuite_core.cli.config` builds the CLI JSON |
| 2 | `damsuite_core.screening` | this repo, then a thin wrapper in `DWR_Plugins` | Chain contract on main (`screening/chain.py`: one function per step, resume, reach limit). The science port is not started |
| 3 | Port Hazard onto the core | this repo, then a thin wrapper in `DWR_Plugins` | Subject-dam rule copied (`hazard/subject.py`, same count). The seven Hazard stages are not started. Weeks |
| 4 | Package the desk as its own app | `damit-desk` + installer | Install-root rules on main (`install/paths.py`). Packaging blocked on 2-3. Desk release workflow: damit-desk PR 41 |
| 5 | QGIS as the review/edit tool | all three | Review-file compare and record-layout check on main (`review/`). Blocked on 2-3 |

The next real PR is step 2's science: move the Screening `core` files that import QGIS onto GDAL/OGR here, with golden tests on ND00199 before the plugin wrapper changes.

## Docs

- [PLAN.md](PLAN.md) — the five steps, files, interfaces, tests, and where a result can move
- [docs/reference-case.md](docs/reference-case.md) — ND00199 (Absaraka) and the Casselton gap
- [docs/risks.md](docs/risks.md) — open questions

## Package

`damsuite_core` imports no QGIS. It depends on GDAL/OGR, numpy, and shapely. The QGIS plugins become thin wrappers over the same functions, so the desk and QGIS cannot drift.

Nothing in this package runs a flood yet. The scaffold is the interface. The science stays in `DWR_Plugins` until a step's PR moves it, with side-by-side numbers.
