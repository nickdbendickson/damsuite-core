"""Screening science that imports no QGIS: grid helpers, breach direction and
hydrograph, storage, reservoir, domain, hydro-conditioning, triage, the
estimate step, the LISFLOOD-FP deck writers (solver_io), the built-in
shallow-water engine (fv_engine), plain failure notes (errors), and the
DEM download helpers (dem_zunit, nd_counties, proj_offline, terrain,
solve_gate, warp_opts, lidar_tnm).

Every module here is a byte-identical copy of the same file in
DWR_Plugins DamSafety_Screening/core at the commit named in SOURCE.json.
Do not edit them here: change the plugin's copy, then run
tools/sync_screening_science.py so the two stay one copy. The test
tests/test_sci_source.py fails if a file and SOURCE.json disagree.

The chain files are grid helpers, breach direction and hydrograph, storage,
reservoir, domain, hydro-conditioning, triage and the estimate step. The
download helpers pinned the same way are dem_zunit, nd_counties (with
nd_counties.geojson and nd_outline_5070.json), proj_offline, terrain,
solve_gate, warp_opts and lidar_tnm. screening/dem_download.py calls them
as siblings; the pinned bytes are not edited to do that.
"""
