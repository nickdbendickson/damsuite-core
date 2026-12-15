"""Screening science that imports no QGIS: grid helpers, breach direction and
hydrograph, storage, reservoir, domain, hydro-conditioning, triage, the
estimate step, the LISFLOOD-FP deck writers (solver_io), the built-in
shallow-water engine (fv_engine) and plain failure notes (errors).

Every module here is a byte-identical copy of the same file in
DWR_Plugins DamSafety_Screening/core at the commit named in SOURCE.json.
Do not edit them here: change the plugin's copy, then run
tools/sync_screening_science.py so the two stay one copy. The test
tests/test_sci_source.py fails if a file and SOURCE.json disagree.
"""
