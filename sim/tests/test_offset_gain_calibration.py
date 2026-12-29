"""Unit tests for sim/comparator-decision/offset-gain-calibration.py (issue
#504): the zero-overdrive gain recomputed from the archived extracted
`offset` records must reproduce the records' own through-origin fit, the
three `ff_mm` figures the issue quotes, and the chi-squared sampling
interval; the property the referral rests on (a constant shift leaves the
stdev alone, the gain scales it by the inverse ratio) must hold on
synthetic draws; and every figure the archived characterization report's row 1 gain
section prints must be the script's own output, with the summary row naming
the decision record that awaits ratification.

Hermetic: committed records and report only; no ngspice, no PDK."""

from __future__ import annotations

import importlib.util
import json
import math
import re
import statistics
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SIM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SIM_DIR.parent
_MODULE_PATH = SIM_DIR / "comparator-decision" / "offset-gain-calibration.py"
_ARCHIVED_REPORT = SIM_DIR / "characterization-report-klt-0.8.0.md"
_LIVE_REPORT = SIM_DIR / "characterization-report.md"
_DECISION_RECORDS = REPO_ROOT / "spec" / "decision-records"

#: The issue's quoted `ff_mm` figures, recomputed by the Curator and the
#: Champion from record 20261122-123620-a22c816 (to 3 decimals there).
ISSUE_FF_MM = {
    "to": (39.1475, 7.5607),
    "zero": (36.4302, 8.1246),
    "free": (35.3143, 8.3813),
}


