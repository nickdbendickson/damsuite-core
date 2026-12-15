"""Screening science that imports no QGIS.

The chain-step modules (grid helpers, breach direction and hydrograph,
storage, reservoir, domain, hydro-conditioning, triage, the estimate step)
and the inventory, dugout, county-outline, error and proposed modules are byte-identical
copies of DamSafety_Screening/core. structure_flags, gdalsafe, layout and
midcrest are the same kind of copy from elsewhere in the plugins; SOURCE.json
`paths` names those files. Do not edit them here: change the plugin's copy,
then run tools/sync_screening_science.py so the two stay one copy. The test
tests/test_sci_source.py fails if a file and SOURCE.json disagree.
"""
