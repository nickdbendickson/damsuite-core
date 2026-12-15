"""Screening science that imports no QGIS.

The chain-step modules (grid helpers, breach direction and hydrograph,
storage, reservoir, domain, hydro-conditioning, triage, the estimate step),
the flood-driver helpers (solver_io, fv_engine, errors), the download
helpers (dem_zunit, nd_counties, proj_offline, terrain, solve_gate,
warp_opts, lidar_tnm) and the inventory, dugout and proposed modules are
byte-identical copies of DamSafety_Screening/core. structure_flags,
gdalsafe, layout and midcrest are the same kind of copy from elsewhere in
the plugins; SOURCE.json `paths` names those files. nd_counties.geojson is
pinned beside nd_counties.py. nd_outline_5070.json is pinned under
SOURCE.json `data`. Do not edit them here: change the plugin's copy, then
run tools/sync_screening_science.py so the two stay one copy. The test
tests/test_sci_source.py fails if a file and SOURCE.json disagree.

screening/dem_download.py calls the download helpers as siblings; the
pinned bytes are not edited to do that.
"""