def _load_module():
    # The hyphenated directory name is not importable as a package (the
    # same reason run.py is loaded by path); load the analysis the same way
    # test_requalify_plan.py loads its check. Registered in sys.modules
    # first: the module's dataclasses carry `from __future__ import
    # annotations` string annotations, which dataclasses resolves through
    # sys.modules[cls.__module__].
    spec = importlib.util.spec_from_file_location("offset_gain_calibration", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _synthetic_record(mod, pickoffs, cal, y0, n=16):
    """An OffsetRecord built the way offset.py would have written it: draws
    referred through the through-origin gain of `cal`, control mean y0."""
    gain = mod.through_origin_gain(cal)
    return mod.OffsetRecord(
        record_id="synthetic", corner="tt_mm", n=n, gain_recorded=gain,
        cal_points=tuple(cal),
        mean_v=statistics.fmean(pickoffs) / gain,
        stdev_v=statistics.pstdev(pickoffs) / gain,
        min_v=min(pickoffs) / gain, max_v=max(pickoffs) / gain,
        negctrl_mean_mv=y0 / gain * 1000.0, negctrl_stdev_mv=0.0,
        negctrl_mean_hw_mv=0.0,
    )


class TestGainFits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()
        cls.results = cls.mod.analyze_all()
        cls.by_corner = {r.record.corner: r for r in cls.results}

    def test_all_five_extracted_corners_are_analyzed(self):
        self.assertEqual(
            [r.record.corner for r in self.results],
            ["tt_mm", "ss_mm", "ff_mm", "sf_mm", "fs_mm"],
        )
        for r in self.results:
            self.assertEqual(r.record.n, 16)
            self.assertEqual(r.record.negctrl_stdev_mv, 0.0)

    def test_through_origin_reproduces_each_records_printed_gain(self):
        # To the record's own four-decimal print.
        for r in self.results:
            self.assertEqual(f"{r.gains['to']:.4f}", f"{r.record.gain_recorded:.4f}")

    def test_ff_mm_reproduces_the_issue_figures(self):
        r = self.by_corner["ff_mm"]
        for key, (gain, three_sigma) in ISSUE_FF_MM.items():
            self.assertAlmostEqual(r.gains[key], gain, delta=5e-5, msg=key)
            self.assertAlmostEqual(r.three_sigma_mv[key], three_sigma, delta=5e-5, msg=key)

    def test_gain_ordering_and_bias_direction_at_every_corner(self):
        # The record's zero-intercept fit sits above the zero-overdrive
        # secant, which sits above the +1..+10 mV average slope.
        for r in self.results:
            self.assertGreater(r.gains["to"], r.gains["zero"], r.record.corner)
            self.assertGreater(r.gains["zero"], r.gains["free"], r.record.corner)
            bias = r.gains["to"] / r.gains["zero"] - 1.0
            self.assertTrue(0.07 < bias < 0.09, (r.record.corner, bias))

    def test_through_origin_gain_exceeds_every_secant_on_the_range(self):
        for r in self.results:
            for secant in r.consecutive_secants:
                self.assertGreater(r.gains["to"], secant, r.record.corner)

    def test_consecutive_measured_secants_decrease(self):
        for r in self.results:
            sec = r.consecutive_secants
            self.assertEqual(len(sec), 4)
            self.assertTrue(all(a > b for a, b in zip(sec, sec[1:])),
                            (r.record.corner, sec))

    def test_intercept_leak_explains_the_through_origin_bias(self):
        # G_to through the raw points equals G_to through the de-intercepted
        # points plus y0 * sum(x) / sum(x^2): the fit absorbs the layout
        # term into its slope.
        for r in self.results:
            deintercepted = [(x, y - r.y0_v) for x, y in r.record.cal_points]
            leak = self.mod.through_origin_gain(deintercepted) + r.intercept_leak_v_per_v
            self.assertAlmostEqual(leak, r.gains["to"], delta=1e-9)

    def test_quadratic_tangent_changes_two_secant_stretch_classifications(self):
        expected = {"ss_mm": (8.0031, 7.9964), "fs_mm": (8.0020, 7.9948)}
        for corner, (secant, tangent) in expected.items():
            with self.subTest(corner=corner):
                result = self.by_corner[corner].three_sigma_mv
                self.assertAlmostEqual(result["zero"], secant, delta=5e-5)
                self.assertAlmostEqual(result["quadratic"], tangent, delta=5e-5)
        flips = {r.record.corner for r in self.results
                 if r.three_sigma_mv["quadratic"] <= self.mod.STRETCH_MV < r.three_sigma_mv["zero"]}
        self.assertEqual(flips, set(expected))

    def test_no_single_line_fits_the_five_points(self):
        # The report quotes ff_mm's residuals at 0, 1, 2, 5, 10 mV; they are
        # millivolts against a 0.002 mV print rounding, so the candidate
        # gains are points on one curve, not estimates of one number.
        ff = self.by_corner["ff_mm"]
        quoted_ff = (-1.31, -0.31, 0.59, 2.24, -1.21)
        self.assertEqual(len(ff.line_residuals_mv), len(quoted_ff))
        for got, quoted in zip(ff.line_residuals_mv, quoted_ff):
            self.assertAlmostEqual(got, quoted, delta=0.005)
        for r in self.results:
            self.assertGreater(max(abs(v) for v in r.line_residuals_mv), 0.5)

    def test_every_archived_offset_lies_within_6mv_of_zero_input(self):
        for r in self.results:
            lo, hi = r.offset_range_mv
            self.assertGreater(lo, -6.0, r.record.corner)
            self.assertLess(hi, 6.0, r.record.corner)
            self.assertLess(lo, r.random_mean_mv - 3.0 * r.random_mean_se_mv)
            self.assertGreater(hi, r.random_mean_mv + 3.0 * r.random_mean_se_mv)

    def test_secant_falls_about_5_percent_from_zero_to_the_5_10mv_interval(self):
        for r in self.results:
            self.assertTrue(-0.009 < r.secants_from_zero[5.0] / r.gains["zero"] - 1.0 < -0.005,
                            r.record.corner)
            self.assertTrue(0.03 < r.consecutive_secants[0] / r.consecutive_secants[3] - 1.0 < 0.05,
                            r.record.corner)

    def test_constant_shift_preserves_stdev_and_gain_scales_it(self):
        # Property the whole referral rests on, on synthetic draws.
        draws = [0.010, -0.004, 0.021, 0.003, -0.017, 0.008, 0.002, -0.011,
                 0.015, -0.006, 0.004, 0.012, -0.002, 0.007, -0.013, 0.005]
        shifted = [p + 0.0255 for p in draws]
        self.assertEqual(statistics.pstdev(shifted), statistics.pstdev(draws))
        self.assertAlmostEqual(statistics.pstdev([p - 0.0255 for p in shifted]),
                               statistics.pstdev(draws))
        g1, g2 = 36.4302, 39.1475
        self.assertAlmostEqual(statistics.pstdev([p / g1 for p in draws])
                               / statistics.pstdev([p / g2 for p in draws]), g2 / g1)
        # ... and through the analysis itself: 3 sigma under any two gains
        # stands in the inverse ratio of the gains.
        cal = [(1.0, 0.0619348), (2.0, 0.0982731), (5.0, 0.206232), (10.0, 0.379953)]
        rec = _synthetic_record(self.mod, shifted, cal, y0=0.0255)
        a = self.mod.analyze(rec)
        for k in ("zero", "free"):
            self.assertAlmostEqual(a.three_sigma_mv[k] / a.three_sigma_mv["to"],
                                   a.gains["to"] / a.gains[k])
        self.assertAlmostEqual(a.stdev_out_v * 1000.0, statistics.pstdev(shifted) * 1000.0)
        referred = [(v - a.y0_v) * 1000.0 / a.gains["zero"] for v in shifted]
        self.assertEqual(len(referred), rec.n)
        self.assertAlmostEqual(a.random_mean_se_mv, statistics.stdev(referred) / math.sqrt(rec.n))

    def test_synthetic_record_recovers_the_gain_it_was_built_with(self):
        cal = [(1.0, 0.0600), (2.0, 0.0950), (5.0, 0.2000), (10.0, 0.3700)]
        rec = _synthetic_record(self.mod, [0.01] * 16, cal, y0=0.0250)
        a = self.mod.analyze(rec)
        self.assertAlmostEqual(a.gains["zero"], 35.0)
        self.assertAlmostEqual(a.y0_v * 1000.0, 25.0)


class TestChiSquaredInterval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()

    def test_ppf_matches_textbook_quantiles(self):
        for p, k, ref in (
            (0.975, 15, 27.4884), (0.025, 15, 6.26214), (0.95, 15, 24.9958),
            (0.05, 15, 7.26094), (0.95, 10, 18.30704), (0.95, 1, 3.84146),
            (0.99, 30, 50.892),
        ):
            self.assertAlmostEqual(self.mod.chi2_ppf(p, k), ref, delta=2e-4, msg=(p, k))

    def test_cdf_and_ppf_are_inverses(self):
        for k in (1, 5, 15, 199):
            for p in (0.01, 0.5, 0.9, 0.975):
                self.assertAlmostEqual(self.mod.chi2_cdf(self.mod.chi2_ppf(p, k), k), p, places=10)

    def test_n16_interval_factors(self):
        f = self.mod.sigma_interval_factors(16)
        self.assertAlmostEqual(f["lower"], 0.7629, delta=5e-5)
        self.assertAlmostEqual(f["upper"], 1.5984, delta=5e-5)
        self.assertAlmostEqual(f["upper_onesided"], 1.4844, delta=5e-5)

    def test_exact_interval_is_wider_than_the_records_wald_convention(self):
        # offset.py's N>=100 Wald band s*(1 +/- 1.96/sqrt(2(N-1))) would
        # understate the N=16 uncertainty by about a sixth on each side; the
        # exact pivot reduces to it only in the large-N limit.
        f = self.mod.sigma_interval_factors(16)
        wald = 1.96 / math.sqrt(2 * 15)
        self.assertGreater(f["lower"], 1 - wald)
        self.assertGreater(f["upper"], 1 + wald)
        self.assertLess(f["lower"] - (1 - wald), 0.15)
        big = self.mod.sigma_interval_factors(100000)
        wald_big = 1.96 / math.sqrt(2 * 99999)
        self.assertAlmostEqual(big["lower"], 1 - wald_big, delta=1e-4)
        self.assertAlmostEqual(big["upper"], 1 + wald_big, delta=1e-4)

    def test_stretch_test_uses_the_upper_chi_squared_tail(self):
        # With 3 draws the pivot has 2 degrees of freedom and survival exp(-x/2).
        for ratio in (0.0, 0.5, 1.5, 6.0):
            p = self.mod.upper_tail_p_value(ratio, 1.0, 3)
            self.assertTrue(math.isclose(p, math.exp(-1.5 * ratio ** 2), rel_tol=1e-12))


class TestCommittedRecordConclusions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()
        cls.results = cls.mod.analyze_all()

    def test_stretch_point_estimate_changes_side_with_the_gain(self):
        for r in self.results:
            self.assertLess(r.three_sigma_mv["to"], self.mod.STRETCH_MV, r.record.corner)
            self.assertGreater(r.three_sigma_mv["zero"], self.mod.STRETCH_MV, r.record.corner)
            self.assertGreater(r.three_sigma_mv["free"], self.mod.STRETCH_MV, r.record.corner)

    def test_zero_overdrive_exceedance_is_resolved_at_archive_rounding(self):
        # The smallest exceedances (ss_mm, fs_mm) clear the stretch by more
        # than the control mean's four-decimal print can move the figure.
        for r in self.results:
            margin = r.three_sigma_mv["zero"] - self.mod.STRETCH_MV
            self.assertGreater(margin, 4.0 * r.three_sigma_hw_mv, r.record.corner)
            self.assertLess(margin, 0.02 * self.mod.STRETCH_MV, r.record.corner)

    def test_interval_crosses_the_stretch_at_every_corner_under_every_gain(self):
        for r in self.results:
            for key, _ in self.mod.GAIN_KEYS:
                lo, hi = r.interval(key)
                self.assertLess(lo, self.mod.STRETCH_MV, (r.record.corner, key))
                self.assertGreater(hi, self.mod.STRETCH_MV, (r.record.corner, key))

    def test_target_clears_on_the_interval_at_every_corner_under_every_gain(self):
        for r in self.results:
            for key, _ in self.mod.GAIN_KEYS:
                _, hi = r.interval(key)
                self.assertLess(hi, self.mod.TARGET_MV, (r.record.corner, key))
                self.assertLess(r.upper_onesided(key), self.mod.TARGET_MV)
        worst = max(hi for r in self.results
                    for _, hi in (r.interval(k) for k, _ in self.mod.GAIN_KEYS))
        self.assertGreater(self.mod.TARGET_MV / worst, 1.11)

    def test_reported_stretch_p_values_by_gain(self):
        corners = json.loads(self.mod.to_json(self.results, []))["corners"]
        expected = {"tt_mm": 0.3651, "ss_mm": 0.3812, "ff_mm": 0.3495,
                    "sf_mm": 0.3495, "fs_mm": 0.3815}
        for corner in corners:
            p = corner["p_value_three_sigma_over_stretch"]
            self.assertEqual(set(p), {k for k, _ in self.mod.GAIN_KEYS})
            self.assertAlmostEqual(p["zero"], expected[corner["corner"]], delta=5e-5)
            self.assertTrue(0.50 < p["to"] < 0.56)

    def test_worst_cell_under_the_zero_overdrive_gain_is_ff_mm(self):
        worst = max(self.results, key=lambda r: r.three_sigma_mv["zero"])
        self.assertEqual(worst.record.corner, "ff_mm")
        self.assertAlmostEqual(worst.three_sigma_mv["zero"], 8.1246, delta=5e-5)

    def test_random_offset_mean_is_consistent_with_zero_once_the_endpoint_is_removed(self):
        for r in self.results:
            self.assertLess(abs(r.random_mean_mv), 1.0 * r.random_mean_se_mv, r.record.corner)


class TestSchematicCompanion(unittest.TestCase):
    """The schematic N=16 comparison in §1 uses each corner's own secant."""

    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()
        cls.extracted = cls.mod.analyze_all()
        cls.schematic = [cls.mod.analyze(cls.mod.load_record(rid))
                         for _, rid in cls.mod.SCHEMATIC_N16_RECORDS]

    def test_schematic_endpoint_is_exactly_zero_so_g0_is_the_origin_secant(self):
        for r in self.schematic:
            self.assertEqual(r.y0_v, 0.0)
            self.assertEqual(r.gains["zero"], r.secants_from_zero[1.0])

    def test_curvature_runs_both_ways(self):
        sec = {r.record.corner: r.consecutive_secants for r in self.schematic}
        self.assertGreater(sec["ff_mm"][3], sec["ff_mm"][0])
        self.assertGreater(sec["sf_mm"][3], sec["sf_mm"][0])
        for corner in ("tt_mm", "ss_mm", "fs_mm"):
            self.assertLess(sec[corner][3], sec[corner][0])

    def test_schematic_figures_stay_inside_both_bounds_at_either_gain(self):
        for r in self.schematic:
            self.assertLess(r.three_sigma_mv["to"], self.mod.STRETCH_MV, r.record.corner)
            self.assertLess(r.three_sigma_mv["zero"], self.mod.STRETCH_MV, r.record.corner)
        zeros = [r.three_sigma_mv["zero"] for r in self.schematic]
        self.assertAlmostEqual(min(zeros), 6.5433, delta=5e-5)
        self.assertAlmostEqual(max(zeros), 6.7008, delta=5e-5)

    def test_post_layout_ratio_is_uniform_at_g0_and_corner_dependent_at_gto(self):
        post = {r.record.corner: r for r in self.extracted}
        at_zero = [post[r.record.corner].three_sigma_mv["zero"] / r.three_sigma_mv["zero"]
                   for r in self.schematic]
        at_to = [post[r.record.corner].three_sigma_mv["to"] / r.three_sigma_mv["to"]
                 for r in self.schematic]
        self.assertTrue(all(1.199 < x < 1.233 for x in at_zero), at_zero)
        self.assertAlmostEqual(min(at_to), 1.028, delta=5e-4)
        self.assertAlmostEqual(max(at_to), 1.232, delta=5e-4)


def _load_offset():
    experiment = str(_MODULE_PATH.parent)
    for path in (experiment, str(SIM_DIR)):
        if path not in sys.path:
            sys.path.insert(0, path)
    import offset
    return offset


class TestNewFormatRecord(unittest.TestCase):
    """Issue #515: what `offset.py` writes, read back by this script. The
    fixture has a nonzero control and asymmetric +/-1 mV points, so fitting
    the -1 mV point or taking f(0) = 0 changes every asserted figure."""

    F0 = 0.0250
    F_PLUS = 0.0612345678
    F_MINUS = -0.0150
    # Rounding the +10 mV pick-off to six digits changes the four-decimal fit.
    CAL = [(1, F_PLUS), (2, 0.0950), (5, 0.2000), (10, 0.3700004)]
    DRAWS = [0.010, -0.004, 0.021, 0.003, -0.017, 0.008, 0.002, -0.011,
             0.015, -0.006, 0.004, 0.012, -0.002, 0.007, -0.013, 0.005]

    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()
        cls.offset = _load_offset()
        cls.result = cls._run(cls.F0, cls.F_MINUS, cls.CAL)
        cls.legacy = cls.result.gain_v_per_v
        cls.g0 = (cls.F_PLUS - cls.F0) * 1000.0
        cls.text = cls._write(cls.result)

    @classmethod
    def _run(cls, f0, f_minus, cal):
        """Feed synthetic ngspice samples through the production fit and referral."""
        pickoffs = {f"gaincal_{x}mV": y for x, y in cal}
        pickoffs["gaincal_neg1mV"] = f_minus
        for i, draw in enumerate(cls.DRAWS):
            pickoffs[f"draw_{i}"] = draw
            pickoffs[f"negctrl_{i}"] = f0

        def simulate(_deck, scratch, name):
            target = cls.offset.pickoff_time_ns() * 1e-9
            (scratch / f"{name}.csv").write_text(f"{target} {pickoffs[name]} {target} 0\n")
            return "fixture log"

        info = SimpleNamespace(ngspice_lib="fixture.lib")
        with (
            patch.object(cls.offset.pdk, "resolve_or_raise", return_value=info),
            patch.object(cls.offset, "simulation_versions", return_value=("fixture", "fixture")),
            patch.object(cls.offset._shared, "_run", simulate),
        ):
            return cls.offset.run_offset_mc(n=len(cls.DRAWS), quiet=True)

    @classmethod
    def _write(cls, result):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cls.offset._shared, "EXPERIMENT_DIR", Path(tmp)),
            patch.object(cls.offset._shared, "simulation_versions",
                         return_value=("fixture", "fixture")),
        ):
            return cls.offset.write_offset_evidence(result).read_text()

    def test_calibration_table_holds_only_the_fitted_points(self):
        rec = self.mod.parse_record(self.text)
        self.assertEqual(rec.cal_points, tuple(self.CAL))
        # Including the asymmetric mirror in run_offset_mc would give 37.9102.
        self.assertEqual(f"{self.result.gain_v_per_v:.4f}", "38.0865")

    def test_reader_reproduces_legacy_gain_and_g0(self):
        rec = self.mod.parse_record(self.text)
        self.assertEqual(rec.zero_input_v, self.F0)
        a = self.mod.analyze(rec)
        self.assertEqual(f"{a.gains['to']:.4f}", f"{self.legacy:.4f}")
        self.assertEqual(f"{rec.gain_recorded:.4f}", f"{self.legacy:.4f}")
        self.assertAlmostEqual(a.gains["zero"], self.g0, delta=1e-8)
        self.assertEqual(f"{rec.gain_zero_recorded:.4f}", f"{self.g0:.4f}")
        self.assertEqual(a.three_sigma_hw_mv, 0.0)

    def test_record_prints_signed_secants_and_states_their_difference(self):
        left = (self.F0 - self.F_MINUS) * 1000.0
        rel = 100.0 * (left - self.g0) / self.g0
        self.assertIn(f"| {left:+.4f} | {self.g0:+.4f} | {rel:+.4f} |", self.text)
        self.assertIn("100 * (left - right) / right", self.text)
        self.assertIn("The two secants differ", self.text)
        self.assertIn("f(-1 mV)", self.text)
        same = self._write(self._run(self.F0, 2 * self.F0 - self.F_PLUS, self.CAL))
        self.assertIn("agree to the printed four decimals", same)
        self.assertNotIn("The two secants differ", same)

    def test_record_gives_three_sigma_and_exact_interval_under_both_gains(self):
        sp = statistics.pstdev(self.DRAWS)
        f = self.mod.sigma_interval_factors(16)
        for label, g in (("legacy zero-intercept fit", self.legacy), ("G_0", self.g0)):
            s3 = 3.0 * sp * 1000.0 / g
            self.assertIn(
                f"| {label} | {g:.4f} | {s3:.4f} | "
                f"[{s3 * f['lower']:.4f}, {s3 * f['upper']:.4f}] |", self.text)

    def test_negative_zero_input_endpoint_parses(self):
        rec = self.mod.parse_record(self._write(self._run(-0.0250, -0.0600, self.CAL)))
        self.assertLess(rec.negctrl_mean_mv, 0.0)
        self.assertAlmostEqual(self.mod.analyze(rec).gains["zero"],
                               (self.F_PLUS + 0.0250) * 1000.0, delta=1e-8)

    def test_reader_rejects_inconsistent_plus_one_pickoffs(self):
        # This change leaves the four-decimal legacy fit unchanged.
        record = self.text.replace("| 1.00 | 0.0612345678 |", "| 1.00 | 0.0612355678 |")
        with self.assertRaisesRegex(ValueError, r"\+1 mV.*disagree"):
            self.mod.analyze(self.mod.parse_record(record))

    def test_reader_rejects_an_error_in_the_last_displayed_gain_digit(self):
        for printed, corrupted in (("36.2346", "36.2347"), ("38.0865", "38.0864")):
            with self.subTest(printed=printed):
                record = self.text.replace(f"{printed} V/V", f"{corrupted} V/V")
                with self.assertRaisesRegex(ValueError, "does not reproduce"):
                    self.mod.analyze(self.mod.parse_record(record))

    def test_negative_gains_preserve_signed_offsets_and_positive_spreads(self):
        for polarity, f0 in ((1, 0.070), (-1, -0.070), (-1, -self.F0)):
            with self.subTest(polarity=polarity, f0=f0):
                cal = [(x, polarity * y) for x, y in self.CAL]
                result = self._run(f0, polarity * self.F_MINUS, cal)
                text = self._write(result)
                a = self.mod.analyze(self.mod.parse_record(text))
                g0 = (polarity * self.F_PLUS - f0) * 1000.0
                self.assertAlmostEqual(a.gains["zero"], g0)
                self.assertAlmostEqual(a.gains["to"], polarity * self.legacy)
                self.assertAlmostEqual(a.stdev_out_v, statistics.pstdev(self.DRAWS))
                referred = [(draw - f0) / g0 * 1000.0 for draw in self.DRAWS]
                for actual, expected in zip(a.offset_range_mv, (min(referred), max(referred))):
                    self.assertAlmostEqual(actual, expected, delta=0.001)  # printed extrema
                self.assertAlmostEqual(a.random_mean_mv, statistics.mean(referred), delta=0.001)
                expected_se = statistics.stdev(referred) / math.sqrt(a.record.n)
                self.assertAlmostEqual(a.random_mean_se_mv, expected_se)
                for key, label in (("zero", "G_0"), ("to", "legacy zero-intercept fit")):
                    spread = 3 * statistics.pstdev(self.DRAWS) * 1000 / abs(a.gains[key])
                    self.assertAlmostEqual(a.three_sigma_mv[key], spread)
                    lo, hi = a.interval(key)
                    self.assertLess(lo, hi)
                    self.assertIn(f"| {label} | {a.gains[key]:.4f} | {spread:.4f} | "
                                  f"[{lo:.4f}, {hi:.4f}] |", text)

    def test_equal_endpoints_identify_undefined_zero_gain_referral(self):
        result = self._run(self.F_PLUS, self.F_MINUS, self.CAL)
        text = self._write(result)
        self.assertIn("| G_0 | 0.0000 | undefined (zero gain) | undefined (zero gain) |", text)
        with self.assertRaisesRegex(ValueError, "G_0 is zero"):
            self.mod.analyze(self.mod.parse_record(text))

    def test_small_nonzero_gain_survives_endpoint_round_trip(self):
        f0 = math.nextafter(self.F_PLUS, 0.0)
        result = self._run(f0, self.F_MINUS, self.CAL)
        rec = self.mod.parse_record(self._write(result))
        self.assertEqual(rec.gain_zero_recorded, 0.0)  # printed to four decimals
        self.assertEqual(rec.zero_input_v, f0)
        self.assertEqual(self.mod.analyze(rec).gains["zero"], (self.F_PLUS - f0) * 1000.0)

    def test_zero_legacy_gain_diagnosed_before_referring_draws(self):
        with self.assertRaisesRegex(ValueError, "zero-intercept gain is zero"):
            self._run(self.F0, self.F_MINUS, [(x, 0.0) for x, _ in self.CAL])


