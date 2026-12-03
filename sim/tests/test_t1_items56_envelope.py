"""Hermetic tests for scripts/t1-items56-envelope.py's offset requests
(issue #505): no klt, no PDK, no ngspice.

The generator spells none of the offset pick-off inputs itself: the
calibration sweep and the transient stop come from the offset driver
(sim/comparator-decision/offset.py), and the pick-off time both `.meas` cards
interpolate at is the one definition the driver's own waveform reader samples
(nearest sample) -- `offset.pickoff_time_ns()`. The tests change the driver
inputs in memory and follow the requests, and lock the committed requests'
bytes at today's settings.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_spec = importlib.util.spec_from_file_location(
    "t1_items56_envelope", REPO_ROOT / "scripts" / "t1-items56-envelope.py")
env = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(env)

CALIB = "offset-calib-request.json"
NOMINAL = ("offset-mc-tt_mm-request.json", "offset-mc-ss_mm-request.json")
CONTROL = ("offset-ctl-tt_mm-request.json", "offset-ctl-ss_mm-request.json",
           "offset-det-tt_mm-request.json")


def _timing(request_text: str) -> tuple[str, str]:
    """`(analysis.args, the .meas card)` of one offset request."""
    doc = json.loads(request_text)
    return doc["analysis"]["args"], doc["measurements"][0]["spice"]


def _deck_csv(path: Path) -> Path:
    """A `wrdata v(OUTP) v(OUTN)` file with one sample per 100 ps around
    the pick-off window: v(OUTP)-v(OUTN) is 1, 2, 3 V at 5.5, 5.6, 5.7 ns."""
    path.write_text("".join(
        f"{t:.12g} {v:.12g} {t:.12g} 0\n"
        for t, v in [(0.0, 0.0), (5.5e-9, 1.0), (5.6e-9, 2.0), (5.7e-9, 3.0)]))
    return path


class Tests(unittest.TestCase):
    def test_committed_requests_regenerate_byte_for_byte(self):
        files = env._emit_requests(env._recorded_gain(env.KLT_T1_DIR))
        for rel, text in files.items():
            with self.subTest(rel=rel):
                self.assertEqual((env.KLT_T1_DIR / rel).read_text(), text)

    def test_requests_follow_the_driver_inputs(self):
        # The issue's scenario: the driver's sweep, transient stop and
        # pick-off delay move in memory. Every offset request moves with
        # them, the sweep spelled as floats the way the committed request
        # spells it.
        with unittest.mock.patch.object(env.offset, "VINDIFF_GAIN_CAL_MV", [1, 2, 4, 8]), \
             unittest.mock.patch.object(env.offset, "PICKOFF_TSTOP_NS", 6.5), \
             unittest.mock.patch.object(env.offset, "PICKOFF_NS", 0.5):
            requests = env._emit_requests(50.0)
            calib = json.loads(requests[CALIB])
            self.assertEqual(calib["corners"]["params"]["vind_diff_mv"],
                             [1.0, 2.0, 4.0, 8.0])
            for rel in (CALIB, *NOMINAL, *CONTROL):
                with self.subTest(rel=rel):
                    args, card = _timing(requests[rel])
                    self.assertEqual(args, "0.002n 6.5n")
                    self.assertTrue(card.endswith(" AT=5.6n"), card)

    def test_reader_samples_at_the_shared_pick_off_time(self):
        # The driver's own reader keeps its nearest-sample method and reads
        # the same definition the cards interpolate at: with the delay at
        # 0.65 ns the nearest sample to 5.75 ns is the one at 5.7 ns; at
        # 0.5 ns it is the one at 5.6 ns.
        with tempfile.TemporaryDirectory() as d:
            csv_path = _deck_csv(Path(d) / "deck.csv")
            self.assertEqual(env.offset._pickoff_value(csv_path), 3.0)
            with unittest.mock.patch.object(env.offset, "PICKOFF_NS", 0.5):
                self.assertEqual(env.offset._pickoff_value(csv_path), 2.0)

    def test_gain_fit_requires_the_configured_sweep_in_any_order(self):
        with tempfile.TemporaryDirectory() as d, \
             unittest.mock.patch.object(env, "KLT_T1_DIR", Path(d)), \
             unittest.mock.patch.object(env.offset, "VINDIFF_GAIN_CAL_MV", [1, 2, 5]):
            report_path = Path(d) / "report.json"
            write_args = ["--write", "--update", "--calib-report", str(report_path)]

            def write_report(points):
                report_path.write_text(json.dumps({"corners": [
                    {"params": {"vind_diff_mv": x},
                     "measurements": [{"name": "pkdiff_mv", "value": y}]}
                    for x, y in points
                ]}))

            points = [(5, 31), (1, 5), (2, 10)]
            write_report(points)
            self.assertEqual(env.main(write_args), 0)
            self.assertEqual(env._recorded_gain(Path(d)), 6.0)

            for stale in (
                points + [(10, 60)],
                [(1, 5), (2, 10), (10, 60)],
                [(1, 5), (2, 10), (2, 10)],
            ):
                with self.subTest(stale=stale):
                    write_report(stale)
                    with self.assertRaisesRegex(SystemExit, "configured sweep"):
                        env.main(write_args)


if __name__ == "__main__":
    unittest.main()
