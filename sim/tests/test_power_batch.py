"""Hermetic tests for sim/comparator-decision/power-batch.sh (issue #583).

Command scheduling only, no ngspice: the batch runs from a temporary source
root whose sim/comparator-decision/run.py is a stub that appends its argv to
a log and exits 1 for one injected point. Under test is which `run.py power`
invocations the script dispatches, in which order, that a failed point does
not stop the batch, and that an unreadable shared grading grid dispatches
nothing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXPERIMENT_DIR = REPO_ROOT / "sim" / "comparator-decision"
BATCH = EXPERIMENT_DIR / "power-batch.sh"

# The DR-015 batch: the seven graded PVT pairs at the 1.98 V peak on both
# DUTs (extracted first), then the extracted DUT at tt/27 C at the other two
# graded supplies.
GRADED = [("tt", "27"), ("ss", "-40"), ("ff", "125"),
          ("sf", "-40"), ("sf", "125"), ("fs", "-40"), ("fs", "125")]
SIXTEEN_POINTS = (
    [(dut, corner, temp, "1.98") for dut in ("extracted", "schematic")
     for corner, temp in GRADED]
    + [("extracted", "tt", "27", "1.8"), ("extracted", "tt", "27", "1.62")]
)

# A grid unlike the committed one in both content and length, so a dispatch
# list that follows it proves the batch reads the shared list.
FOREIGN_GRID = [("tt", "27"), ("ff", "27.03125"), ("ss", "-0.0000001")]

STUB_RUN_PY = """\
import os
import sys

call = " ".join(sys.argv[1:])
with open(os.environ["POWER_BATCH_CALLS"], "a") as log:
    log.write(call + "\\n")
sys.exit(1 if call == os.environ.get("POWER_BATCH_FAIL_AT") else 0)
"""


def point_call(dut: str, corner: str, temp: str, vdd: str) -> str:
    return f"power --record --dut {dut} --corner {corner} --temp {temp} --vdd {vdd}"


def batch_calls(grid: list[tuple[str, str]]) -> list[str]:
    """The dispatch list a grid implies: both DUTs over it at 1.98 V, then
    the two extra extracted tt/27 C supply points."""
    return (
        [point_call(dut, corner, temp, "1.98")
         for dut in ("extracted", "schematic") for corner, temp in grid]
        + [point_call("extracted", "tt", "27", "1.8"),
           point_call("extracted", "tt", "27", "1.62")]
    )


class PowerBatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.exp = self.root / "sim" / "comparator-decision"
        self.exp.mkdir(parents=True)
        (self.exp / "run.py").write_text(STUB_RUN_PY)
        self.calls = self.root / "power-batch.calls"

    def install_committed_shared(self):
        shutil.copy(EXPERIMENT_DIR / "_shared.py", self.exp / "_shared.py")
        (self.root / "sim" / "harness").symlink_to(
            REPO_ROOT / "sim" / "harness", target_is_directory=True)

    def run_batch(self, fail_at: str = "") -> subprocess.CompletedProcess:
        env = dict(os.environ, POWER_BATCH_CALLS=str(self.calls),
                   POWER_BATCH_FAIL_AT=fail_at)
        return subprocess.run(["bash", str(BATCH)], cwd=self.root, env=env, check=False,
                              stdin=subprocess.DEVNULL, capture_output=True,
                              text=True)

    def dispatched(self) -> list[str]:
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_dispatches_the_documented_sixteen_points_in_order(self):
        self.install_committed_shared()
        proc = self.run_batch()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.dispatched(), [point_call(*p) for p in SIXTEEN_POINTS])

    def test_grid_is_read_from_the_shared_list(self):
        pairs = ", ".join(f'("{c}", {float(t)})' for c, t in FOREIGN_GRID)
        (self.exp / "_shared.py").write_text(f"GRADED_CORNERS = ({pairs},)\n")
        proc = self.run_batch()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.dispatched(), batch_calls(FOREIGN_GRID))

    def test_a_failed_point_does_not_stop_the_batch(self):
        self.install_committed_shared()
        proc = self.run_batch(fail_at=point_call("extracted", "ss", "-40", "1.98"))
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(self.dispatched(), [point_call(*p) for p in SIXTEEN_POINTS])

    def test_unreadable_grid_dispatches_no_point(self):
        for label, source in (
            ("module missing", None),
            ("attribute missing", "X = 1\n"),
            ("grid empty", "GRADED_CORNERS = ()\n"),
            ("malformed later pair", 'GRADED_CORNERS = (("tt", 27), ("ss",))\n'),
        ):
            with self.subTest(label):
                shared = self.exp / "_shared.py"
                shared.unlink(missing_ok=True)
                self.calls.unlink(missing_ok=True)
                if source is not None:
                    shared.write_text(source)
                proc = self.run_batch()
                self.assertEqual(self.dispatched(), [], proc.stdout)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("GRADED_CORNERS", proc.stderr)


if __name__ == "__main__":
    unittest.main()