class TestReportAgreement(unittest.TestCase):
    """Keep the gain analysis tied to the layout that supplied its records."""

    @classmethod
    def setUpClass(cls):
        cls.mod = _load_module()
        cls.results = cls.mod.analyze_all()
        cls.report = _ARCHIVED_REPORT.read_text(encoding="utf-8")

    def _section_1(self):
        start = self.report.index("\n## 1. Offset sigma")
        return self.report[start:self.report.index("\n## 2. Input-referred noise", start)]

    def test_gain_tables_in_the_report_are_the_script_output(self):
        section = self._section_1()
        schematic = [self.mod.analyze(self.mod.load_record(rid))
                     for _, rid in self.mod.SCHEMATIC_N16_RECORDS]
        tables = (
            (self.mod.GAINS_TABLE_HEAD, self.mod.gains_table_rows(self.results)),
            (self.mod.INTERVALS_TABLE_HEAD, self.mod.intervals_table_rows(self.results)),
            (self.mod.ENDPOINT_TABLE_HEAD, self.mod.endpoint_table_rows(self.results)),
            (self.mod.SCHEMATIC_TABLE_HEAD, self.mod.schematic_table_rows(schematic, self.results)),
        )
        for header, rows in tables:
            self.assertEqual(len(rows), 5)
            self.assertIn("\n".join([header, *rows]), section)

    def test_summary_row_names_the_pending_decision_record(self):
        row = next(line for line in self.report.splitlines()
                   if line.startswith("| 1 | Offset sigma |"))
        records = sorted(_DECISION_RECORDS.glob("DR-*-zero-overdrive-offset-gain.md"))
        self.assertEqual(len(records), 1, records)
        number = records[0].name.split("-")[1]
        self.assertIn(f"DR-{number}", row)
        # The archive records the proposal as it stood for the old layout.
        self.assertIn("PROPOSED", row)
        self.assertIn("awaiting ratification", row)
        live_row = next(line for line in _LIVE_REPORT.read_text().splitlines()
                        if line.startswith("| Offset sigma |"))
        self.assertIn(f"DR-{number}", live_row)
        status = re.search(r"^- \*\*Status\*\*: \**(proposed|ratified|superseded)",
                           records[0].read_text(encoding="utf-8"), re.M).group(1)
        self.assertIn(status, live_row.lower())

    def test_live_report_credits_only_the_schematic_side_of_the_archived_comparison(self):
        live = _LIVE_REPORT.read_text(encoding="utf-8")
        index = live.split("## Evidence index", 1)[1]
        for _, record_id in self.mod.EXTRACTED_N16_RECORDS:
            with self.subTest(record_id=record_id):
                self.assertNotIn(record_id, index)
        for _, record_id in self.mod.SCHEMATIC_N16_RECORDS:
            with self.subTest(record_id=record_id):
                self.assertIn(record_id, index)

        spreads = [self.mod.analyze(self.mod.load_record(rid)).three_sigma_mv["zero"]
                   for _, rid in self.mod.SCHEMATIC_N16_RECORDS]
        self.assertIn(f"{min(spreads):.4f}–{max(spreads):.4f} mV", live)
        self.assertIn(_ARCHIVED_REPORT.name, live)

    def test_summary_row_carries_the_zero_overdrive_worst_cell(self):
        row = next(line for line in self.report.splitlines()
                   if line.startswith("| 1 | Offset sigma |"))
        worst = max(self.results, key=lambda r: r.three_sigma_mv["zero"])
        self.assertIn(f"{worst.three_sigma_mv['zero']:.4f} mV", row)
        self.assertIn(f"{worst.three_sigma_mv['to']:.4f} mV", row)

    def test_sampling_sensitivity_is_not_transferred_to_extracted_g0(self):
        calib = (SIM_DIR / "comparator-decision/klt-t1/report-offset-calib.json"
                 ).read_text(encoding="utf-8")
        self.assertIn("67.4943894", calib)
        schematic = self.mod.analyze(self.mod.load_record(
            self.mod.SCHEMATIC_N16_RECORDS[0][1]))
        nearest_mv = schematic.gains["zero"]  # f(0) = 0, so G_0 = f(+1 mV)
        self.assertAlmostEqual(100 * (1 - 67.4943894 / nearest_mv), 0.82, delta=5e-3)
        record = next(_DECISION_RECORDS.glob("DR-*-zero-overdrive-offset-gain.md"))
        for text in (self._section_1(), record.read_text(encoding="utf-8")):
            flat = " ".join(text.split())
            self.assertIn("0.82 %", flat)
            self.assertNotIn("inside the 0.6 %", flat)
            self.assertNotIn("2.6× it", flat)
            self.assertIn("27 °C and 1.8 V", flat.replace("**", ""))

    def test_evidence_index_pins_the_analysis_script_and_the_record(self):
        for report in (_ARCHIVED_REPORT, _LIVE_REPORT):
            with self.subTest(report=report.name):
                index = report.read_text().split("## Evidence index", 1)[1].splitlines()
                for path in (_MODULE_PATH, *_DECISION_RECORDS.glob("DR-*-zero-overdrive-offset-gain.md")):
                    rel = path.relative_to(REPO_ROOT).as_posix()
                    self.assertTrue(any(line.startswith(f"| `{rel}` |") for line in index), rel)


if __name__ == "__main__":
    unittest.main()
