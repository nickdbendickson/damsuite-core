"""Process control around the flood driver. numpy and a fake executable only.

Ported from DamSafety_Screening/tests/test_v0111.py sections 2 and 3, and the
engine-list checks in tests/test_gpu_engine.py, at DWR_Plugins 7e7a1cc.
Expected phrases are the plugin's. The Boann run in test_gpu_engine is not
ported: metalflood is not in this package. No QGIS, no GDAL, no LISFLOOD-FP.
"""
import contextlib
import logging
import os
import stat
import sys
import tempfile
import time

import numpy as np

from damsuite_core.screening import runner as rn


def _fake_solver(lines, sleep_s=0.0, code=0):
    d = tempfile.mkdtemp(prefix="nddam_fake_lf_")
    exe = os.path.join(d, "lisflood")
    with open(exe, "w") as f:
        f.write("#!{}\nimport sys, time\n".format(sys.executable))
        f.write("for i in range({}):\n    print('step %d ' % i + 'x' * 100)\n".format(lines))
        f.write("sys.stdout.flush()\ntime.sleep({})\nsys.exit({})\n".format(sleep_s, code))
    os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
    return exe, d


def test_solver_output_does_not_deadlock_a_pipe():
    """A solver writing 2 MB of output finishes (no pipe deadlock)."""
    if os.name == "nt":
        return
    exe, d = _fake_solver(20000)
    seen = []

    def awake(label, log=None):
        seen.append((label, log))
        return contextlib.nullcontext()

    original = rn.keep_awake
    rn.keep_awake = awake
    try:
        t0 = time.time()
        rn.run_lisflood(exe, "run.par", d, timeout_s=60)
        assert time.time() - t0 < 30
        assert os.path.getsize(os.path.join(d, "lisflood.log")) > 1_000_000
        assert seen == [("LISFLOOD-FP", None)]
    finally:
        rn.keep_awake = original


def test_solver_failure_timeout_and_cancel():
    """Solver failure quotes the end of its log; timeout and cancel stop it."""
    if os.name == "nt":
        return
    exe, d = _fake_solver(5, code=3)
    try:
        rn.run_lisflood(exe, "run.par", d, timeout_s=60)
        raise AssertionError("expected a failure")
    except RuntimeError as e:
        assert "solver exit 3" in str(e) and "step 4" in str(e)
    exe, d = _fake_solver(1, sleep_s=30)
    t0 = time.time()
    try:
        rn.run_lisflood(exe, "run.par", d, timeout_s=1)
        raise AssertionError("expected a timeout")
    except TimeoutError:
        assert time.time() - t0 < 10
    t0 = time.time()
    try:
        rn.run_lisflood(exe, "run.par", d, timeout_s=60, cancel=lambda: time.time() - t0 > 1)
        raise AssertionError("expected cancel")
    except rn.Cancelled:
        assert time.time() - t0 < 15


def test_one_dam_error_does_not_end_the_batch():
    """One dam's error does not end the batch (sequential and parallel)."""
    def worker(it):
        if it["dam_id"] == "B":
            raise ZeroDivisionError("boom")
        return {"dam_id": it["dam_id"], "status": "ok"}
    items = [{"dam_id": k} for k in "ABC"]
    for workers in (1, 3):
        done = []
        res = rn.run_batch(items, worker, workers=workers, on_done=lambda it, r: done.append(r))
        st = {r["dam_id"]: r["status"] for r in res}
        assert st == {"A": "ok", "B": "FAILED", "C": "ok"}, st
        bad = [r for r in res if r["dam_id"] == "B"][0]
        assert "zero in the dam record of dam B" in bad["notes"][0]
        assert len(done) == 3


def test_engines_list_matches_the_plugin():
    assert rn.ENGINES[:4] == ("lisflood-acc", "lisflood-fv1", "builtin", "builtin-reservoir")
    assert rn.ENGINES[4] == "gpu"
    assert rn.deck_engine("gpu") and rn.deck_engine("lisflood-acc") and not rn.deck_engine("builtin")


def test_gpu_without_metalflood_is_a_failed_result_note():
    def load_dem(center, half, cell):
        n = 30
        dem = np.full((n, n), 100.0)
        dem -= np.linspace(0.0, 2.0, n)[:, None]
        gt = (0.0, float(cell), 0.0, n * float(cell), 0.0, -float(cell))
        return dem, gt

    case = {
        "dam_id": "GPU",
        "breach_xy": (150.0, 150.0),
        "flow_az": 180.0,
        "t": np.array([0.0, 60.0, 61.0]),
        "q": np.array([0.0, 5.0, 0.0]),
        "hb_m": 2.0,
        "bb_m": 6.0,
    }
    opts = dict(engine="gpu", cell=10.0, radius_m=150.0, radius_max_m=150.0,
                corridor=False, sim_s=30.0, timeout_s=30, max_attempts=1)
    res = rn.simulate(case, load_dem, opts=opts)
    assert res["status"] == "FAILED", res["notes"]
    assert any("metalflood" in n and "gpu" in n for n in res["notes"]), res["notes"]


def test_suppressed_log_accepts_a_logger_or_a_callable():
    notes = []
    rn._log_suppressed("kept", log=notes.append)
    assert notes == ["kept"]

    class Logger(object):
        def __init__(self):
            self.lines = []

        def warning(self, message):
            self.lines.append(message)

    logger = Logger()
    rn._log_suppressed("warned", log=logger)
    assert logger.lines == ["warned"]

    recorded = []
    log = logging.getLogger("damsuite.screening.runner.test")
    handler = logging.Handler()
    handler.emit = lambda record: recorded.append(record.getMessage())
    log.addHandler(handler)
    log.setLevel(logging.WARNING)
    previous = rn._log_suppressed.logger
    rn._log_suppressed.logger = log
    try:
        rn._log_suppressed("module")
    finally:
        rn._log_suppressed.logger = previous
        log.removeHandler(handler)
    assert recorded == ["module"]
