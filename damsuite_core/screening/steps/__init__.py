"""Chain steps. prepare, storage, breach_direction and hydrograph are ported.

terrain, triage, flood and classify are not. default_steps raises ChainError
for those four unless the caller passes a function.
"""
from damsuite_core.screening.chain import STEPS, ChainError
from damsuite_core.screening.steps import breach_direction, hydrograph, prepare, storage

_PORTED = {
    "prepare": prepare.run,
    "storage": storage.run,
    "breach_direction": breach_direction.run,
    "hydrograph": hydrograph.run,
}


def _unported(name):
    def fn(dam, work, reach):
        raise ChainError("{} is not ported yet; pass your own".format(name))

    return fn


def default_steps(**injected):
    """The full STEPS dict run_chain expects.

    A keyword replaces that step. terrain, triage, flood and classify raise
    until the caller passes one. An unknown name is an error.
    """
    unknown = [name for name in injected if name not in STEPS]
    if unknown:
        raise ChainError("unknown steps: {}".format(", ".join(unknown)))
    steps = {name: _PORTED.get(name, _unported(name)) for name in STEPS}
    for name, fn in injected.items():
        steps[name] = fn
    return steps


__all__ = ["default_steps"]
