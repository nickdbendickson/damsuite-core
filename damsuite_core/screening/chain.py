"""The screening chain's contract. No science yet.

STEPS is the order Step 2 will implement. run_chain refuses to run until
the functions exist, so a caller cannot silently skip a step.
"""

STEPS = (
    "prepare",
    "terrain",
    "storage",
    "breach_direction",
    "hydrograph",
    "triage",
    "flood",
    "classify",
)


def run_chain(dam, work, max_extent_mi, resume=True):
    """Run the chain. Not implemented.

    max_extent_mi is the reach limit. It is a required argument so a caller
    cannot inherit a hard-coded mile. resume is true only when each finished
    step's inputs still match. That check is part of Step 2, not this stub.
    """
    raise NotImplementedError(
        "damsuite_core.screening has no chain yet (core {}); "
        "see PLAN.md step 2".format(_version())
    )


def _version():
    from damsuite_core import __version__
    return __version__
