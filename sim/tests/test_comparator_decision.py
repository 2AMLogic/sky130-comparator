"""Unit tests for sim/comparator-decision/run.py's `kickback` deck-builder
and result-grading logic (issue #26), the `_noise_deck` sub-model shape
(re-derived onto the DR-004 static preamp by issue #34), and the
`_reset_device_block` gnd-tied counterfactual (re-derived onto the
steering pair by issue #34).

Construction/import-level coverage only -- no ngspice/PDK invocation, same
level `regen`/`offset`/`reset` are exercised at today (none of those three
has a dedicated unit test yet; this is the first, added per issue #26's
own Test Plan, which asked for at least this level of coverage on the new
deck-builder function).

`sim/comparator-decision/run.py` lives under a hyphenated directory name,
so it cannot be imported with a normal `import` statement -- it is loaded
here via `importlib.util` from its file path instead, the same file
`run.py` itself resolves paths from (`Path(__file__).resolve()`), so the
loaded module's own `sys.path.insert(0, SIM_DIR)` for `from harness import
...` still works unchanged.

Issue #224 split that driver into sibling modules (`_shared.py`, `regen.py`,
`offset.py`, `noise.py`, `noise_tran.py`, `reset.py`, `kickback.py`) with
`run.py` as the CLI over them. `run.py` re-exports every name read off
`cd_run` below, so every assertion here is unchanged by that move. What did
have to change is the MONKEYPATCH targets: `run.py`'s re-exports are a
read-only surface, so a stub must be installed on the module that owns the
name -- `cd_run._shared` for the ngspice seams `_run` / `_run_many`,
`cd_run.noise` / `cd_run.noise_tran` for the runners and record writers those
modules own. Patching `cd_run` itself would rebind the re-export and leave the
real call site untouched.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import importlib.util
import io
import json
import math
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent.parent
COMPARATOR_DECISION_RUN = SIM_DIR / "comparator-decision" / "run.py"


def _load_comparator_decision_run():
    spec = importlib.util.spec_from_file_location(
        "comparator_decision_run", COMPARATOR_DECISION_RUN,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cd_run = _load_comparator_decision_run()


class FakePdkInfo:
    """Just enough of pdk.PdkInfo's shape for deck-text construction --
    `_kickback_deck()` only ever reads `.ngspice_lib`."""

    def __init__(self):
        self.ngspice_lib = "sky130.lib.spice"
        self.variant = "sky130A"


class TestKickbackDeck(unittest.TestCase):
    """`_kickback_deck()` -- the `loaded` vs. `ideal` variant shape."""

    def setUp(self):
        self.info = FakePdkInfo()

    def test_loaded_variant_drives_through_series_resistor(self):
        deck = cd_run._kickback_deck(self.info, "tt", 27.0, "loaded", "kb_loaded")
        self.assertIn(f"Rsp VSRC_P VINP {cd_run.KICKBACK_RS_OHM}", deck)
        self.assertIn(f"Rsn VSRC_N VINN {cd_run.KICKBACK_RS_OHM}", deck)
        self.assertIn("Vsrcp VSRC_P 0 dc", deck)
        self.assertIn("Vsrcn VSRC_N 0 dc", deck)
        # `loaded` must NOT also tie VINP/VINN directly to an ideal source --
        # that would defeat the whole point of the series resistor.
        self.assertNotIn("Vinp VINP 0 dc", deck)
        self.assertNotIn("Vinn VINN 0 dc", deck)

    def test_ideal_variant_drives_directly_with_no_series_resistor(self):
        deck = cd_run._kickback_deck(self.info, "tt", 27.0, "ideal", "kb_ideal")
        self.assertIn("Vinp VINP 0 dc", deck)
        self.assertIn("Vinn VINN 0 dc", deck)
        # `ideal` is the zero-source-impedance control -- no resistor, no
        # separate VSRC nodes at all.
        self.assertNotIn("Rsp", deck)
        self.assertNotIn("Rsn", deck)
        self.assertNotIn("VSRC_P", deck)
        self.assertNotIn("VSRC_N", deck)

    def test_unknown_variant_raises(self):
        with self.assertRaises(ValueError):
            cd_run._kickback_deck(self.info, "tt", 27.0, "bogus", "kb_bogus")

    def test_deck_includes_dut_lines_verbatim(self):
        deck = cd_run._kickback_deck(self.info, "tt", 27.0, "loaded", "kb_loaded")
        first_dut_line = cd_run._dut_lines().strip().splitlines()[0]
        self.assertIn(first_dut_line, deck)

    def test_both_variants_run_the_same_reset_evaluate_stimulus_shape(self):
        loaded = cd_run._kickback_deck(self.info, "tt", 27.0, "loaded", "kb_loaded")
        ideal = cd_run._kickback_deck(self.info, "tt", 27.0, "ideal", "kb_ideal")
        for deck in (loaded, ideal):
            self.assertIn(f"{cd_run.RESET_NS}n", deck)
            self.assertIn("PULSE(0", deck)
            self.assertIn(".control", deck)
            self.assertIn("tran ", deck)


class TestKickbackPointOk(unittest.TestCase):
    """KickbackPoint.ok's sensitivity contract: `loaded` must show a
    disturbance clearly above the numerical floor, `ideal` must collapse to
    (numerically) zero -- neither variant's check can trivially always
    pass, the same "must be able to fail" shape ResetPoint.ok already
    establishes for the `reset` sub-command's own positive control."""

    def _point(self, variant: str, peak_p: float, peak_n: float = 0.0):
        return cd_run.KickbackPoint(
            corner="tt", temp_c=27.0, variant=variant,
            quiescent_vinp_v=0.9, quiescent_vinn_v=0.9,
            peak_dev_vinp_v=peak_p, peak_dev_vinn_v=peak_n,
            log_text="",
        )

    def test_loaded_with_negligible_disturbance_is_not_ok(self):
        # A `loaded` run reading back near-zero disturbance would mean the
        # deck is not actually sensitive to the effect it screens for.
        point = self._point("loaded", peak_p=1e-6)
        self.assertFalse(point.ok)

    def test_loaded_with_clear_disturbance_is_ok(self):
        point = self._point("loaded", peak_p=0.05)  # 50 mV
        self.assertTrue(point.ok)

    def test_ideal_with_zero_disturbance_is_ok(self):
        point = self._point("ideal", peak_p=0.0)
        self.assertTrue(point.ok)

    def test_ideal_with_nonzero_disturbance_is_not_ok(self):
        # An `ideal` (zero-source-impedance) run must collapse to zero by
        # construction; anything else means the deck leaked the effect it
        # is supposed to isolate away from.
        point = self._point("ideal", peak_p=0.01)  # 10 mV
        self.assertFalse(point.ok)

    def test_peak_dev_v_is_worst_of_the_two_nodes(self):
        point = self._point("loaded", peak_p=0.05, peak_n=0.12)
        self.assertAlmostEqual(point.peak_dev_v, 0.12)


class TestDutRecordSnapshot(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.experiment = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.info = FakePdkInfo()
        shared = cd_run._shared
        patch = unittest.mock.patch
        stack.enter_context(patch.object(shared, "EXPERIMENT_DIR", self.experiment))
        stack.enter_context(patch.object(shared.pdk, "resolve", return_value=self.info))
        stack.enter_context(
            patch.object(
                shared,
                "simulation_versions",
                return_value=("sky130A @ fixture", "ngspice-fixture"),
            )
        )
        stack.enter_context(patch.dict(os.environ, {"RS_SOURCE_COMMIT": "1" * 40}))

    def assert_record_snapshot(self, record, expected):
        snapshot = self.experiment / "netlist-snapshots" / f"{record.stem}.spice"
        contents = snapshot.read_bytes()
        digest = hashlib.sha256(contents).hexdigest()
        self.assertIn(
            f"- DUT netlist sha256: `{digest}`", record.read_text().splitlines()
        )
        self.assertEqual(contents, expected.encode("utf-8"))

    def test_kickback_snapshots_the_first_read_of_a_changing_fragment(self):
        fragment = self.experiment / "dut.spice"
        original = "* original DUT\n.end\n"
        fragment.write_text(original)

        def read_then_change():
            text = fragment.read_text()
            fragment.write_text("* changed DUT\n.end\n")
            return text

        source = unittest.mock.Mock(spec=Path)
        source.read_text.side_effect = read_then_change
        points = [
            cd_run.KickbackPoint(
                corner="tt",
                temp_c=27.0,
                variant=variant,
                quiescent_vinp_v=0.9,
                quiescent_vinn_v=0.9,
                peak_dev_vinp_v=peak,
                peak_dev_vinn_v=0.0,
                log_text="",
            )
            for variant, peak in (("loaded", 0.05), ("ideal", 0.0))
        ]
        with unittest.mock.patch.object(
            cd_run._shared, "_dut_fragment", return_value=source
        ):
            record = cd_run.kickback.write_kickback_evidence(points)
        self.assert_record_snapshot(record, original)
        source.read_text.assert_called_once_with()

    def test_noise_snapshots_the_generated_deck(self):
        deck = "* generated noise deck\n.end\n"
        result = cd_run.noise.NoiseResult(
            differential_rms_v=0.00065,
            op_tailp_v=0.18,
            op_outp1_v=1.20,
            op_outn1_v=1.21,
            log_text="",
            corner="ff",
            temp_c=125.0,
        )
        with unittest.mock.patch.object(
            cd_run.noise, "_noise_deck", return_value=deck
        ) as generate:
            record = cd_run.noise.write_noise_evidence(result)
        generate.assert_called_once_with(
            self.info, result.corner, result.temp_c, drive=result.drive
        )
        self.assert_record_snapshot(record, deck)


class TestNoiseDeckPreampSubModel(unittest.TestCase):
    """`_noise_deck()` -- the DR-004 static-preamp sub-model (issue #34).

    Since DR-004 the committed DUT is a continuously-biased preamplifier
    ahead of the clocked latch, and the loop-broken noise sub-model is that
    REAL static stage re-emitted verbatim: preamp tail, input pair, both
    poly loads, and both OUT1 absorber caps. Everything past the preamp
    outputs (steering pair, latch tail, cross-coupled PMOS, reset PMOS,
    and the DR-003 shaper) is the loop break and must be absent; and
    because the sub-model now contains no clocked device at all, the
    pre-DR-004 Vclkfix/Vclkfixt steady-bias lines must be gone too.
    """

    def setUp(self):
        self.info = FakePdkInfo()

    def test_noise_deck_re_emits_preamp_stage_verbatim(self):
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        deck_joined = " ".join(deck.split())
        for name in ("XM_PTAIL", "XM_PINN", "XM_PINP",
                     "XR_LP", "XR_LN", "XM_C1P", "XM_C1N"):
            joined = " ".join(cd_run._dut_device_line(name).split())
            self.assertIn(joined, deck_joined,
                          f"{name} should be re-emitted verbatim")

    def test_noise_deck_omits_everything_past_the_preamp_outputs(self):
        # The loop break: no latch, no steering, no reset, no shaper.
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        for absent in ("XM_STN_P", "XM_STN_N", "XM_TAIL2",
                       "XM_LATP_P", "XM_LATP_N", "XM_RST_P", "XM_RST_N",
                       "XR_CLKS", "XM_CLKCAP"):
            self.assertNotIn(absent, deck,
                             f"{absent} is past the loop break and must be omitted")

    def test_noise_deck_needs_no_steady_clock_bias(self):
        # The pre-DR-004 sub-model had to bias CLK/CLKT at VDD to hold the
        # dynamic tail on; the static preamp has no clocked device, so those
        # lines are gone.
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        self.assertNotIn("Vclkfix", deck)

    def test_noise_deck_measures_at_the_preamp_outputs(self):
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        self.assertIn("Vdiff VDIFF 0 dc 0 AC 1", deck)
        self.assertIn(f"Vcm VCM_NODE 0 dc {cd_run.VCM}", deck)
        self.assertIn("Evinp VINP VCM_NODE VDIFF 0 0.5", deck)
        self.assertIn("Evinn VINN VCM_NODE VDIFF 0 -0.5", deck)
        self.assertIn("noise v(outp1,outn1) Vdiff", deck)
        self.assertIn("print v(TAILP) v(OUTP1) v(OUTN1)", deck)


class TestResetDeviceBlockGndTied(unittest.TestCase):
    """`_reset_device_block()` -- the DR-004 gnd-tied counterfactual
    (issue #34): the steering pair's SOURCE terminals move from the floated
    internal node TAIL2 to GND, nothing else changes."""

    def test_as_drawn_is_the_fragment_verbatim(self):
        self.assertEqual(cd_run._reset_device_block("as-drawn"),
                         cd_run._dut_lines())

    def test_gnd_tied_moves_only_the_steering_sources(self):
        block = cd_run._reset_device_block("gnd-tied")
        lines = [" ".join(l.split()) for l in block.splitlines() if l.strip()]
        by_name = {l.split()[0]: l for l in lines}
        # The steering pair: same drains and gates, sources (and bulks) at GND.
        self.assertTrue(by_name["XM_STN_P"].split()[1:5] ==
                        ["OUTP", "OUTP1", "GND", "GND"])
        self.assertTrue(by_name["XM_STN_N"].split()[1:5] ==
                        ["OUTN", "OUTN1", "GND", "GND"])
        # Every other device is re-emitted verbatim from the fragment.
        for name, line in by_name.items():
            if name in ("XM_STN_P", "XM_STN_N"):
                continue
            self.assertEqual(line, " ".join(cd_run._dut_device_line(name).split()))
        # Same instance count as the committed fragment -- a single-edit
        # counterfactual, not a rebuild.
        self.assertEqual(len(by_name), len(cd_run._dut_devices()))

    def test_unknown_variant_raises(self):
        with self.assertRaises(ValueError):
            cd_run._reset_device_block("bogus")


class TestLatchNoiseDeck(unittest.TestCase):
    """`_latch_noise_deck()` (issue #41) -- the steering+tail AC sub-model
    whose gate-referred `inoise_total` supplies the noise-tran gate
    injection amplitude. Same shape discipline as `_noise_deck`: latch
    front-end devices verbatim (gates on driven nodes), everything else
    absent, noiseless loads only."""

    def setUp(self):
        self.info = FakePdkInfo()

    def test_re_emits_steering_pair_and_tail_verbatim(self):
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        deck_joined = " ".join(deck.split())
        for name, nodes in (
            ("XM_STN_P", ["OUTP", "GST_P", "TAIL2", "GND"]),
            ("XM_STN_N", ["OUTN", "GST_N", "TAIL2", "GND"]),
        ):
            joined = " ".join(cd_run._dut_device_line(name, nodes=nodes).split())
            self.assertIn(joined, deck_joined, f"{name} should be re-emitted verbatim")
        self.assertIn(" ".join(cd_run._dut_device_line("XM_TAIL2").split()), deck_joined)

    def test_omits_everything_upstream_and_past_the_front_end(self):
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        for absent in ("XM_PINN", "XM_PINP", "XM_PTAIL", "XR_LP", "XR_LN",
                       "XM_C1P", "XM_C1N", "XM_LATP_P", "XM_LATP_N",
                       "XM_RST_P", "XM_RST_N", "XR_CLKS", "XM_CLKCAP"):
            self.assertNotIn(absent, deck, f"{absent} must be omitted from the steering sub-model")

    def test_loads_are_noiseless(self):
        # Only inductors and capacitors load the drains -- a resistor would
        # contribute its own noise to onoise and contaminate the
        # gate-referred referral.
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        self.assertIn("Lp OUTP VDD", deck)
        self.assertIn("Ln OUTN VDD", deck)
        self.assertIn("Cp OUTP 0", deck)
        self.assertIn("Cn OUTN 0", deck)
        self.assertNotIn("R", "\n".join(
            l for l in deck.splitlines() if l and not l.startswith(("*", "."))))

    def test_gate_bias_and_noise_analysis_shape(self):
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        self.assertIn("vcmo = 1.180000", deck)  # gate CM bias param
        self.assertIn("Vdiff VDIFF 0 dc 0 AC 1", deck)
        self.assertIn("Vcm VCM_NODE 0 dc {vcmo}", deck)
        self.assertIn("Evstp GST_P VCM_NODE VDIFF 0 0.5", deck)
        self.assertIn("Evstn GST_N VCM_NODE VDIFF 0 -0.5", deck)
        self.assertIn(f"noise v(OUTP,OUTN) Vdiff dec 20 "
                      f"{cd_run.NOISE_FSTART_HZ:g} {cd_run.NOISE_FSTOP_HZ:g}", deck)


class TestNoiseTranDecks(unittest.TestCase):
    """The `noise-tran` injection decks (issue #41): the FULL committed
    fragment (unlike both AC sub-models), with the steering pair's gates
    moved onto injected nodes and per-side TRNOISE sources at the inputs
    and in series with the gates."""

    def setUp(self):
        self.info = FakePdkInfo()

    def _pickoff(self, **kw):
        defaults = dict(corner="tt", temp_c=27.0, vindiff_mv=0.0, seed=7,
                        na_input=1e-3, na_gate=2e-3, log_name="nt")
        defaults.update(kw)
        return cd_run._noise_tran_pickoff_deck(self.info, **defaults)

    def test_includes_the_full_fragment_verbatim(self):
        deck = self._pickoff()
        # Fold SPICE continuation markers ("+") the same way _dut_devices
        # folds them, so a multi-line raw emit compares equal to the
        # helper's single-line re-emission.
        joined = " ".join(deck.split()).replace(" + ", " ")
        for name in cd_run._dut_devices():
            if name in ("XM_STN_P", "XM_STN_N"):
                continue
            self.assertIn(" ".join(cd_run._dut_device_line(name).split()),
                          joined,
                          f"{name} should appear verbatim")

    def test_steering_gates_moved_to_injected_nodes(self):
        deck = self._pickoff()
        deck_joined = " ".join(deck.split())
        self.assertIn(" ".join(cd_run._dut_device_line(
            "XM_STN_P", nodes=["OUTP", "GST_P", "TAIL2", "GND"]).split()), deck_joined)
        self.assertIn(" ".join(cd_run._dut_device_line(
            "XM_STN_N", nodes=["OUTN", "GST_N", "TAIL2", "GND"]).split()), deck_joined)

    def test_four_trnoise_sources_present_with_seed(self):
        deck = self._pickoff()
        self.assertIn(".option rndseed=7", deck)
        self.assertEqual(deck.count("TRNOISE("), 4)
        self.assertIn(f"Vinp VINP 0 dc {cd_run.VCM}", deck)
        self.assertIn(f"Vstp GST_P OUTP1 dc 0 TRNOISE(", deck)
        self.assertIn(f"Vstn GST_N OUTN1 dc 0 TRNOISE(", deck)

    def test_decision_deck_uses_the_longer_window(self):
        pickoff = self._pickoff()
        decision = cd_run._noise_tran_decision_deck(
            self.info, "tt", 27.0, 0.5, 9, 1e-3, 2e-3, "ntd")
        self.assertIn(f"tran 0.002n {cd_run.PICKOFF_TSTOP_NS}n", pickoff)
        self.assertIn(
            f"tran 0.01n {cd_run.RESET_NS + cd_run.RESET_TR_NS + cd_run.NOISE_TRAN_EVALUATE_NS}n",
            decision)

    def test_ts_parameterizes_the_update_interval(self):
        deck = self._pickoff(ts=4.1e-10)
        self.assertIn("4.1e-10", deck)


class TestPairSigmaEstimator(unittest.TestCase):
    """`pair_sigma_mv()` (issue #41): the pair-symmetric decision-statistic
    estimator. Checks against hand-derived Gaussian fractions, offset
    cancellation, and the degenerate-pair guard."""

    def test_recovers_sigma_from_exact_gaussian_fractions(self):
        # Phi(1) ~= 0.8413: at v = sigma exactly, p+ - p- ~= 0.683.
        # All quantities in mV (sigma = 0.6 mV).
        sigma = 0.6
        v = 1.0 * sigma
        p_plus = 0.5 * (1 + math.erf(1 / math.sqrt(2)))
        p_minus = 0.5 * (1 - math.erf(1 / math.sqrt(2)))
        m = 100_000
        est = cd_run.pair_sigma_mv(v, round(p_plus * m), m, round(p_minus * m), m)
        self.assertAlmostEqual(est, 0.6, places=3)

    def test_offset_cancels_to_first_order(self):
        # The same offset shift on both signs moves p+ and p- together and
        # their difference is unchanged to first order -- the reason the
        # estimator is pair-symmetric. mV units throughout.
        sigma = 0.6
        v = sigma
        mu = 0.05  # mV offset
        p_plus = 0.5 * (1 + math.erf((v - mu) / sigma / math.sqrt(2)))
        p_minus = 0.5 * (1 + math.erf((-v - mu) / sigma / math.sqrt(2)))
        m = 100_000
        est = cd_run.pair_sigma_mv(v, round(p_plus * m), m, round(p_minus * m), m)
        self.assertAlmostEqual(est, 0.6, places=2)

    def test_joint_fit_recovers_width_at_large_offset(self):
        points = []
        for v in (0.45, 0.9):
            counts = [round(10000 * (1 + math.erf((x - 0.5) / (0.4 * math.sqrt(2)))) / 2)
                      for x in (v, -v)]
            points.append(dict(v_mv=v, m=10000, plus_ones=counts[0], minus_ones=counts[1], unresolved=0))
        midpoint, sigma = cd_run.noise_tran.fit_decision_transition(points)
        self.assertAlmostEqual(midpoint, 0.5, places=3)
        self.assertAlmostEqual(sigma, 0.4, places=3)

        # Even a single unresolved trial could move this midpoint.
        points[0]["unresolved"] = 1
        self.assertTrue(all(math.isnan(v) for v in cd_run.noise_tran.fit_decision_transition(points)))
        self.assertIn("unknown signs", cd_run.degenerate_cross_check_reason(points))

    def test_archived_one_error_does_not_identify_both_parameters(self):
        points = [dict(v_mv=v, m=4, plus_ones=4, minus_ones=k, unresolved=0)
                  for v, k in [(0.0922, 1), (0.1845, 0)]]
        self.assertTrue(all(math.isnan(v) for v in cd_run.noise_tran.fit_decision_transition(points)))

    def test_degenerate_pair_is_nan(self):
        est = cd_run.pair_sigma_mv(0.5, 64, 64, 0, 64)
        self.assertNotEqual(est, est)  # NaN

    def test_all_unresolved_pair_is_nan(self):
        # p+ == p- (e.g. every run below the corner's resolvable-overdrive
        # floor) makes arg exactly 0.5 and probit 0 -- no sigma information.
        est = cd_run.pair_sigma_mv(0.5, 0, 64, 0, 64)
        self.assertNotEqual(est, est)  # NaN


class TestJobsPlumbing(unittest.TestCase):
    """The issue #41 CLI surface: `--jobs` and the `noise-tran` mode exist
    and route; `--jobs 1` preserves the sequential default."""

    def _help_stdout(self, argv: list[str]) -> str:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with self.assertRaises(SystemExit) as cm:
                cd_run.main([*argv, "--help"])
        self.assertEqual(cm.exception.code, 0)
        return buf.getvalue()

    def test_jobs_flag_parses(self):
        # Parse-level only: a real offset run would invoke the PDK; the
        # harness's own selftest covers the real path. argparse rejecting
        # the flag exits 2.
        self.assertIn("--jobs", self._help_stdout(["offset", "--jobs", "4"]))

    def test_noise_tran_mode_in_choices(self):
        out = self._help_stdout(["noise-tran"])
        self.assertIn("noise-tran", out)
        self.assertIn("--jobs", out)

    def test_offset_bisect_mode_in_choices(self):
        """Parse-level: the `offset-bisect` mode exists and routes."""
        self.assertIn("offset-bisect", self._help_stdout(["offset-bisect"]))


class TestRunManyTsRetryParallelSeam(unittest.TestCase):
    """Issue #269: `_run_many_ts_retry`'s `workers > 1` branch submitted a
    bare `_run` -- undefined in `noise_tran.py` ever since the #224 split --
    so any `--jobs N>1` noise-tran campaign died with a NameError on its
    first batch; and had it resolved to something, it would have bypassed
    the `_shared._run` patch seam the module's import comment documents.
    Both the parallel first pass and the sequential retry loop must
    dispatch through the seam, like the `workers <= 1` branch already does.
    """

    @staticmethod
    def _builds(names):
        built_ts: dict[str, float] = {}

        def make(name):
            def build(ts):
                built_ts[name] = ts
                return f"deck {name} ts={ts}"
            return build

        return [(name, make(name)) for name in names], built_ts

    def test_parallel_path_dispatches_through_the_patched_seam(self):
        builds, built_ts = self._builds([f"po_{i}" for i in range(4)])
        calls: list[str] = []

        def fake_run(deck_text, scratch_dir, log_name):
            calls.append(log_name)
            return f"log {log_name}"

        with unittest.mock.patch.object(cd_run._shared, "_run", fake_run):
            results = cd_run.noise_tran._run_many_ts_retry(
                builds, Path("scratch"), workers=2)

        # The patched seam is what ran: every deck went through `fake_run`
        # (a bare `_run` would raise NameError before any of this) and the
        # returned logs are the seam's return values.
        self.assertEqual(sorted(calls), [f"po_{i}" for i in range(4)])
        self.assertEqual(results, {f"po_{i}": f"log po_{i}" for i in range(4)})
        # First pass only: every build happened at the default ts.
        self.assertEqual(set(built_ts.values()), {cd_run.noise_tran.NOISE_TRAN_TS})

    def test_failed_deck_retries_at_the_perturbed_ts_through_the_same_seam(self):
        builds, built_ts = self._builds(["po_ok", "po_bad"])

        def fake_run(deck_text, scratch_dir, log_name):
            if log_name == "po_bad" and built_ts["po_bad"] == cd_run.noise_tran.NOISE_TRAN_TS:
                raise RuntimeError("ngspice timed out")
            return f"log {log_name}"

        with unittest.mock.patch.object(cd_run._shared, "_run", fake_run):
            results = cd_run.noise_tran._run_many_ts_retry(
                builds, Path("scratch"), workers=2)

        self.assertEqual(
            built_ts["po_bad"], cd_run.noise_tran.NOISE_TRAN_RETRY_TS,
            "the failed deck was not retried at the perturbed ts")
        self.assertEqual(results, {"po_ok": "log po_ok", "po_bad": "log po_bad"})


class TestDutProvenance(unittest.TestCase):
    """`--dut schematic|extracted` -- the post-layout swap (issue #57).

    Check that the switch preserves the schematic deck and selects the
    extracted devices and parasitics for a post-layout deck.
    """

    def setUp(self):
        self.info = FakePdkInfo()
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    def test_default_provenance_is_schematic(self):
        self.assertEqual(cd_run.dut_provenance(), "schematic")
        self.assertEqual(cd_run._dut_fragment(), cd_run.DUT_FRAGMENT)

    def test_schematic_decks_are_unchanged_by_the_switch(self):
        before = cd_run._regen_deck(self.info, "tt", 27.0, 50.0, "x")
        cd_run.set_dut_provenance("extracted")
        cd_run.set_dut_provenance("schematic")
        self.assertEqual(before, cd_run._regen_deck(self.info, "tt", 27.0, 50.0, "x"))
        self.assertIn(cd_run.DUT_FRAGMENT.read_text(), before)

    def test_extracted_decks_inline_the_extracted_fragment(self):
        cd_run.set_dut_provenance("extracted")
        for deck in (
            cd_run._regen_deck(self.info, "tt", 27.0, 50.0, "x"),
            cd_run._pickoff_deck(self.info, "tt_mm", 27.0, 0.0, "x", rndseed=1),
            cd_run._kickback_deck(self.info, "tt", 27.0, "loaded", "x"),
        ):
            self.assertIn(cd_run.PEX_FRAGMENT.read_text(), deck)
            self.assertNotIn(cd_run.DUT_FRAGMENT.read_text(), deck)
            # Parasitics actually present, not merely a renamed schematic.
            self.assertIn("vsubs", deck)

    def test_extracted_noise_deck_uses_the_committed_preamp_partition(self):
        cd_run.set_dut_provenance("extracted")
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        self.assertIn(cd_run.PEX_PREAMP_FRAGMENT.read_text(), deck)
        # Same loop break, same balanced differential probe as the schematic sub-model.
        self.assertIn("noise v(outp1,outn1) Vdiff", deck)
        for absent in ("XM_STN_P", "XM_STN_N", "XM_TAIL2",
                       "XM_LATP_P", "XM_LATP_N", "XM_RST_P", "XM_RST_N",
                       "XR_CLKS", "XM_CLKCAP"):
            self.assertNotIn(absent, deck)

    def test_extracted_noise_record_preserves_both_output_voltages_and_tool_pin(self):
        cd_run.set_dut_provenance("extracted")
        result = cd_run.noise.NoiseResult(
            differential_rms_v=0.00046,
            op_tailp_v=0.18, op_outp1_v=1.203299, op_outn1_v=1.208241,
            log_text="", corner="ff", temp_c=125.0, onoise_rms_v=0.0012,
        )
        with tempfile.TemporaryDirectory() as scratch:
            runs = Path(scratch)
            with unittest.mock.patch.object(cd_run.noise, "_begin_dut_record",
                    return_value=(self.info, "test", "sha", runs / "record.md", runs)), \
                    unittest.mock.patch.object(cd_run.noise, "_finalize_record") as finish:
                cd_run.noise.write_noise_evidence(result)
        text = "\n".join(finish.call_args.args[0])
        self.assertIn("| Op point: v(OUTP1) | 1.203299 V |", text)
        self.assertIn("| Op point: v(OUTN1) | 1.208241 V |", text)
        provenance = json.loads(cd_run._shared.PEX_ENVELOPE.read_text())["provenance"]
        self.assertIn(f"klt {provenance['klt_version']} on klayout {provenance['klayout_version']}", text)

    def test_unknown_provenance_raises(self):
        with self.assertRaises(ValueError):
            cd_run.set_dut_provenance("post-layout")

    def test_no_sub_command_refuses_the_extracted_dut_any_more(self):
        # Issue #65 gave `reset` and `noise-tran` a post-layout deck form,
        # so the `_require_schematic_dut` refusal has no callers left. If a
        # future sub-command needs one back, it must come back with the
        # refusal's own test -- not by silently falling back.
        self.assertFalse(hasattr(cd_run, "_require_schematic_dut"))


class TestPostLayoutTerminalMoves(unittest.TestCase):
    """The three rules issue #57 deferred and issue #65 decided, as code:
    which device a schematic name means when the layout split it (RULE 1),
    what happens to a moved terminal's parasitic star leg (RULE 2), and
    which side of that leg a series source is inserted on (RULE 3).

    See the POST-LAYOUT DECK SURGERY note in `run.py` for the rules
    themselves; these tests exist so the rules cannot drift away from the
    decks silently.
    """

    def setUp(self):
        self.info = FakePdkInfo()
        self.addCleanup(cd_run.set_dut_provenance, "schematic")
        cd_run.set_dut_provenance("extracted")
        self.fragment = cd_run.PEX_FRAGMENT.read_text()

    @staticmethod
    def _changed(before: str, after: str) -> list[tuple[str, str]]:
        b, a = before.splitlines(), after.splitlines()
        assert len(b) == len(a), "a terminal move must not add or drop lines"
        return [(x, y) for x, y in zip(b, a) if x != y]

    # --- RULE 1: a schematic name means every drawn instance of it --------

    def test_instance_names_resolves_an_unsplit_device_to_itself(self):
        devices = cd_run._parse_devices(self.fragment)
        self.assertEqual(cd_run._instance_names(devices, "XM_STN_P"), ["XM_STN_P"])

    def test_instance_names_resolves_a_split_device_to_all_its_fingers(self):
        devices = cd_run._parse_devices(self.fragment)
        self.assertEqual(cd_run._instance_names(devices, "XM_PINP"),
                         ["XM_PINP__a", "XM_PINP__b"])

    def test_instance_names_refuses_a_name_that_resolves_to_nothing(self):
        devices = cd_run._parse_devices(self.fragment)
        with self.assertRaises(KeyError):
            cd_run._instance_names(devices, "XM_NOT_A_DEVICE")

    def test_the_moved_devices_are_unsplit_on_this_layout(self):
        # The convention ("all fingers move together") is implemented, but
        # both records must be able to say whether it was EXERCISED. On the
        # committed layout it is not: the steering pair is drawn unsplit.
        devices = cd_run._parse_devices(self.fragment)
        for base, _node, _drain, _gate in cd_run.STEERING_GATE_INJECTION:
            with self.subTest(base=base):
                self.assertEqual(cd_run._instance_names(devices, base), [base])

    # --- RULE 2: the star leg travels with the terminal -------------------

    def test_gnd_tie_repoints_exactly_the_two_source_star_legs(self):
        moved = cd_run._reset_device_block("gnd-tied")
        changed = self._changed(self.fragment, moved)
        self.assertEqual(len(changed), 2, changed)
        for before, after in changed:
            b, a = before.split(), after.split()
            self.assertTrue(b[0].startswith("R_TAIL2__t"), before)
            self.assertEqual(b[1], a[1])       # same star-leg node
            self.assertEqual(b[2], "TAIL2")    # old hub
            self.assertEqual(a[2], "GND")      # new net
            self.assertEqual(b[3], a[3])       # SAME extracted resistance
            self.assertEqual(a[0], f"R_{a[1]}_GND")

    def test_gnd_tie_leaves_every_device_line_untouched(self):
        moved = cd_run._reset_device_block("gnd-tied")
        before = cd_run._parse_devices(self.fragment)
        after = cd_run._parse_devices(moved)
        devices = [n for n, t in before.items()
                   if any(x.startswith("sky130_fd_pr__") for x in t)]
        self.assertEqual(len(devices), 18)
        for name in devices:
            with self.subTest(name=name):
                self.assertEqual(before[name], after[name])

    def test_gnd_tie_strands_no_star_leg_and_deletes_no_resistance(self):
        moved = cd_run._reset_device_block("gnd-tied")

        def leg_uses(text):
            counts = {}
            for tokens in cd_run._parse_devices(text).values():
                for token in tokens:
                    if "__t" in token and "=" not in token:
                        counts[token] = counts.get(token, 0) + 1
            return counts

        self.assertEqual(leg_uses(self.fragment), leg_uses(moved))
        for node, count in leg_uses(moved).items():
            with self.subTest(node=node):
                self.assertGreaterEqual(count, 2)

        def resistances(text):
            return sorted(
                t[2] for n, t in cd_run._parse_devices(text).items()
                if n.startswith("R_") and len(t) == 3
            )
        self.assertEqual(resistances(self.fragment), resistances(moved))

    def test_a_bare_net_terminal_is_refused_not_silently_accepted(self):
        # The schematic fragment has no star legs at all; asking for a
        # post-layout terminal move on it must fail loudly rather than
        # produce something that looks like a post-layout deck.
        with self.assertRaises(RuntimeError):
            cd_run._retie_star_legs(
                cd_run.DUT_FRAGMENT.read_text(), cd_run.RESET_GND_TIE_MOVES)

    def test_a_shared_star_leg_node_is_refused(self):
        # RULE 3's premise is that a leg node carries exactly one device
        # terminal and one star resistor. Break it and the deck builder must
        # stop, because series commutation (and hence "which side of the leg
        # does not matter") would no longer hold.
        tampered = self.fragment.replace(
            "C_TAIL2_GND TAIL2 GND", "C_TAIL2_GND TAIL2__t2 GND", 1)
        self.assertNotEqual(tampered, self.fragment)
        with self.assertRaises(RuntimeError):
            cd_run._retie_star_legs(tampered, cd_run.RESET_GND_TIE_MOVES)

    # --- RULE 3: the series source goes on the hub side of the leg --------

    def test_injection_repoints_exactly_the_two_gate_star_legs(self):
        block = "\n".join(cd_run._noise_tran_dut_block()) + "\n"
        changed = self._changed(self.fragment, block)
        self.assertEqual(len(changed), 2, changed)
        expected = {("R_OUTP1__t4_OUTP1", "OUTP1", "GST_P"),
                    ("R_OUTN1__t4_OUTN1", "OUTN1", "GST_N")}
        got = set()
        for before, after in changed:
            b, a = before.split(), after.split()
            got.add((b[0], b[2], a[2]))
            self.assertEqual(b[1], a[1])
            self.assertEqual(b[3], a[3])
        self.assertEqual(got, expected)

    def test_injection_sources_name_the_gate_net_in_both_provenances(self):
        # The consequence of inserting on the HUB side: the two source lines
        # are textually the same for schematic and extracted decks.
        cd_run.set_dut_provenance("schematic")
        schematic = cd_run._noise_tran_pickoff_deck(
            self.info, "tt", 27.0, 0.0, 1, 1e-3, 1e-3, "x")
        cd_run.set_dut_provenance("extracted")
        extracted = cd_run._noise_tran_pickoff_deck(
            self.info, "tt", 27.0, 0.0, 1, 1e-3, 1e-3, "x")
        for line in ("Vstp GST_P OUTP1 dc 0 TRNOISE",
                     "Vstn GST_N OUTN1 dc 0 TRNOISE"):
            self.assertIn(line, schematic)
            self.assertIn(line, extracted)

    def test_extracted_latch_sub_model_is_the_committed_latch_partition(self):
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        partition = cd_run.PEX_LATCH_FRAGMENT.read_text()
        self.assertEqual(
            sorted(n for n, t in cd_run._parse_devices(partition).items()
                   if any(x.startswith("sky130_fd_pr__") for x in t)),
            ["XM_STN_N", "XM_STN_P", "XM_TAIL2"],
        )
        # Same three devices, same drive point, and the partition's own
        # parasitics really are in the deck.
        for name in ("XM_STN_P", "XM_STN_N", "XM_TAIL2"):
            self.assertIn(name, deck)
        for absent in ("XM_PINP", "XM_PINN", "XM_LATP_P", "XM_RST_P", "XR_LP"):
            self.assertNotIn(absent, deck)
        self.assertIn("R_TAIL2__t0_TAIL2", deck)
        # No terminal move here: the partition already ENDS at the gate net,
        # so the ideal drive attaches to the hub and the gates keep their own
        # extracted leg resistance between the drive and the channel.
        self.assertIn("R_OUTP1__t4_OUTP1", deck)
        self.assertIn("R_OUTN1__t4_OUTN1", deck)
        self.assertIn("Evstp OUTP1 VCM_NODE VDIFF 0 0.5", deck)
        self.assertIn("Evstn OUTN1 VCM_NODE VDIFF 0 -0.5", deck)
        self.assertNotIn("GST_P", deck)

    def test_schematic_latch_sub_model_still_drives_the_gst_nodes(self):
        cd_run.set_dut_provenance("schematic")
        deck = cd_run._latch_noise_deck(self.info, "tt", 27.0, 1.18, 10.0)
        self.assertIn("Evstp GST_P VCM_NODE VDIFF 0 0.5", deck)
        self.assertIn("Evstn GST_N VCM_NODE VDIFF 0 -0.5", deck)


class TestDegenerateCrossCheckReason(unittest.TestCase):
    """A degenerate decision cross-check has three physically different
    causes, and a record that names the wrong one is worse than one that
    names none. Issue #65 found this the hard way: the post-layout `tt`/27C
    run resolved every single seed and decided all of them the SAME way,
    while the record asserted -- unconditionally, from a canned string --
    that runs "never resolve within the window or all decide correctly",
    two lines above its own `unresolved = 0` counts.
    """

    @staticmethod
    def _points(plus, minus, unresolved, m=16):
        return [
            {"k": k, "v_mv": v, "m": m, "plus_ones": plus,
             "minus_ones": minus, "unresolved": unresolved}
            for k, v in ((0.75, 0.1129), (1.5, 0.2258))
        ]

    def test_unresolved_runs_are_named_as_the_overdrive_floor(self):
        reason = cd_run.degenerate_cross_check_reason(
            self._points(0, 0, unresolved=32))
        self.assertIn("never separated inside the decision window", reason)
        self.assertIn("resolvable-overdrive floor", reason)

    def test_all_one_way_is_named_as_a_deterministic_term(self):
        # The issue #65 post-layout case: every seed resolves, all negative.
        reason = cd_run.degenerate_cross_check_reason(
            self._points(0, 0, unresolved=0))
        self.assertIn("DETERMINISTIC term", reason)
        self.assertIn("negative", reason)
        self.assertNotIn("never separated", reason)
        self.assertNotIn("decided CORRECTLY", reason)

    def test_all_correct_is_not_confused_with_all_one_way(self):
        reason = cd_run.degenerate_cross_check_reason(
            self._points(16, 0, unresolved=0))
        self.assertIn("decided CORRECTLY at both signs", reason)
        self.assertNotIn("DETERMINISTIC term", reason)

    def _result(self, points, sigma_decision_mv):
        return cd_run.NoiseTranResult(
            corner="tt", temp_c=27.0, preamp=None, latch=None,
            trnoise_factor=0.86, na_input=5.4e-4, na_gate=3.6e-4,
            cal_achieved_input_rms_v=4.66e-4, cal_achieved_gate_rms_v=3.1e-4,
            cal_achieved_input_diff_rms_v=4.66e-4 * math.sqrt(2.0),
            cal_achieved_gate_diff_rms_v=3.1e-4 * math.sqrt(2.0),
            gain_v_per_v=30.46, gain_cal_points=[],
            pickoff_diffs=[0.0] * 64, sigma_pickoff_mv=0.1506,
            sigma_pickoff_ci90_mv=(0.1294, 0.1678),
            decision_points=points, sigma_decision_mv=sigma_decision_mv,
        )

    def test_the_record_bullet_quotes_the_derived_reason(self):
        points = self._points(0, 0, unresolved=0)
        line = cd_run.two_statistics_line(self._result(points, float("nan")))
        self.assertIn(cd_run.degenerate_cross_check_reason(points), line)
        self.assertIn("NOT MEASURABLE", line)

    def test_a_measurable_cross_check_bullet_states_no_reason(self):
        points = self._points(13, 3, unresolved=0)
        line = cd_run.two_statistics_line(self._result(points, 0.1421))
        self.assertIn("0.1421 mV", line)
        self.assertNotIn("NOT MEASURABLE", line)
        self.assertNotIn("DETERMINISTIC term", line)


class TestPostLayoutDelta(unittest.TestCase):
    """`post_layout_delta_lines()` -- issue #57's "not just the new number
    in isolation" acceptance criterion, as code."""

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    def test_schematic_runs_emit_no_delta_section(self):
        self.assertEqual(
            cd_run.post_layout_delta_lines("regen", "tt", 27.0, 0.5), [])

    def test_every_baseline_names_a_committed_record(self):
        records = cd_run.EXPERIMENT_DIR / "records"
        for key, base in cd_run.SCHEMATIC_BASELINES.items():
            with self.subTest(key=key):
                self.assertTrue((records / f"{base.record_id}.md").exists(),
                                f"{base.record_id} is not a committed record")

    def test_delta_section_states_record_path_delta_and_ratio(self):
        cd_run.set_dut_provenance("extracted")
        text = "\n".join(
            cd_run.post_layout_delta_lines("regen", "tt", 27.0, 0.4425))
        self.assertIn("20261121-033724-4d73da9", text)
        self.assertIn("0.4025 ns", text)
        self.assertIn("+0.0400 ns", text)
        self.assertIn("1.099x", text)

    def test_comparison_reports_each_records_environment(self):
        extracted = ("sky130A @ f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7", "ngspice-47")
        for record_id in (cd_run._shared.RESET_SCHEMATIC_COUNTERPART,
                          cd_run.baseline_for("regen", "tt", 27).record_id):
            with self.subTest(record_id=record_id):
                text = cd_run._shared.schematic_comparison(record_id, extracted)
                self.assertIn("Both DUTs used", text)
                self.assertIn(extracted[0], text)
                self.assertIn(extracted[1], text)
        nominal = cd_run.baseline_for("kickback", "tt", 27)
        self.assertIn("Both DUTs used", cd_run._shared.schematic_comparison(
            nominal.record_id, extracted))

    def test_comparison_reports_differing_environments_as_historical(self):
        nominal = cd_run.baseline_for("kickback", "tt", 27)
        extracted = ("sky130A @ test-extracted-revision", "ngspice-46")
        text = cd_run._shared.schematic_comparison(nominal.record_id, extracted)
        self.assertNotIn("Both DUTs used", text)
        self.assertIn("Historical schematic comparison", text)
        schematic_sentence, extracted_sentence = text.split("The extracted run used ")
        # The record's own environment belongs to the schematic run ...
        self.assertIn("The schematic run used sky130A @ f6eeac7", schematic_sentence)
        self.assertIn("ngspice-47", schematic_sentence)
        self.assertNotIn("test-extracted-revision", schematic_sentence)
        self.assertNotIn("ngspice-46", schematic_sentence)
        # ... and the supplied tuple to the extracted run.
        self.assertTrue(extracted_sentence.startswith(
            "sky130A @ test-extracted-revision and ngspice-46."))
        self.assertNotIn("f6eeac7", extracted_sentence)
        self.assertNotIn("ngspice-47", extracted_sentence)
        self.assertIn("The delta includes the change of DUT and any effect "
                      "of the different simulation environments.", text)

    def test_ac_noise_record_points_to_klt_for_other_schematic_corners(self):
        cd_run.set_dut_provenance("extracted")
        text = "\n".join(
            cd_run.post_layout_delta_lines("noise", "ff", 125.0, 0.5))
        self.assertIn("No standalone schematic AC record", text)
        self.assertIn("klt-t1/report-noise.json", text)
        self.assertNotIn("Ratio", text)

    def test_every_graded_corner_has_a_kickback_and_regen_baseline(self):
        """Issue #64: the post-layout campaign differences `kickback` and
        `regen` at every one of DR-005's seven graded PVT corners, so an
        anchor must exist for each -- otherwise a corner run would silently
        emit a bare number instead of a delta."""
        for corner, temp_c in cd_run.GRADED_CORNERS:
            for mode in ("kickback", "regen"):
                with self.subTest(mode=mode, corner=corner, temp_c=temp_c):
                    self.assertIsNotNone(
                        cd_run.baseline_for(mode, corner, temp_c),
                        f"no schematic-level {mode} anchor at "
                        f"{corner}/{temp_c}C",
                    )

    def test_noise_tran_anchors_match_the_committed_schematic_records(self):
        """Issue #89: `noise-tran` had an anchor at tt/27C only, even though
        the issue #41 schematic-level campaign also committed records at
        `ss`/-40C and `ff`/125C. A post-layout run at either corner therefore
        printed the "no committed schematic-level record exists" note while a
        counterpart sat in `records/` -- honest in form, false in fact.

        The anchor set must be exactly the set of corners a schematic-level
        `noise-tran` record was committed at: the three below have one, the
        other four graded points genuinely do not and must keep falling
        through to the "no committed counterpart" path rather than inventing
        a ratio."""
        measured = {("tt", 27.0), ("ss", -40.0), ("ff", 125.0)}
        for corner, temp_c in cd_run.GRADED_CORNERS:
            base = cd_run.baseline_for("noise-tran", corner, temp_c)
            with self.subTest(corner=corner, temp_c=temp_c):
                if (corner, temp_c) in measured:
                    self.assertIsNotNone(
                        base,
                        f"no schematic-level noise-tran anchor at "
                        f"{corner}/{temp_c}C, but a committed record exists",
                    )
                else:
                    self.assertIsNone(
                        base,
                        f"noise-tran anchor at {corner}/{temp_c}C claims a "
                        "schematic-level counterpart that was never run",
                    )

    def test_noise_tran_skew_corners_say_no_counterpart_exists(self):
        """The four graded `noise-tran` corners with no schematic-level
        counterpart must print the note, not a fabricated ratio (issue #89's
        acceptance criterion for the skew-corner records)."""
        cd_run.set_dut_provenance("extracted")
        for corner, temp_c in (
            ("sf", -40.0), ("sf", 125.0), ("fs", -40.0), ("fs", 125.0),
        ):
            with self.subTest(corner=corner, temp_c=temp_c):
                text = "\n".join(cd_run.post_layout_delta_lines(
                    "noise-tran", corner, temp_c, 0.2))
                self.assertIn("No committed schematic-level", text)
                self.assertNotIn("Ratio", text)

    def test_historical_noise_tran_baselines_are_identified_without_deltas(self):
        cd_run.set_dut_provenance("extracted")
        for corner, temp_c, record_id in (
            ("tt", 27, "20261121-091933-4d73da9"),
            ("ss", -40, "20261121-094511-4d73da9"),
            ("ff", 125, "20261121-100659-4d73da9"),
        ):
            with self.subTest(corner=corner):
                text = "\n".join(cd_run.post_layout_delta_lines("noise-tran", corner, temp_c, 0.1))
                self.assertIn(record_id, text)
                self.assertIn("central 90% bootstrap interval", text)
                self.assertNotIn("| Delta | Ratio |", text)

    def test_every_mismatch_corner_has_an_offset_baseline(self):
        """Issue #80: the post-layout `offset` campaign differences all five
        `_mm` mismatch corners at 27 C, so an anchor must exist for each.
        Issue #64's campaign skipped the four non-`tt` corners and the
        anchors were never added; a run without one silently records a bare
        post-layout number instead of the delta issue #57's acceptance
        criteria require."""
        for corner, temp_c in cd_run.OFFSET_GRADED_CORNERS:
            with self.subTest(corner=corner, temp_c=temp_c):
                self.assertIsNotNone(
                    cd_run.baseline_for("offset", corner, temp_c),
                    f"no schematic-level offset anchor at {corner}_mm/"
                    f"{temp_c}C",
                )


class TestKickbackSubsetJustification(unittest.TestCase):
    """Issue #64: the `kickback` record's subset-corner justification used to
    be a fixed string asserting the record measured tt/27C. Running the other
    six graded corners made that a false claim printed into records whose own
    `Corner matrix run` line named a different corner."""

    def test_tt_27c_keeps_the_issue_30_like_for_like_wording(self):
        text = cd_run.kickback_subset_justification("tt", 27.0)
        self.assertIn("20260916-060139-f1eb978", text)
        self.assertIn("like-for-like", text)

    def test_other_corners_do_not_claim_to_have_measured_tt_27c(self):
        for corner, temp_c in cd_run.GRADED_CORNERS:
            if (corner, temp_c) == ("tt", 27.0):
                continue
            with self.subTest(corner=corner, temp_c=temp_c):
                text = cd_run.kickback_subset_justification(corner, temp_c)
                self.assertNotIn("tt/27C", text)
                self.assertNotIn("20260916-060139-f1eb978", text)
                # ...and names the corner it actually ran.
                self.assertIn(f"{corner}/{temp_c:g}C", text)

    def test_tt_85c_names_the_point_without_claiming_graded_coverage(self):
        text = cd_run.kickback_subset_justification("tt", 85.0)
        self.assertIn("tt/85C", text)
        self.assertIn("sim/comparator-decision/README.md", text)
        self.assertNotIn("one of the seven PVT points", text)
        self.assertNotIn("schematic-level counterpart", text)


class _FakeNgspiceDecks:
    """Deterministic stand-in for one `ngspice` invocation, wired in by
    monkeypatching `cd_run._shared._run` (issue #100).

    Every deck's contribution is a pure function of its LOG NAME (and, for
    the decision decks, of the overdrive sign written into the deck's own
    header comment). Supplying the same observations to both paths lets the
    test isolate chunking and persistence from simulator draw variation.

    Writes the same two-vector `wrdata` csv shape `_pickoff_value()` and
    `_decision_from_csv()` read (`time0 v(OUTP) time1 v(OUTN)`), so both
    extractors run their real code against it.
    """

    GAIN_V_PER_V = 50.0
    PICKOFF_INTERCEPT_V = 0.0

    def __init__(self):
        self.calls: list[str] = []

    @staticmethod
    def _unit(name: str) -> float:
        """A stable pseudo-random [0, 1) drawn from the deck name."""
        digest = hashlib.sha256(name.encode()).digest()
        return int.from_bytes(digest[:8], "big") / 2.0 ** 64

    def __call__(self, deck_text: str, scratch_dir: Path, log_name: str) -> str:
        self.calls.append(log_name)
        if log_name.startswith("trncal"):
            return "cal_std=8.6e-04\n"
        if log_name.startswith("injcal"):
            # Extract na from the deck's TRNOISE(na ts 0 0) line so calibration
            # logs reflect the requested per-side and differential amplitudes.
            na = 1e-3
            for line in deck_text.splitlines():
                if "TRNOISE(" in line:
                    na = float(line.split("TRNOISE(", 1)[1].split()[0])
                    break
            side = 0.86 * na
            diff_std = side * math.sqrt(2.0)
            return (
                f"cal_std_p={side:.12g}\n"
                f"cal_std_n={side:.12g}\n"
                f"cal_std_diff={diff_std:.12g}\n"
                f"cal_corr=0.001\n"
            )
        if log_name.startswith("gaincal_"):
            vindiff_mv = float(log_name[len("gaincal_"):-len("mV")])
            diff = self.PICKOFF_INTERCEPT_V + self.GAIN_V_PER_V * vindiff_mv / 1000.0
        elif log_name.startswith("po_"):
            diff = 1e-3 * (2.0 * self._unit(log_name) - 1.0)
        elif log_name.startswith("draw_"):
            diff = 1e-3 * (self._unit(log_name) - 0.5)
        elif log_name.startswith("negctrl_"):
            diff = 2e-4
        elif log_name.startswith("dec_"):
            # Decide with the deck's own overdrive sign, flipped for one seed
            # index in two at the NEGATIVE overdrive, which puts p+ = 1 and
            # p- = 0.5 at two distinct negative overdrives, so
            # these tests exercise the MEASURABLE cross-check branch and not
            # only the degenerate one every committed corner happens to hit.
            negative = "vindiff=-" in deck_text
            sign = -1.0 if negative else 1.0
            if negative and int(log_name.rsplit("_", 1)[1]) % 2 == 1:
                sign = -sign
            diff = 0.5 * sign
        else:
            raise AssertionError(f"unexpected deck {log_name!r}")
        target_s = (cd_run.RESET_NS + cd_run.RESET_TR_NS + cd_run.PICKOFF_NS) * 1e-9
        rows = [(0.0, 0.0), (target_s, diff), (10.0 * target_s, diff)]
        (scratch_dir / f"{log_name}.csv").write_text(
            "".join(f"{t:.12g} {v:.12g} {t:.12g} 0\n" for t, v in rows)
        )
        return f"* fake ngspice log for {log_name}\n"


@contextlib.contextmanager
def _stubbed_noise_tran(fake: _FakeNgspiceDecks):
    """Run `run_noise_tran()`'s real control flow with no PDK and no ngspice.

    Only the three AC/calibration stages are stubbed wholesale (they have
    their own deck-shape tests above); every Monte Carlo deck still goes
    through the real deck builders, the real `_run_many*` batching and the
    real csv extractors, against `fake`.
    """
    preamp = cd_run.NoiseResult(
        differential_rms_v=4.0e-4,
        op_tailp_v=0.9, op_outp1_v=1.18, op_outn1_v=1.18,
        log_text="fake preamp noise log", corner="tt", temp_c=27.0,
        onoise_rms_v=1.2e-3,
    )
    latch = cd_run.LatchNoiseResult(
        gate_differential_rms_v=3.4e-4, op_tail2_v=0.2, log_text="fake latch noise log",
        corner="tt", temp_c=27.0, gate_cm_v=1.18, cl_ff=cd_run.LATCH_NOISE_CL_FF,
        onoise_rms_v=1.4e-2,
    )
    with contextlib.ExitStack() as stack:
        patch = stack.enter_context
        patch(unittest.mock.patch.object(cd_run._shared, "_run", fake))
        patch(unittest.mock.patch.object(cd_run.noise, "run_noise", lambda **kw: preamp))
        patch(unittest.mock.patch.object(
            cd_run.noise_tran, "run_latch_noise", lambda **kw: latch))
        patch(unittest.mock.patch.object(
            cd_run.noise_tran, "run_trnoise_calibration", lambda **kw: 0.86))
        patch(unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise", lambda: FakePdkInfo()))
        yield


def _finish_in_chunks(step):
    """Call `step()` until it stops raising `*CampaignIncomplete`; return
    `(result, invocations)`."""
    for invocations in range(1, 101):
        try:
            return step(), invocations
        except cd_run._shared.CampaignIncomplete:
            continue
    raise AssertionError("chunked campaign never completed")


class TestNoiseTranResumableCampaign(unittest.TestCase):
    """`--resume-dir` / `--chunk-decks`: the chunked, resumable `noise-tran`
    runner (issue #100).

    A full-N (N=128, 4 gaincal + 128 pick-off + 256 decision = 388 decks)
    post-layout corner cannot run as one command on this host -- the
    ~60-minute wall-clock ceiling measured by #89 kills it an order of
    magnitude short, and a killed run produced NOTHING committable. These
    tests pin the two properties that make a sequence of sub-ceiling commands
    a valid substitute for the one command that cannot run: a chunk resumes
    only the decks it has not already done, and the campaign it completes is
    the same campaign an unchunked run would have produced.
    """

    N_PICKOFF = 6
    SEEDS_PER_POINT = 2

    def _campaign(self, **kw):
        return cd_run.run_noise_tran(
            corner="tt", temp_c=27.0, n_pickoff=self.N_PICKOFF,
            seeds_per_point=self.SEEDS_PER_POINT, quiet=True, **kw
        )

    def _expected_deck_names(self) -> list[str]:
        names = [f"gaincal_{v}mV" for v in cd_run.noise_tran.NOISE_TRAN_GAIN_CAL_MV]
        names += [f"po_{i}" for i in range(self.N_PICKOFF)]
        for k in cd_run.NOISE_TRAN_DECIDE_PAIRS:
            for sign in ("+", "-"):
                for i in range(self.SEEDS_PER_POINT):
                    names.append(f"dec_{k:g}_{sign}_{i}".replace(".", "p"))
        return sorted(names)

    @staticmethod
    def _record_inputs(result) -> str:
        """Everything the committed record is a function of, serialized at
        full float precision so the comparison is textual (and so NaN
        compares equal to NaN, which `==` does not).

        Excludes only the raw per-deck ngspice logs -- of which just
        `latch_noise` / `injcal_*` ever reach a record, and those three are
        persisted whole with the campaign's AC/calibration preamble rather
        than re-derived per chunk."""
        fields = {k: v for k, v in dataclasses.asdict(result).items() if k != "logs"}
        return json.dumps(fields, sort_keys=True, default=repr)

    class _RetryFake(_FakeNgspiceDecks):
        """Fails `po_2` on the source grid so it solves only on the retry grid."""

        def __call__(self, deck_text, scratch_dir, log_name):
            if log_name == "po_2":
                for line in deck_text.splitlines():
                    if "TRNOISE(" in line:
                        ts = float(line.split("TRNOISE(", 1)[1].split()[1])
                        if ts == cd_run.noise_tran.NOISE_TRAN_TS:
                            raise RuntimeError("timestep too small")
                        break
            return super().__call__(deck_text, scratch_dir, log_name)

    def _chunked_retry_campaign(self, resume_dir):
        fake = self._RetryFake()
        with _stubbed_noise_tran(fake):
            # 8 decks = 4 gaincal + po_0..po_3: the retry happens in chunk 1.
            with self.assertRaises(cd_run.NoiseTranCampaignIncomplete):
                self._campaign(resume_dir=resume_dir, chunk_decks=8)
        return fake

    def test_interval_provenance_survives_a_resumed_campaign(self):
        """EE F3: the invocation that writes the record retried nothing, yet
        the record must still say po_2 was retried -- never "none"."""
        with tempfile.TemporaryDirectory(prefix="noise-tran-prov-") as tmp:
            resume_dir = Path(tmp)
            self._chunked_retry_campaign(resume_dir)
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                result = self._campaign(resume_dir=resume_dir)
            line = result.interval_provenance
            self.assertIn("po_2", line)
            self.assertIn("1 of", line)
            self.assertNotIn("none was retried", line)

    def test_interval_provenance_says_none_only_when_every_deck_is_recorded_unretried(self):
        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            result = self._campaign()
        self.assertIn("none was retried", result.interval_provenance)
        with tempfile.TemporaryDirectory(prefix="noise-tran-prov-ok-") as tmp:
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                result = self._campaign(resume_dir=Path(tmp))
            self.assertIn("none was retried", result.interval_provenance)

    def test_interval_provenance_is_unknown_for_a_deck_without_a_recorded_grid(self):
        with tempfile.TemporaryDirectory(prefix="noise-tran-prov-unk-") as tmp:
            resume_dir = Path(tmp)
            self._chunked_retry_campaign(resume_dir)
            deck_file = resume_dir / "decks" / "po_0.json"
            blob = json.loads(deck_file.read_text())
            del blob["retried"]
            deck_file.write_text(json.dumps(blob))
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                result = self._campaign(resume_dir=resume_dir)
            line = result.interval_provenance
            self.assertIn("unknown", line)
            self.assertIn("po_0", line)
            self.assertNotIn("none was retried", line)

    def test_latch_noise_is_anchored_at_the_symmetric_preamp_output_cm(self):
        """EE F2: the steering-gate anchor is 0.5*(op_outp1_v + op_outn1_v)."""
        seen = {}
        orig = cd_run.noise_tran.run_latch_noise

        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            latch = cd_run.noise_tran.run_latch_noise(corner="tt", temp_c=27.0, gate_cm_v=1.0)
            asym = cd_run.NoiseResult(
                differential_rms_v=4.0e-4, op_tailp_v=0.9, op_outp1_v=1.10,
                op_outn1_v=1.30, log_text="asym", corner="tt", temp_c=27.0,
                onoise_rms_v=1.2e-3)

            def spy(**kw):
                seen.update(kw)
                return latch

            with unittest.mock.patch.object(cd_run.noise, "run_noise", lambda **kw: asym), \
                    unittest.mock.patch.object(cd_run.noise_tran, "run_latch_noise", spy):
                self._campaign()
        self.assertAlmostEqual(seen["gate_cm_v"], 1.20)

    def test_resuming_from_a_partial_scratch_dir_runs_only_the_missing_decks(self):
        with tempfile.TemporaryDirectory(prefix="noise-tran-resume-") as tmp:
            resume_dir = Path(tmp)
            first_fake = _FakeNgspiceDecks()
            with _stubbed_noise_tran(first_fake):
                with self.assertRaises(cd_run.NoiseTranCampaignIncomplete) as caught:
                    self._campaign(resume_dir=resume_dir, chunk_decks=5)
            first = [c for c in first_fake.calls if not c.startswith("injcal")]
            self.assertEqual(len(first), 5, "the chunk budget was not honoured")
            self.assertEqual(caught.exception.completed, 5)
            self.assertEqual(caught.exception.total, len(self._expected_deck_names()))

            second_fake = _FakeNgspiceDecks()
            with _stubbed_noise_tran(second_fake):
                result = self._campaign(resume_dir=resume_dir)
            second = second_fake.calls

            # No deck ran twice, the union is the whole campaign, and the
            # AC/calibration preamble (the `injcal_*` decks) was resumed too.
            self.assertEqual(sorted(set(first) & set(second)), [])
            self.assertEqual(sorted(set(first) | set(second)), self._expected_deck_names())
            self.assertEqual([c for c in second if c.startswith("injcal")], [])
            self.assertEqual(len(result.pickoff_diffs), self.N_PICKOFF)

    def test_a_resumed_campaign_matches_an_unchunked_run_at_the_same_n(self):
        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            unchunked = self._campaign()

        with tempfile.TemporaryDirectory(prefix="noise-tran-equiv-") as tmp:
            def chunk():
                with _stubbed_noise_tran(_FakeNgspiceDecks()):
                    return self._campaign(resume_dir=Path(tmp), chunk_decks=3)
            chunked, invocations = _finish_in_chunks(chunk)
        self.assertGreater(invocations, 1, "the campaign was not actually chunked")
        self.assertEqual(self._record_inputs(unchunked), self._record_inputs(chunked))
        self.assertEqual(
            cd_run.two_statistics_line(unchunked), cd_run.two_statistics_line(chunked),
        )
        # The cross-check really was measurable, so this compared the full
        # record shape and not just its degenerate branch.
        self.assertEqual(chunked.sigma_decision_mv, chunked.sigma_decision_mv)

    def test_a_jobs_2_campaign_matches_a_jobs_1_run_at_the_same_n(self):
        # Issue #269: the Monte Carlo batches route through
        # `_run_many_ts_retry(batch, scratch_dir, jobs)`, whose parallel
        # branch used to raise NameError on the first batch for any
        # `--jobs N>1`. A jobs=2 campaign must complete and produce the
        # same record the sequential default produces -- which decks ran
        # in which thread must not change what a deck contributes.
        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            serial = self._campaign()
        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            parallel = self._campaign(jobs=2)
        self.assertEqual(self._record_inputs(serial), self._record_inputs(parallel))
        self.assertEqual(
            cd_run.two_statistics_line(serial), cd_run.two_statistics_line(parallel),
        )

    def test_an_interrupted_chunk_writes_no_record_and_leaves_a_resumable_dir(self):
        argv = [
            "noise-tran", "--n", str(self.N_PICKOFF),
            "--seeds-per-point", str(self.SEEDS_PER_POINT), "--quiet", "--record",
        ]
        written: list[tuple] = []

        def _fake_writer(*args, **kwargs):
            written.append(args)
            return Path("records/fake.md")

        with tempfile.TemporaryDirectory(prefix="noise-tran-nokill-") as tmp:
            with _stubbed_noise_tran(_FakeNgspiceDecks()), unittest.mock.patch.object(
                cd_run.noise_tran, "write_noise_tran_evidence", _fake_writer,
            ):
                rc = cd_run.main(argv + ["--resume-dir", tmp, "--chunk-decks", "5"])
            self.assertEqual(rc, cd_run.NOISE_TRAN_INCOMPLETE_EXIT)
            self.assertEqual(written, [], "an incomplete campaign wrote a record")
            self.assertTrue((Path(tmp) / "campaign.json").is_file())
            self.assertEqual(len(list((Path(tmp) / "decks").glob("*.json"))), 5)

            with _stubbed_noise_tran(_FakeNgspiceDecks()), unittest.mock.patch.object(
                cd_run.noise_tran, "write_noise_tran_evidence", _fake_writer,
            ):
                rc = cd_run.main(argv + ["--resume-dir", tmp])
            self.assertEqual(rc, 0)
            self.assertEqual(len(written), 1, "the completed campaign wrote no record")

    def test_re_invoking_a_complete_campaign_re_runs_nothing(self):
        with tempfile.TemporaryDirectory(prefix="noise-tran-complete-") as tmp:
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                first = self._campaign(resume_dir=Path(tmp))
            again = _FakeNgspiceDecks()
            with _stubbed_noise_tran(again):
                second = self._campaign(resume_dir=Path(tmp))
            self.assertEqual(again.calls, [])
            self.assertEqual(self._record_inputs(first), self._record_inputs(second))

    def test_a_scratch_dir_from_a_different_campaign_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="noise-tran-mismatch-") as tmp:
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                with self.assertRaises(cd_run.NoiseTranCampaignIncomplete):
                    self._campaign(resume_dir=Path(tmp), chunk_decks=2)
            for changed in (
                {"n_pickoff": self.N_PICKOFF + 2},
                {"seeds_per_point": self.SEEDS_PER_POINT + 1},
                {"corner": "ss"},
                {"temp_c": -40.0},
            ):
                with self.subTest(**changed):
                    kw = dict(
                        corner="tt", temp_c=27.0, n_pickoff=self.N_PICKOFF,
                        seeds_per_point=self.SEEDS_PER_POINT, quiet=True,
                        resume_dir=Path(tmp),
                    )
                    kw.update(changed)
                    with _stubbed_noise_tran(_FakeNgspiceDecks()):
                        with self.assertRaises(RuntimeError) as caught:
                            cd_run.run_noise_tran(**kw)
                    self.assertIn("DIFFERENT campaign", str(caught.exception))

    def test_chunking_without_a_resume_dir_is_refused(self):
        with _stubbed_noise_tran(_FakeNgspiceDecks()):
            with self.assertRaises(ValueError):
                self._campaign(chunk_decks=4)


def _wrdata_text(rows: list[tuple], n_vectors: int) -> str:
    """Synthesize an ngspice `wrdata` file: ngspice repeats the time column
    once per vector (`time0 a time1 b time2 c`), which is exactly what
    `toolchain.read_wrdata_csv` parses. Each row carries the time plus
    `n_vectors` values."""
    lines = []
    for row in rows:
        assert len(row) == n_vectors + 1, row
        cols = [f"{row[0]:.9g} {row[i + 1]:.9g}" for i in range(n_vectors)]
        lines.append(" ".join(cols))
    return "\n".join(lines) + "\n"


def _decision_rows(
    *, settle_sign: int, cross_ns: float | None,
    eval_start_ns: float = 5.1, t_end_ns: float = 45.0, step_ns: float = 0.1,
    with_clk: bool = False,
) -> list[tuple]:
    """Synthetic reset->evaluate rows. Before `eval_start_ns` both outputs
    sit at the reset level (equal outputs, no difference). After it, the
    difference ramps linearly to `settle_sign * 1.2 V` reaching the
    DECIDE_THRESHOLD_V crossing exactly `cross_ns` after the evaluate edge
    (so the crossing time is assertable), or -- `settle_sign=0` /
    `cross_ns=None` -- never separates at all (a non-decision).

    Rows carry the clock vector too when `with_clk` (the `regen` deck's
    `wrdata v(CLK) v(OUTP) v(OUTN)` shape); the `offset-bisect` deck
    writes OUTP/OUTN only."""
    rows: list[tuple] = []
    threshold = cd_run.DECIDE_THRESHOLD_V
    n = int(round((t_end_ns) / step_ns))
    for i in range(n + 1):
        t_ns = i * step_ns
        if t_ns < eval_start_ns or settle_sign == 0 or cross_ns is None:
            diff = 0.0
        else:
            slope = threshold / cross_ns
            diff = settle_sign * min(slope * (t_ns - eval_start_ns), 1.2)
        outp, outn = 0.9 + diff / 2, 0.9 - diff / 2
        if with_clk:
            rows.append((t_ns * 1e-9, 0.0 if t_ns < eval_start_ns else 1.8, outp, outn))
        else:
            rows.append((t_ns * 1e-9, outp, outn))
    return rows


class TestDecisionClassification(unittest.TestCase):
    """`_classify_decision` -- the issue #66 polarity split. `regen`'s old
    criterion was sign-corrected, so a wrong-polarity decision and a genuine
    non-decision both read `UNRESOLVED`; these tests pin the three-way
    outcome (resolved / wrong-polarity / non-decision) and the
    evaluate-relative crossing time of whichever sign crossed."""

    def _classify(self, rows, expected_sign):
        t = [r[0] for r in rows]; outp = [r[2] for r in rows]; outn = [r[3] for r in rows]
        return cd_run._classify_decision(
            t, outp, outn, evaluate_start_ns=5.1, expected_sign=expected_sign,
        )

    def test_expected_sign_crossing_is_resolved_with_crossing_time(self):
        outcome, cross_ns = self._classify(
            _decision_rows(settle_sign=+1, cross_ns=2.0, with_clk=True), +1.0)
        self.assertEqual(outcome, "resolved")
        self.assertAlmostEqual(cross_ns, 2.0, delta=0.2)

    def test_opposite_sign_crossing_is_wrong_polarity(self):
        outcome, cross_ns = self._classify(
            _decision_rows(settle_sign=-1, cross_ns=1.5, with_clk=True), +1.0)
        self.assertEqual(outcome, "wrong-polarity")
        self.assertAlmostEqual(cross_ns, 1.5, delta=0.2)

    def test_no_crossing_is_non_decision(self):
        outcome, cross_ns = self._classify(
            _decision_rows(settle_sign=0, cross_ns=None, with_clk=True), +1.0)
        self.assertEqual(outcome, "non-decision")
        self.assertIsNone(cross_ns)

    def test_pre_evaluate_window_samples_are_ignored(self):
        # A pre-evaluate separation (an unphysical reset-phase glitch, but
        # exactly what the old loop's `tt < evaluate_start_ns` guard skipped)
        # must not classify the point: only crossings AFTER the evaluate
        # edge count.
        rows = [
            (t - 4.0e-9, clk, 1.4, 0.4) if t < 4.5e-9 else (t, clk, outp, outn)
            for t, clk, outp, outn
            in _decision_rows(settle_sign=0, cross_ns=None, with_clk=True)
        ]
        outcome, _ = self._classify(rows, +1.0)
        self.assertEqual(outcome, "non-decision")

    def test_expected_sign_negative_resolves_negative_difference(self):
        # A negative-vindiff regen point expects sign(outp-outn) < 0; the
        # classifier must follow the EXPECTED sign, not hardcode +.
        outcome, cross_ns = self._classify(
            _decision_rows(settle_sign=-1, cross_ns=3.0, with_clk=True), -1.0)
        self.assertEqual(outcome, "resolved")
        self.assertAlmostEqual(cross_ns, 3.0, delta=0.2)


class TestRegenSweepPolarity(unittest.TestCase):
    """`run_regen_sweep` labels each point resolved / wrong-polarity /
    non-decision, against a fake comparator with a known decision flip
    (the exact shape issue #66 measured post-layout at `ss`/-40C: small
    positive overdrives decide the WRONG way)."""

    FLIP_MV = 12.0

    @staticmethod
    def _regen_probe_mv(name: str) -> float:
        # `regen_<v>mV` with "-" -> "neg" and "." -> "p" (run_regen_sweep's
        # own naming), parsed back.
        body = name.removeprefix("regen_").removesuffix("mV")
        sign = 1.0
        if body.startswith("neg"):
            sign, body = -1.0, body[3:]
        return sign * float(body.replace("p", "."))

    def _fake_run_many(self, jobs, scratch_dir, workers=1):
        out = {}
        for name, _deck in jobs:
            v = self._regen_probe_mv(name)
            # wrong side of the flip -> settles the wrong way (fast); right
            # side -> settles correctly; exactly on it -> non-decision.
            if abs(v - self.FLIP_MV) < 1e-9:
                rows = _decision_rows(settle_sign=0, cross_ns=None, with_clk=True)
            elif v > self.FLIP_MV:
                rows = _decision_rows(settle_sign=+1, cross_ns=0.5, with_clk=True)
            else:
                rows = _decision_rows(settle_sign=-1, cross_ns=2.0, with_clk=True)
            (Path(scratch_dir) / f"{name}.csv").write_text(_wrdata_text(rows, 3))
            out[name] = f"fake log {name}"
        return out

    def test_outcomes_follow_the_flip(self):
        with unittest.mock.patch.object(cd_run._shared, "_run_many", self._fake_run_many):
            with unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise"):
                points = cd_run.run_regen_sweep(quiet=True)
        by_v = {p.vindiff_mv: p for p in points}
        self.assertEqual(by_v[-10.0].outcome, "resolved")          # below flip, - sign expected
        self.assertAlmostEqual(by_v[-10.0].regen_time_ns, 2.0, places=6)  # the crossing time is kept
        self.assertEqual(by_v[+5.0].outcome, "wrong-polarity")     # 0 < 5 < flip
        self.assertEqual(by_v[+10.0].outcome, "wrong-polarity")
        self.assertEqual(by_v[+20.0].outcome, "resolved")
        self.assertEqual(by_v[+50.0].outcome, "resolved")

    def test_a_sweep_with_a_wrong_polarity_point_fails_the_cli(self):
        """Issue #526, end to end through the real classifier: every point
        of this sweep has a crossing time and the +50 mV point resolves,
        but the five points below the flip decide the wrong way -- so the
        CLI must exit 1, agreeing with the INCOMPLETE its record states."""
        with unittest.mock.patch.object(cd_run._shared, "_run_many", self._fake_run_many), \
                unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise"), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = cd_run.main(["regen", "--quiet"])
        self.assertEqual(rc, 1)


class TestRegenOutcomeGates(unittest.TestCase):
    """Issue #526: the two `regen` gates that consume a point's crossing
    time read the classified outcome instead. #66 kept the crossing time of
    an opposite-sign crossing as diagnostic evidence, so a `wrong-polarity`
    point HAS a time: the CLI exit status (which read `regen_time_ns is
    None`) exited 0, and the +50 mV post-layout timing reference (which read
    `regen_time_ns is not None`) handed that opposite-sign time to the delta
    helper -- for a sweep whose own record says INCOMPLETE, because the
    record already graded on outcome.

    `TABLE` is the issue's own table, one synthetic +50 mV point per row:
    (outcome, crossing time, CLI exit, record overall, sent to the delta
    helper)."""

    TABLE = (
        ("resolved", 1.0, 0, "PASS", True),
        ("wrong-polarity", 1.0, 1, "INCOMPLETE", False),
        ("non-decision", None, 1, "INCOMPLETE", False),
    )

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    @staticmethod
    def _point(vindiff_mv, outcome, cross_ns):
        return cd_run.regen.RegenPoint(
            vindiff_mv=vindiff_mv, regen_time_ns=cross_ns, log_text="",
            outcome=outcome,
        )

    def _cli_exit(self, points):
        with unittest.mock.patch.object(cd_run.regen, "run_regen_sweep", return_value=points):
            with contextlib.redirect_stdout(io.StringIO()):
                return cd_run.main(["regen", "--quiet"])

    def _record(self, points):
        """Render the regen record as an `--dut extracted` run at `tt`/27C
        (a corner with a committed schematic baseline), record plumbing
        mocked out. Returns the writer's text and the delta helper as a
        wrapping spy, so a test asserts both what the record says and what
        it was handed."""
        regen = cd_run.regen
        captured = {}

        def fake_finalize(lines, *a, **k):
            captured["lines"] = lines
            return Path("unused")

        with contextlib.ExitStack() as stack:
            patch = stack.enter_context
            patch(unittest.mock.patch.object(
                regen, "_begin_dut_record",
                lambda kind: (FakePdkInfo(), "rec", "sha", Path("r.md"), Path("c"))))
            patch(unittest.mock.patch.object(regen, "_record_header", lambda rid: []))
            patch(unittest.mock.patch.object(regen, "_finalize_record", fake_finalize))
            patch(unittest.mock.patch.object(regen.evidence, "write_new_text", lambda *a, **k: None))
            delta = patch(unittest.mock.patch.object(
                regen, "post_layout_delta_lines", wraps=regen.post_layout_delta_lines))
            cd_run.set_dut_provenance("extracted")
            regen.write_regen_evidence(points, "tt", 27.0)
        return "\n".join(captured["lines"]), delta

    def test_cli_exit_follows_the_classified_outcome(self):
        """The wrong-polarity row is the one the old time-presence test got
        wrong: it has a crossing time, and must still exit 1."""
        for outcome, cross_ns, exit_code, _, _ in self.TABLE:
            with self.subTest(outcome=outcome):
                rc = self._cli_exit([self._point(50.0, outcome, cross_ns)])
                self.assertEqual(rc, exit_code)

    def test_record_overall_and_delta_reference_follow_the_outcome(self):
        for outcome, cross_ns, exit_code, overall, sent in self.TABLE:
            with self.subTest(outcome=outcome):
                text, delta = self._record([self._point(50.0, outcome, cross_ns)])
                self.assertIn(
                    f"**Overall**: {overall} ({1 if exit_code == 0 else 0}/1 points resolved",
                    text)
                self.assertEqual(delta.called, sent)

    def test_wrong_polarity_row_keeps_the_opposite_sign_crossing_time(self):
        """Withholding the opposite-sign crossing from the delta reference
        must not drop it from the record: it is the evidence for the label."""
        text, delta = self._record([self._point(50.0, "wrong-polarity", 1.0)])
        self.assertIn(
            "| +50.00 | 1.0000 (opposite-sign crossing) | WRONG-POLARITY |", text)
        self.assertNotIn("## Post-layout delta", text)
        self.assertFalse(delta.called)

    def test_mixed_sweep_exits_1_but_still_reports_its_valid_reference_delta(self):
        """A mixed sweep's record carries what was measured -- every
        wrong-polarity row, the resolved count and the delta against the
        valid +50 mV reference -- and interprets none of it (issue #532).
        Here the times FALL from 1 mV to 0.5 mV (3.04 -> 2.66 ns) and both
        points decided the wrong way, so "the monotonic growth from 50mV to
        0.5mV above" would contradict the rows it follows."""
        points = [
            self._point(50.0, "resolved", 0.5325),
            self._point(5.0, "resolved", 1.1),
            self._point(1.0, "wrong-polarity", 3.04),
            self._point(0.5, "wrong-polarity", 2.66),
        ]
        self.assertEqual(self._cli_exit(points), 1)
        text, delta = self._record(points)
        self.assertIn("- **Overall**: INCOMPLETE (2/4 points resolved", text)
        self.assertIn("2 WRONG-POLARITY, 0 NON-DECISION", text)
        for row in (
            "| +1.00 | 3.0400 (opposite-sign crossing) | WRONG-POLARITY |",
            "| +0.50 | 2.6600 (opposite-sign crossing) | WRONG-POLARITY |",
        ):
            self.assertIn(row, text)
        self.assertEqual(delta.call_args.args, ("regen", "tt", 27.0, 0.5325))
        self.assertIn("| 0.4025 ns | 0.5325 ns | +0.1300 ns | 1.323x |", text)
        narrative = text.split("| +50.00 | 0.5325 | OK |\n\n", 1)[1].split("\n\n", 1)[0]
        self.assertIn("grows roughly as `ln(V_decided/Vindiff)`", narrative)
        for observed in ("monotonic", "above"):
            self.assertNotIn(observed, narrative)

    def test_resolved_point_without_a_usable_time_is_not_the_reference(self):
        """A `resolved` label with a non-finite time is not a timing
        reference: differencing it would write a NaN delta into evidence."""
        for cross_ns in (float("nan"), float("inf")):
            with self.subTest(cross_ns=cross_ns):
                text, delta = self._record([self._point(50.0, "resolved", cross_ns)])
                self.assertNotIn("## Post-layout delta", text)
                self.assertFalse(delta.called)


class TestOffsetBisectDeck(unittest.TestCase):
    """The issue #66 `offset-bisect` deck: same stimulus shape as `regen`,
    but a longer evaluate window (near the flip the latch regenerates
    slowly, and the bisection must not misread a slow correct decision as
    a flip), and OUTP/OUTN only (no CLK vector needed)."""

    def setUp(self):
        self.info = FakePdkInfo()
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    def _deck(self, vindiff_mv=3.25):
        return cd_run._offset_bisect_deck(self.info, "ss", -40.0, vindiff_mv, "probe")

    def test_uses_the_longer_evaluate_window(self):
        deck = self._deck()
        tstop = cd_run.RESET_NS + cd_run.RESET_TR_NS + cd_run.BISECT_EVALUATE_NS
        self.assertIn(f"tran 0.005n {tstop}n", deck)
        self.assertGreater(
            cd_run.BISECT_EVALUATE_NS, cd_run.EVALUATE_NS,
            "the bisection window must be longer than regen's, or slow "
            "near-flip decisions would misclassify",
        )

    def test_clock_pulse_width_matches_the_window(self):
        # The PULSE width must be the bisect window, so exactly ONE
        # evaluate edge occurs inside the transient (the regen convention).
        deck = self._deck()
        expected = (
            f"PULSE(0 {{vdd_val}} {cd_run.RESET_NS}n {cd_run.RESET_TR_NS}n "
            f"{cd_run.RESET_TR_NS}n {cd_run.BISECT_EVALUATE_NS}n"
        )
        self.assertIn(expected, deck)

    def test_input_split_is_centered_on_vcm(self):
        deck = self._deck(vindiff_mv=4.0)
        self.assertIn(f"dc {cd_run.VCM + 0.002}", deck)
        self.assertIn(f"dc {cd_run.VCM - 0.002}", deck)

    def test_includes_dut_lines_verbatim(self):
        deck = self._deck()
        self.assertIn(cd_run.DUT_FRAGMENT.read_text(), deck)

    def test_extracted_dut_inlines_the_extracted_fragment(self):
        cd_run.set_dut_provenance("extracted")
        deck = self._deck()
        self.assertIn(cd_run.PEX_FRAGMENT.read_text(), deck)
        self.assertIn("vsubs", deck)

    def test_wrdata_has_both_output_nodes(self):
        self.assertIn("wrdata probe.csv v(OUTP) v(OUTN)", self._deck())


class TestOffsetBisectSearch(unittest.TestCase):
    """`run_offset_bisect` against fake comparators with known decision
    structure: the two edge bisections must converge to the flip within
    the stated tolerance, bracket-expand past a wrong initial guess,
    collapse to ~0 on the symmetric fragment (the negative control), and
    report a measured NON-DECISION BAND as a band -- not pretend a single
    flip exists inside it."""

    def _run_with_fake(self, flip_mv, *, bracket_start=None, dead_band=None,
                       timeout_band=None):
        calls = []

        def fake_run_many(jobs, scratch_dir, workers=1):
            out = {}
            t_end = cd_run.RESET_NS + cd_run.RESET_TR_NS + cd_run.BISECT_EVALUATE_NS
            for name, _deck in jobs:
                v = cd_run._bisect_probe_mv(name)
                calls.append(v)
                if timeout_band is not None and timeout_band[0] <= v <= timeout_band[1]:
                    raise RuntimeError(
                        "ngspice timed out after 120s running "
                        f"{name}.spice (last output:\n)"
                    )
                if dead_band is not None and dead_band[0] <= v <= dead_band[1]:
                    rows = _decision_rows(settle_sign=0, cross_ns=None, t_end_ns=t_end)
                elif v > flip_mv:
                    rows = _decision_rows(settle_sign=+1, cross_ns=1.0, t_end_ns=t_end)
                else:
                    rows = _decision_rows(settle_sign=-1, cross_ns=2.0, t_end_ns=t_end)
                (Path(scratch_dir) / f"{name}.csv").write_text(_wrdata_text(rows, 2))
                out[name] = f"fake log {name}"
            return out

        kwargs = {"quiet": True}
        if bracket_start is not None:
            kwargs["bracket_start_mv"] = bracket_start
        with unittest.mock.patch.object(cd_run._shared, "_run_many", fake_run_many):
            with unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise"):
                result = cd_run.run_offset_bisect(corner="tt", temp_c=27.0, **kwargs)
        return result, calls

    def test_converges_to_a_positive_flip(self):
        result, _ = self._run_with_fake(flip_mv=12.0)
        self.assertTrue(result.converged)
        self.assertLessEqual(result.band_mv, cd_run.BISECT_TOL_MV)
        self.assertLessEqual(abs(result.flip_mv - 12.0), cd_run.BISECT_TOL_MV)
        self.assertLessEqual(result.wrong_edge_bracket[0], 12.0)
        self.assertGreaterEqual(result.resolved_edge_bracket[1], 12.0)

    def test_bracket_expands_past_a_too_small_initial_guess(self):
        # flip outside the default +/-10 mV start: the +10 mV probe decides
        # the wrong way, so the high end must expand until it resolves.
        result, calls = self._run_with_fake(flip_mv=14.0)
        self.assertTrue(result.converged)
        self.assertLessEqual(result.band_mv, cd_run.BISECT_TOL_MV)
        self.assertLessEqual(abs(result.flip_mv - 14.0), cd_run.BISECT_TOL_MV)
        self.assertIn(20.0, calls, "the bracket must have expanded to +20 mV")

    def test_negative_flip_is_bracketed_by_expanding_low(self):
        result, calls = self._run_with_fake(flip_mv=-25.0)
        self.assertTrue(result.converged)
        self.assertLessEqual(abs(result.flip_mv - (-25.0)), cd_run.BISECT_TOL_MV)
        self.assertIn(-40.0, calls)

    def test_symmetric_fragment_collapses_to_zero(self):
        # The symmetric-fragment shape: at exactly vindiff=0 the comparator
        # is ideally metastable (a non-decision). Both edge bisections must
        # converge to it from either side -- the negative control.
        result, _ = self._run_with_fake(flip_mv=0.0, dead_band=(0.0, 0.0))
        self.assertTrue(result.converged)
        self.assertLessEqual(result.band_mv, cd_run.BISECT_TOL_MV)
        self.assertAlmostEqual(result.flip_mv, 0.0, delta=cd_run.BISECT_TOL_MV)

    def test_dead_band_is_reported_as_a_band_not_a_flip(self):
        # The shape the ss/-40C post-layout re-run found: wrong-polarity
        # below 2 mV, NO decision from 2 to 12 mV, resolved above 12 mV.
        # The result must carry the band's measured edges, not a flip.
        result, _ = self._run_with_fake(flip_mv=12.0, dead_band=(2.0, 12.0))
        self.assertTrue(result.converged)
        self.assertGreater(result.band_mv, cd_run.BISECT_TOL_MV)
        self.assertAlmostEqual(result.wrong_edge_mv, 2.0, delta=cd_run.BISECT_TOL_MV)
        self.assertAlmostEqual(result.resolved_edge_mv, 12.0, delta=cd_run.BISECT_TOL_MV)
        self.assertAlmostEqual(result.band_mv, 10.0, delta=2 * cd_run.BISECT_TOL_MV)

    def test_unbracketable_flip_raises(self):
        # flip beyond the bracket ceiling: honest failure, no result.
        with self.assertRaises(RuntimeError):
            self._run_with_fake(flip_mv=1e6)

    def test_solver_floor_stops_the_edge_without_fabricating(self):
        # The numerically balanced latch: probes too close to the flip
        # exhaust the solver's wall-clock budget. The edge bisection must
        # STOP there (recorded as a timeout probe, bracket left as-is),
        # never classifying the probe as a circuit outcome.
        result, _ = self._run_with_fake(flip_mv=0.0, timeout_band=(-0.5, 0.5))
        self.assertTrue(result.solver_floor_hit)
        self.assertFalse(result.converged)
        # The timeout probe is recorded as a timeout, not an outcome.
        self.assertIn((0.0, "timeout"), result.probes)
        # Both edges' brackets still bound the flip.
        self.assertLessEqual(result.wrong_edge_bracket[0], 0.0)
        self.assertGreaterEqual(result.wrong_edge_bracket[1], 0.0)
        self.assertLessEqual(result.resolved_edge_bracket[0], 0.0)
        self.assertGreaterEqual(result.resolved_edge_bracket[1], 0.0)

    def test_non_timeout_solver_failure_propagates(self):
        # A nonzero ngspice exit is a real error, not a floor hit.
        def fake_run_many(jobs, scratch_dir, workers=1):
            raise RuntimeError("ngspice exited 1 running x.spice")
        with unittest.mock.patch.object(cd_run._shared, "_run_many", fake_run_many):
            with unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise"):
                with self.assertRaises(RuntimeError):
                    cd_run.run_offset_bisect(corner="tt", temp_c=27.0, quiet=True)

    def test_probe_names_round_trip(self):
        # Names quantize to microvolts (by design -- that is ~1000x finer
        # than BISECT_TOL_MV), so round-trip to that resolution, not exactly.
        for v in (0.0, 10.0, -10.0, 12.34375, -0.05, 160.0):
            name = cd_run._bisect_probe_name(v)
            self.assertTrue(name.startswith("bisect_"))
            self.assertNotIn("-", name, "job names must not carry a raw minus sign")
            self.assertAlmostEqual(
                cd_run._bisect_probe_mv(name), v, delta=1e-3)


class TestPowerIntegration(unittest.TestCase):
    """`power` windowing against analytically known waveforms (issue #134)."""

    VDD = 1.8
    P = 10e-9
    DUTY = 0.5
    I_EVAL = 200e-6   # A drawn during evaluate
    I_RST = 50e-6     # A drawn during reset
    N = 6

    def _wave(self, startup_extra=0.0, sign=-1.0):
        # Piecewise-constant square current with samples ON each edge so the
        # trapezoid rule is exact. Period k starts at t0 + k*P, t0 = P.
        eps = 1e-15
        t, i = [0.0], [sign * self.I_RST]
        for k in range(self.N + 1):
            a = self.P * (1 + k)
            extra = startup_extra if k == 0 else 0.0
            mid = a + self.DUTY * self.P
            for tt, v in ((a, self.I_RST), (a + eps, self.I_EVAL + extra),
                          (mid, self.I_EVAL + extra), (mid + eps, self.I_RST)):
                t.append(tt)
                i.append(sign * v)
        return t, i

    def _run(self, **kw):
        t, i = self._wave(**{k: kw.pop(k) for k in ("startup_extra", "sign") if k in kw})
        return cd_run.power.analyze_power(
            t, i, t0_s=self.P, period_s=self.P, duty=self.DUTY, n_periods=self.N,
            settle=kw.pop("settle", 2), **kw)

    def test_energies_match_analytic_values(self):
        r = self._run()
        e_eval = self.VDD * self.I_EVAL * self.DUTY * self.P
        e_rst = self.VDD * self.I_RST * (1 - self.DUTY) * self.P
        self.assertAlmostEqual(r.mean_eval_j / e_eval, 1.0, places=6)
        self.assertAlmostEqual(r.mean_reset_j / e_rst, 1.0, places=6)
        self.assertAlmostEqual(r.mean_energy_j / (e_eval + e_rst), 1.0, places=6)
        self.assertAlmostEqual(r.average_power_w, (e_eval + e_rst) / self.P, delta=1e-12)
        self.assertEqual(r.problems, [])

    def test_negative_control_sign_error_detected(self):
        r = self._run(sign=+1.0)
        self.assertTrue(any(p.startswith("SIGN") for p in r.problems))

    def test_negative_control_window_error_detected(self):
        # A window shifted half a duty off the edges mis-splits reset/eval:
        # the analytic split no longer matches.
        t, i = self._wave()
        shifted = cd_run.power.analyze_power(
            t, i, t0_s=self.P + 0.25 * self.P, period_s=self.P, duty=self.DUTY,
            n_periods=self.N - 1, settle=1)
        e_eval = self.VDD * self.I_EVAL * self.DUTY * self.P
        self.assertGreater(abs(shifted.mean_eval_j / e_eval - 1.0), 0.1)

    def test_startup_energy_flagged_without_settling_exclusion(self):
        self.assertEqual(self._run(startup_extra=300e-6, settle=1).problems, [])
        r = self._run(startup_extra=300e-6, settle=0)
        self.assertTrue(any(p.startswith("CONVERGENCE") for p in r.problems))

    def test_window_outside_samples_is_refused(self):
        with self.assertRaises(ValueError):
            cd_run.power.integrate([0.0, 1.0], [1.0, 1.0], 0.0, 2.0)

    def test_deck_has_clock_loads_and_supply_probe(self):
        deck = cd_run.power._power_deck(
            FakePdkInfo(), "tt", 27.0, "x", period_ns=10.0, duty=0.5,
            vindiff_mv=10.0, cload_ff=10.0, n_periods=8)
        self.assertIn("PULSE(0 {vdd_val} 10.0n", deck)
        self.assertIn("Cloadp OUTP 0 10.0f", deck)
        self.assertIn("wrdata x.csv i(Vdd)", deck)

    def _record_lines(self, results):
        """Render the power record with the record plumbing mocked out and
        return the bullet lines the writer emitted."""
        power = cd_run.power
        captured = {}

        def fake_finalize(lines, *a, **k):
            captured["lines"] = lines
            return Path("unused")

        with contextlib.ExitStack() as stack:
            patch = stack.enter_context
            patch(unittest.mock.patch.object(
                power, "_begin_dut_record",
                lambda kind: (FakePdkInfo(), "rec", "sha", Path("r.md"), Path("c"))))
            patch(unittest.mock.patch.object(power, "_record_header", lambda rid: []))
            patch(unittest.mock.patch.object(power, "_finalize_record", fake_finalize))
            patch(unittest.mock.patch.object(power.evidence, "write_new_text", lambda *a, **k: None))
            power.write_power_evidence(results)
        return captured["lines"]

    def test_record_states_only_the_coverage_and_conditions_it_ran(self):
        # Issue #414 review / #423: the record must derive its coverage and
        # clock / stimulus / load from the results, not hardcode them.
        r = self._run(vindiff_mv=25.0, cload_ff=40.0)
        text = "\n".join(self._record_lines([r]))
        self.assertIn("**Corner matrix run**: tt/27.0C", text)
        self.assertIn("1 PVT point(s) run", text)
        self.assertNotIn("three anchors", text)
        self.assertNotIn("PVT conditions", text)
        self.assertIn("evaluate duty 0.5", text)
        self.assertIn("25mV", text)
        self.assertIn("40fF", text)
        self.assertIn("supply_v=[1.8]", text)

    def test_supply_endpoint_reaches_deck_and_record(self):
        deck = cd_run.power._power_deck(
            FakePdkInfo(), "tt", 27.0, "x", period_ns=10.0, duty=0.5,
            vindiff_mv=10.0, cload_ff=10.0, n_periods=8, vdd=1.62)
        self.assertIn(".param vdd_val = 1.62", deck)
        r = self._run(vdd=1.62)
        self.assertEqual(r.vdd, 1.62)
        text = "\n".join(self._record_lines([r]))
        self.assertIn("supply_v=[1.62]", text)
        self.assertIn("| 1.62V |", text)

    def test_record_states_the_supply_and_conv_tol_it_ran(self):
        # Issue #427: conv_tol is a recorded condition like vdd -- derived
        # from the results, not restated from the POWER_CONV_TOL constant.
        r = self._run(vdd=1.62, conv_tol=0.02)
        text = "\n".join(self._record_lines([r]))
        self.assertIn("supply_v=[1.62]", text)
        self.assertIn("tolerance 0.02", text)
        self.assertNotIn("tolerance 0.01", text)

    def test_record_states_each_rows_settling_when_results_differ(self):
        # Issue #427: the settling bullet read results[0] only; a mixed
        # list must state each row's values, not just the first's.
        text = "\n".join(self._record_lines([self._run(settle=2), self._run(settle=3)]))
        self.assertIn("first 2/3 of 6 periods excluded", text)

    def test_deck_tstop_extends_past_the_final_window(self):
        # Issue #427: the final window's right edge is t0 + n*P = (n+1)*P;
        # tstop equaled it exactly, so a last sample falling short of tstop
        # pushed the window outside the sampled span and analyze_power
        # raised instead of writing a record.
        deck = cd_run.power._power_deck(
            FakePdkInfo(), "tt", 27.0, "x", period_ns=10.0, duty=0.5,
            vindiff_mv=10.0, cload_ff=10.0, n_periods=8)
        self.assertIn("tran 0.005n 90.1n", deck)

    def test_vdd_flag_refused_outside_power(self):
        err = io.StringIO()
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(err):
                cd_run.main(["regen", "--vdd", "1.62"])
        self.assertIn("--vdd only applies to `power`", err.getvalue())


class TestPowerDr015Grading(unittest.TestCase):
    """DR-015 ratified the Supply / power row at cd_run.power.py's own defaults.
    A record compares its figures with the bound only when every stated
    condition matches and the DUT is the extracted netlist the record
    grades; anything else is a comparison figure, never a compliance claim.
    """

    P = 10e-9
    DUTY = 0.5
    N = 6
    SETTLE = 2

    def _result(self, current_scale=1.0, period_ns=10.0, **kw):
        # The same piecewise-constant supply current as TestPowerIntegration,
        # so the analytic average power is VDD * scale * 125 uA at duty 0.5.
        p = period_ns * 1e-9
        eps = 1e-15
        t, i = [0.0], [-50e-6 * current_scale]
        for k in range(self.N + 1):
            a = p * (1 + k)
            mid = a + self.DUTY * p
            for tt, v in ((a, 50e-6), (a + eps, 200e-6), (mid, 200e-6), (mid + eps, 50e-6)):
                t.append(tt)
                i.append(-v * current_scale)
        args = dict(corner="ss", temp_c=-40.0, vdd=cd_run.power.POWER_VDD_MAX,
                    t0_s=p, period_s=p, duty=self.DUTY,
                    n_periods=self.N, settle=self.SETTLE)
        args.update(kw)
        return cd_run.power.analyze_power(t, i, **args)

    def _lines(self, results, provenance="extracted"):
        cd_run.set_dut_provenance(provenance)
        try:
            return TestPowerIntegration()._record_lines(results)
        finally:
            cd_run.set_dut_provenance("schematic")

    def test_dr015_defaults_are_the_ratified_conditions(self):
        # The bound is stated at these exact conditions; a change here is a
        # spec change, not a driver tweak.
        self.assertEqual(cd_run.power.POWER_TARGET_UW, 750.0)
        self.assertEqual(cd_run.power.POWER_STRETCH_UW, 500.0)
        self.assertEqual((cd_run.power.POWER_VDD_MIN, cd_run.power.POWER_VDD_MAX), (1.62, 1.98))
        self.assertEqual(cd_run.power.POWER_PERIOD_NS, 10.0)
        self.assertEqual(cd_run.power.POWER_DUTY, 0.5)
        self.assertEqual(cd_run.power.POWER_VINDIFF_MV, 10.0)
        self.assertEqual(cd_run.power.POWER_CLOAD_FF, 10.0)

    def test_dr015_conditions_match_at_the_defaults(self):
        self.assertEqual(cd_run.power.dr015_mismatches(self._result()), [])
        # both supply endpoints are inside the graded range
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(vdd=cd_run.power.POWER_VDD_MIN)), [])

    def _power_cli(self, corner, temp_c, *dut_args):
        # Feed the real CLI a settled 300 uA waveform covering all eight periods.
        output = io.StringIO()
        self.addCleanup(cd_run.set_dut_provenance, cd_run.dut_provenance())
        with contextlib.redirect_stdout(output), \
             unittest.mock.patch.object(cd_run.power.pdk, "resolve_or_raise", return_value=FakePdkInfo()), \
             unittest.mock.patch.object(cd_run._shared, "_run", return_value=""), \
             unittest.mock.patch.object(cd_run.power.toolchain, "read_wrdata_csv",
                                        return_value=([0.0, 100e-9], [-300e-6, -300e-6])):
            rc = cd_run.main(["power", "--corner", corner, "--temp", str(temp_c),
                              "--vdd", "1.98", *dut_args])
        self.assertEqual(rc, 0)
        return output.getvalue()

    def test_only_the_graded_corner_temperature_pairs_are_comparable(self):
        self.addCleanup(cd_run.set_dut_provenance, cd_run.dut_provenance())
        cd_run.set_dut_provenance("extracted")
        for corner, temp_c in cd_run.GRADED_CORNERS:
            with self.subTest(corner=corner, temp_c=temp_c):
                self.assertEqual(cd_run.power.dr015_mismatches(
                    self._result(corner=corner, temp_c=temp_c)), [])
        result = self._result(corner="tt", temp_c=125.0)
        self.assertIsNone(cd_run.power.grade_dr015(result))
        record = "\n".join(self._lines([result]))
        self.assertIn("tt/125C", record)
        self.assertIn("NOT compared with the bound", record)
        self.assertNotIn("Ratified bound comparison", record)
        self.assertIn("| tt | 125.0C | 1.98V |", record)
        console = self._power_cli("tt", 125, "--dut", "extracted")
        self.assertIn("P=594uW", console)
        self.assertNotIn("DR-015", console)

    def test_cli_reserves_the_verdict_for_the_extracted_dut(self):
        schematic = self._power_cli("ss", -40)
        self.assertIn("P=594uW", schematic)
        self.assertIn("schematic comparison", schematic)
        self.assertNotIn("meet", schematic.lower())
        extracted = self._power_cli("ss", -40, "--dut", "extracted")
        self.assertIn("extracted", extracted)
        self.assertIn("MEETS the target bound and DOES NOT yet meet the stretch bound", extracted)

    def test_each_condition_outside_dr015_is_named(self):
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(period_ns=20.0)),
                         ["clock period 20 ns, not 10 ns"])
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(duty=0.3)),
                         ["evaluate duty 0.3, not 0.5"])
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(vindiff_mv=25.0)),
                         ["differential input 25 mV, not 10 mV"])
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(cload_ff=40.0)),
                         ["load 40 fF per output, not 10 fF"])
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(vdd=2.5)),
                         ["supply 2.5 V, outside 1.62-1.98 V"])
        # several at once, in a stable order
        self.assertEqual(cd_run.power.dr015_mismatches(self._result(duty=0.7, vdd=1.2)),
                         ["evaluate duty 0.7, not 0.5", "supply 1.2 V, outside 1.62-1.98 V"])

    def test_grade_separates_target_from_stretch(self):
        # 1.98 V * 125 uA = 247.5 uW clears both; 2.5x (618.75 uW) clears
        # the target only; 5x (1237.5 uW) breaches the target.
        self.addCleanup(cd_run.set_dut_provenance, cd_run.dut_provenance())
        cd_run.set_dut_provenance("schematic")
        self.assertIsNone(cd_run.power.grade_dr015(self._result()))
        cd_run.set_dut_provenance("extracted")
        self.assertIsNone(cd_run.power.grade_dr015(self._result(-1.0)))
        self.assertEqual(cd_run.power.grade_dr015(self._result()), (True, True))
        self.assertEqual(cd_run.power.grade_dr015(self._result(2.5)), (True, False))
        self.assertEqual(cd_run.power.grade_dr015(self._result(5.0)), (False, False))

    def test_extracted_record_compares_each_point_with_the_bound(self):
        text = "\n".join(self._lines([self._result(), self._result(2.5)]))
        self.assertIn(
            "- **Ratified bound comparison (DR-015)**: the Supply/power row is "
            "RATIFIED at <= 750 uW average (target) / <= 500 uW average "
            "(stretch)", text)
        self.assertIn("ss/-40C@1.98V: 247.5 uW MEETS the target bound and MEETS the stretch bound", text)
        self.assertIn("ss/-40C@1.98V: 618.75 uW MEETS the target bound and DOES NOT yet meet the stretch bound", text)
        self.assertIn("graded against the ratified Supply / power row (DR-015)", text)
        self.assertNotRegex(text, r"\bunmet\b")

    def test_extracted_record_can_report_a_breach(self):
        text = "\n".join(self._lines([self._result(5.0)]))
        self.assertIn("ss/-40C@1.98V: 1237.5 uW DOES NOT yet meet the target bound", text)
        self.assertNotIn("MEETS", text)

    def test_schematic_record_is_reported_beside_the_bound_not_graded(self):
        text = "\n".join(self._lines([self._result(5.0)], provenance="schematic"))
        self.assertIn("DR-015 grades the extracted netlist and reports the schematic figure beside it", text)
        self.assertIn("1237.5 uW", text)
        self.assertNotIn("DOES NOT yet meet", text)
        self.assertIn("on the schematic netlist", text)
        self.assertNotIn("graded against the ratified Supply / power row", text)

    def test_record_outside_dr015_conditions_is_not_compared(self):
        text = "\n".join(self._lines([self._result(vindiff_mv=25.0, cload_ff=40.0)]))
        self.assertNotIn("Ratified bound comparison", text)
        self.assertIn("This run differs", text)
        self.assertIn("differential input 25 mV, not 10 mV", text)
        self.assertIn("load 40 fF per output, not 10 fF", text)
        self.assertIn("NOT compared with the bound", text)
        self.assertIn("comparison figures, not compliance limits", text)
        # only the conditions that differ are listed
        self.assertIn("This run differs -- differential input 25 mV, not 10 mV; "
                      "load 40 fF per output, not 10 fF -- so it is NOT compared", text)

    def test_clock_line_names_dr015_only_when_the_clock_matches(self):
        text = "\n".join(self._lines([self._result()]))
        self.assertIn("evaluate duty 0.5; DR-015's clock and duty", text)
        self.assertNotIn("NOT a ratified clock rate", text)
        text = "\n".join(self._lines([self._result(period_ns=20.0)]))
        self.assertIn("evaluate duty 0.5; not the clock and duty the DR-015 bound states", text)

    def test_failed_self_check_point_is_not_compared(self):
        text = "\n".join(self._lines([self._result(), self._result(-1.0)]))
        self.assertIn("MEETS the stretch bound", text)
        self.assertIn("The 1 point(s) failing a self-check above are not compared", text)

    def test_tstop_is_one_function_for_deck_and_envelope(self):
        deck = cd_run.power._power_deck(
            FakePdkInfo(), "tt", 27.0, "x", period_ns=10.0, duty=0.5,
            vindiff_mv=10.0, cload_ff=10.0, n_periods=8)
        self.assertIn(f"tran {cd_run.power.POWER_STEP_NS}n {cd_run.power.tstop_ns(10.0, 8)}n", deck)
        self.assertEqual(cd_run.power.tstop_ns(10.0, 8), 90.1)


class TestOffsetResumableCampaign(unittest.TestCase):
    """`offset --resume-dir/--chunk-decks`: the resumable serial campaign
    (issue #154). Hermetic: ngspice and the PDK are faked; every deck's value
    is a pure function of its name, as it is on the real bench (each Monte
    Carlo deck pins its own rndseed)."""

    N = 5

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")
        self.fake = _FakeNgspiceDecks()

    @contextlib.contextmanager
    def _stubbed(self, pdk_line="fake-pdk"):
        with contextlib.ExitStack() as stack:
            patch = stack.enter_context
            patch(unittest.mock.patch.object(cd_run._shared, "_run", self.fake))
            patch(unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise", lambda: FakePdkInfo()))
            patch(unittest.mock.patch.object(
                cd_run.offset, "simulation_versions", lambda info: (pdk_line, "ngspice-fake")))
            yield

    def _run(self, **kw):
        kw.setdefault("n", self.N)
        return cd_run.run_offset_mc(corner="tt", temp_c=27.0, seed=1, quiet=True, **kw)

    def test_interrupted_and_resumed_matches_uninterrupted(self):
        with self._stubbed():
            plain = self._run()
            plain_calls = list(self.fake.calls)
            self.fake.calls.clear()
            with tempfile.TemporaryDirectory() as tmp:
                resumed, invocations = _finish_in_chunks(
                    lambda: self._run(resume_dir=Path(tmp), chunk_decks=3))
        self.assertGreater(invocations, 1)
        self.assertEqual(dataclasses.asdict(plain), dataclasses.asdict(resumed))
        # No deck dropped and none repeated across all the chunks.
        self.assertEqual(sorted(self.fake.calls), sorted(plain_calls))
        self.assertEqual(len(self.fake.calls), len(set(self.fake.calls)))
        self.assertEqual(len(self.fake.calls), 4 + 2 * self.N)

    def test_completed_negative_control_is_part_of_the_resumed_result(self):
        with self._stubbed(), tempfile.TemporaryDirectory() as tmp:
            result, _ = _finish_in_chunks(
                lambda: self._run(resume_dir=Path(tmp), chunk_decks=4 + self.N + 1))
        self.assertEqual(len(result.negctrl_offset_v), self.N)
        self.assertEqual(len(set(result.negctrl_offset_v)), 1)
        self.assertEqual(len(result.draws_offset_v), self.N)

    def test_incomplete_campaign_writes_no_record_and_exits_resumable(self):
        writer = unittest.mock.Mock()
        with self._stubbed(), tempfile.TemporaryDirectory() as tmp, \
                unittest.mock.patch.object(cd_run.offset, "write_offset_evidence", writer), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = cd_run.main(["offset", "--n", str(self.N), "--record", "--quiet",
                              "--resume-dir", tmp, "--chunk-decks", "5"])
        self.assertEqual(rc, cd_run.OFFSET_INCOMPLETE_EXIT)
        writer.assert_not_called()

    def test_incompatible_checkpoint_is_refused(self):
        variants = [dict(n=self.N + 1), dict(seed=2), dict(corner="ss"), dict(temp_c=-40.0)]
        with self._stubbed(), tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(cd_run.OffsetCampaignIncomplete):
                self._run(resume_dir=Path(tmp), chunk_decks=2)
            for change in variants:
                args = dict(corner="tt", temp_c=27.0, seed=1, n=self.N, quiet=True,
                            resume_dir=Path(tmp))
                args.update(change)
                with self.assertRaisesRegex(RuntimeError, "DIFFERENT campaign"):
                    cd_run.run_offset_mc(**args)
        # PDK identity and netlist hash are bound too.
        with self._stubbed(), tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(cd_run.OffsetCampaignIncomplete):
                self._run(resume_dir=Path(tmp), chunk_decks=2)
            with self._stubbed(pdk_line="other-pdk"):
                with self.assertRaisesRegex(RuntimeError, "pdk"):
                    self._run(resume_dir=Path(tmp))
            with unittest.mock.patch.object(
                    cd_run.offset.evidence, "sha256_file", lambda p: "0" * 64):
                with self.assertRaisesRegex(RuntimeError, "netlist_sha256"):
                    self._run(resume_dir=Path(tmp))

    def test_interrupted_checkpoint_write_loses_nothing(self):
        real_replace = os.replace
        state = {"armed": True}

        def flaky_replace(src, dst):
            if state["armed"] and str(dst).endswith("draw_2.json"):
                state["armed"] = False
                raise OSError("simulated kill during checkpoint write")
            return real_replace(src, dst)

        with self._stubbed():
            plain = self._run()
            self.fake.calls.clear()
            with tempfile.TemporaryDirectory() as tmp:
                with unittest.mock.patch.object(cd_run._shared.os, "replace", flaky_replace):
                    with self.assertRaises(OSError):
                        self._run(resume_dir=Path(tmp))
                # The half-written deck is not a checkpoint; its temp file is inert.
                decks = Path(tmp) / "decks"
                self.assertFalse((decks / "draw_2.json").exists())
                resumed = self._run(resume_dir=Path(tmp))
        self.assertEqual(dataclasses.asdict(plain), dataclasses.asdict(resumed))
        self.assertEqual(self.fake.calls.count("draw_2"), 2)  # re-run once
        self.assertEqual(self.fake.calls.count("draw_1"), 1)  # not repeated

    def test_truncated_deck_file_is_rerun_not_trusted(self):
        with self._stubbed(), tempfile.TemporaryDirectory() as tmp:
            plain = self._run(resume_dir=Path(tmp))
            (Path(tmp) / "decks" / "draw_1.json").write_text("{\"deck\": \"dr")
            self.fake.calls.clear()
            again = self._run(resume_dir=Path(tmp))
        self.assertEqual(self.fake.calls, ["draw_1"])
        self.assertEqual(dataclasses.asdict(plain), dataclasses.asdict(again))

    def test_chunk_flags_still_refused_for_other_modes(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cd_run.main(["regen", "--resume-dir", "x"])


class TestAcNoiseNormalizationAndGrading(unittest.TestCase):
    """Issue #503 AC 1: balanced differential AC drive, no extra sqrt(2)
    scaling of `inoise_total`, and pre-rounding bound grading."""

    def setUp(self):
        self.info = FakePdkInfo()
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    def test_balanced_drive_uses_single_reference_with_half_and_minus_half(self):
        deck = cd_run._noise_deck(self.info, "tt", 27.0)
        self.assertIn("Vdiff VDIFF 0 dc 0 AC 1", deck)
        self.assertIn(f"Vcm VCM_NODE 0 dc {cd_run.VCM}", deck)
        self.assertIn("Evinp VINP VCM_NODE VDIFF 0 0.5", deck)
        self.assertIn("Evinn VINN VCM_NODE VDIFF 0 -0.5", deck)
        self.assertIn("noise v(outp1,outn1) Vdiff dec 20", deck)
        self.assertNotIn("Vinp VINP 0 dc", deck)

    def test_vinp_only_drive_available_for_comparison_and_unknown_rejected(self):
        deck = cd_run._noise_deck(self.info, "tt", 27.0, drive="vinp-only")
        self.assertIn(f"Vinp VINP 0 dc {cd_run.VCM} AC 1", deck)
        self.assertIn(f"Vinn VINN 0 dc {cd_run.VCM}", deck)
        self.assertIn("noise v(outp1,outn1) Vinp dec 20", deck)
        with self.assertRaises(ValueError):
            cd_run._noise_deck(self.info, "tt", 27.0, drive="invalid")

    def test_cli_rejects_recording_vinp_only_before_simulation(self):
        stderr = io.StringIO()
        with unittest.mock.patch.object(cd_run.noise, "run_noise") as simulate, \
                unittest.mock.patch.object(cd_run.noise, "write_noise_evidence") as write, \
                contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as cm:
            cd_run.main(["noise", "--dut", "extracted", "--corner", "ff", "--temp", "124.8",
                         "--drive", "vinp-only", "--record"])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("--record requires balanced drive", stderr.getvalue())
        simulate.assert_not_called()
        write.assert_not_called()

    def test_writer_rejects_vinp_only_before_creating_artifacts(self):
        # At this corner the diagnostic drive reads below the stretch bound
        # while the balanced measurement (0.6005550 mV) exceeds it.
        result = cd_run.noise.NoiseResult(
            differential_rms_v=0.5996738e-3, drive="vinp-only", corner="ff", temp_c=124.8,
            op_tailp_v=0.23, op_outp1_v=1.14, op_outn1_v=1.15, log_text="",
        )
        with unittest.mock.patch.object(cd_run.noise, "_begin_dut_record") as begin:
            with self.assertRaisesRegex(ValueError, "balanced"):
                cd_run.noise.write_noise_evidence(result)
            begin.assert_not_called()

    def test_run_noise_uses_inoise_total_directly_without_sqrt2(self):
        fake_log = (
            "v(tailp) = 2.328000e-01\n"
            "v(outp1) = 1.142645e+00\n"
            "v(outn1) = 1.147609e+00\n"
            "gain_at_fstart = 8.383752\n"
            "inoise_total = 6.000216e-04\n"
            "onoise_total = 1.224311e-03\n"
        )
        with unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise", lambda: self.info), \
                unittest.mock.patch.object(cd_run._shared, "_run", lambda *a, **kw: fake_log):
            res = cd_run.noise.run_noise(corner="ff", temp_c=125.0, quiet=True)
        self.assertAlmostEqual(res.differential_rms_v, 6.000216e-4, places=12)
        self.assertAlmostEqual(res.onoise_rms_v, 1.224311e-3, places=12)
        self.assertEqual(res.gain_at_fstart, 8.383752)
        self.assertEqual(res.drive, "balanced")

    def test_grade_noise_bounds_checks_exact_equality_and_unrounded_ff_value(self):
        # Exact equality clears both bounds.
        self.assertEqual(cd_run.noise.grade_noise_bounds(0.6e-3), (True, True))
        self.assertEqual(cd_run.noise.grade_noise_bounds(1.0e-3), (True, False))
        self.assertEqual(cd_run.noise.grade_noise_bounds(1.000001e-3), (False, False))
        # Archived ff/125C raw inoise_total = 0.6000216 mV rounds to 0.6000 mV
        # at 4 decimals, yet MUST grade as breaching <= 0.6 mV before rounding.
        self.assertEqual(cd_run.noise.grade_noise_bounds(6.000216e-4), (True, False))
        # Archived tt/27C raw inoise_total = 0.4633452 mV clears both.
        self.assertEqual(cd_run.noise.grade_noise_bounds(4.633452e-4), (True, True))

    def test_cli_default_noise_record_grades_before_rounding_and_drops_sqrt2(self):
        with tempfile.TemporaryDirectory() as scratch:
            runs = Path(scratch)
            with unittest.mock.patch.object(cd_run.pdk, "resolve_or_raise", return_value=self.info), \
                    unittest.mock.patch.object(cd_run._shared, "_run", return_value="inoise_total = 6.000216e-4"), \
                    unittest.mock.patch.object(cd_run.noise, "_begin_dut_record",
                    return_value=(self.info, "test", "sha", runs / "record.md", runs)), \
                    unittest.mock.patch.object(cd_run.noise, "_finalize_record") as finish, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cd_run.main(["noise", "--dut", "extracted", "--corner", "ff",
                                              "--temp", "125", "--quiet", "--record"]), 0)
        text = "\n".join(finish.call_args.args[0])
        self.assertIn("balanced drive", text)
        self.assertIn("DOES NOT yet clear the stretch bound", text)
        self.assertIn("0.600022 mV", text)
        self.assertNotIn("sqrt(2) x", text)


class TestNoiseTranInjectionCalibrationAndInterval(unittest.TestCase):
    """Issue #503 AC 2 & AC 3: per-side TRNOISE amplitudes derived as
    diff / sqrt(2) independently for preamp inputs and steering gates,
    pair differential calibration, schema bump against mixed resumes, and
    central 90% bootstrap interval labeling."""

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")

    def test_per_side_rms_variance_sums_to_differential_variance(self):
        for diff_v in (4.033674e-4, 6.626940e-4, 3.933350e-4):
            side_v = cd_run.noise_tran.per_side_rms_from_differential(diff_v)
            self.assertAlmostEqual(2.0 * side_v * side_v, diff_v * diff_v, places=15)

    def test_pair_calibration_deck_measures_both_sides_and_difference(self):
        deck = cd_run.noise_tran._trnoise_pair_calibration_deck(5e-4, cd_run.noise_tran.NOISE_TRAN_TS)
        self.assertEqual(deck.count("TRNOISE("), 2)
        self.assertIn("cal_std_p=", deck)
        self.assertIn("cal_std_n=", deck)
        self.assertIn("cal_std_diff=", deck)
        self.assertIn("cal_corr=", deck)

    def test_run_noise_tran_scales_both_pairs_by_inv_sqrt2_and_injects_into_both_deck_types(self):
        seen_decks: dict[str, str] = {}
        fake = _FakeNgspiceDecks()

        def recording_fake(deck_text: str, scratch_dir: Path, log_name: str) -> str:
            seen_decks[log_name] = deck_text
            return fake(deck_text, scratch_dir, log_name)

        buf = io.StringIO()
        with _stubbed_noise_tran(recording_fake), contextlib.redirect_stdout(buf):
            res = cd_run.run_noise_tran(
                corner="tt", temp_c=27.0, n_pickoff=6, seeds_per_point=2, quiet=False,
            )
        expected_in_side = 4.0e-4 / math.sqrt(2.0)
        expected_gate_side = 3.4e-4 / math.sqrt(2.0)
        self.assertAlmostEqual(res.na_input, expected_in_side / 0.86, places=12)
        self.assertAlmostEqual(res.na_gate, expected_gate_side / 0.86, places=12)
        # Achieved differential RMS matches the AC differential anchors (within
        # the 6-sig-fig `%g` formatting of `na` in the SPICE deck).
        self.assertAlmostEqual(res.cal_achieved_input_diff_rms_v, 4.0e-4, places=9)
        self.assertAlmostEqual(res.cal_achieved_gate_diff_rms_v, 3.4e-4, places=9)
        # Both pick-off and decision decks received the calibrated amplitudes.
        self.assertIn(f"TRNOISE({res.na_input:g} ", seen_decks["po_0"])
        self.assertIn(f"TRNOISE({res.na_gate:g} ", seen_decks["po_0"])
        dec_name = next(k for k in seen_decks if k.startswith("dec_"))
        self.assertIn(f"TRNOISE({res.na_input:g} ", seen_decks[dec_name])
        self.assertIn(f"TRNOISE({res.na_gate:g} ", seen_decks[dec_name])
        # CLI output labels the pick-off bootstrap as central 90% (50/950 of 1,000).
        out = buf.getvalue()
        self.assertIn("central 90% bootstrap interval", out)
        self.assertIn("50 and 950 of 1,000", out)
        self.assertNotIn("95% CI", out)

    def test_common_mode_control_isolates_the_two_pairs_and_its_resume_key(self):
        with tempfile.TemporaryDirectory() as tmp, _stubbed_noise_tran(_FakeNgspiceDecks()):
            opts = dict(n_pickoff=6, seeds_per_point=2, quiet=True, resume_dir=Path(tmp))
            res = cd_run.run_noise_tran(**opts, differential_only=True)
            with self.assertRaisesRegex(ValueError, "sensitivity control"):
                cd_run.noise_tran.write_noise_tran_evidence(res)
            with self.assertRaisesRegex(RuntimeError, "DIFFERENT campaign"):
                cd_run.run_noise_tran(**opts)
            for builder in (cd_run.noise_tran._noise_tran_pickoff_deck, cd_run.noise_tran._noise_tran_decision_deck):
                deck = builder(cd_run.pdk.resolve_or_raise(), "tt", 27, 0.2, 10000,
                               res.na_input, res.na_gate, "check", differential_only=True)
                self.assertEqual(deck.count("TRNOISE("), 4)
                for line in ("Eip VINP cm raw_ip raw_in 0.5", "Ein VINN cm raw_ip raw_in -0.5",
                             "Egp GST_P OUTP1 raw_gp raw_gn 0.5", "Egn GST_N OUTN1 raw_gp raw_gn -0.5"):
                    self.assertIn(line, deck)

    def test_calibration_samples_uniform_time_and_rejects_an_offset_in_the_gain(self):
        nt = cd_run.noise_tran
        for builder, nodes in ((nt._trnoise_calibration_deck, "v(n1)"),
                               (nt._trnoise_pair_calibration_deck, "v(n1) v(n2)")):
            deck = builder(1e-3, nt.NOISE_TRAN_TS)
            step = nt.NOISE_TRAN_TS / 32
            self.assertIn(f"tran {step:g} {100000 * nt.NOISE_TRAN_TS:g} 0 {step:g}\n"
                          f"linearize {nodes}\nlet ", deck)
        fake = _FakeNgspiceDecks()
        fake.PICKOFF_INTERCEPT_V = 0.0146
        with _stubbed_noise_tran(fake):
            result = cd_run.run_noise_tran(n_pickoff=6, seeds_per_point=2, quiet=True)
        self.assertEqual([x for x, _ in result.gain_cal_points], [-2e-4, -1e-4, 1e-4, 2e-4])
        self.assertAlmostEqual(result.gain_v_per_v, fake.GAIN_V_PER_V)

    def test_write_noise_tran_evidence_reports_diff_targets_and_central_90_interval(self):
        cd_run.set_dut_provenance("extracted")
        fake = _FakeNgspiceDecks()
        with _stubbed_noise_tran(fake):
            res = cd_run.run_noise_tran(
                corner="tt", temp_c=27.0, n_pickoff=6, seeds_per_point=2, quiet=True,
            )
        with tempfile.TemporaryDirectory() as scratch:
            runs = Path(scratch)
            # A different extraction must change the resistance reported for each gate.
            fragment = cd_run.PEX_FRAGMENT.read_text()
            for side, value in (("P", "12.34"), ("N", "56.78")):
                leg = f"OUT{side}1__t4"
                hub = f"OUT{side}1"
                row = next(line for line in fragment.splitlines()
                           if line.startswith(f"R_{leg}_{hub} "))
                fragment = fragment.replace(row, f"R_{leg}_{hub} {leg} {hub} {value}")
            with unittest.mock.patch.object(cd_run.noise_tran, "_begin_dut_record",
                    return_value=(FakePdkInfo(), "test", "sha", runs / "record.md", runs)), \
                    unittest.mock.patch.object(cd_run.noise_tran, "_dut_lines", return_value=fragment), \
                    unittest.mock.patch.object(cd_run.noise_tran, "_finalize_record") as finish:
                cd_run.noise_tran.write_noise_tran_evidence(res)
            self.assertTrue((runs / "preamp_noise.log").is_file())
            self.assertTrue((runs / "latch_noise.log").is_file())
            self.assertTrue((runs / "injcal_input.log").is_file())
            self.assertTrue((runs / "injcal_gate.log").is_file())
        text = "\n".join(finish.call_args.args[0])
        self.assertIn("central 90% bootstrap interval", text)
        self.assertIn("50 and 950 of 1,000", text)
        self.assertNotIn("95% CI", text)
        self.assertIn("Historical schematic counterpart", text)
        self.assertIn("20261121-091933-4d73da9", text)
        self.assertNotIn("| Delta | Ratio |", text)
        self.assertIn("AC diff target", text)
        # Main's record-prose rule: the extracted resistances are not restated.
        self.assertIn("`GST_P`/`GST_N`", text)
        self.assertNotIn("12.34 ohm", text)
        self.assertNotIn("56.78 ohm", text)
        self.assertIn("achieved diff", text)
        self.assertIn("decision-transition cross-check", text)

    def test_invalid_pair_measurements_stop_before_checkpoint_or_record(self):
        for tag in ("input", "gate"):
            for key in ("cal_std_p", "cal_std_n", "cal_std_diff"):
                for replacement in ("", "nan", "inf"):
                    with self.subTest(tag=tag, key=key, replacement=replacement), tempfile.TemporaryDirectory() as tmp:
                        fake = _FakeNgspiceDecks()

                        def broken_pair(deck, scratch, name):
                            log = fake(deck, scratch, name)
                            if name != f"injcal_{tag}":
                                return log
                            lines = [s for s in log.splitlines() if not s.startswith(key + "=")]
                            if replacement:
                                lines.append(f"{key}={replacement}")
                            return "\n".join(lines)

                        with _stubbed_noise_tran(broken_pair), self.assertRaisesRegex(RuntimeError, f"injcal_{tag}.*{key}"):
                            cd_run.run_noise_tran(n_pickoff=6, seeds_per_point=2, quiet=True, resume_dir=Path(tmp))
                        self.assertFalse((Path(tmp) / "preamble.json").exists())

    def test_incomplete_saved_log_blocks_resume_and_record(self):
        with tempfile.TemporaryDirectory() as tmp, _stubbed_noise_tran(_FakeNgspiceDecks()):
            opts = dict(n_pickoff=6, seeds_per_point=2, quiet=True, resume_dir=Path(tmp))
            result = cd_run.run_noise_tran(**opts)
            preamble_path = Path(tmp) / "preamble.json"
            preamble = json.loads(preamble_path.read_text())
            del preamble["logs"]["injcal_gate"]
            preamble_path.write_text(json.dumps(preamble))
            with self.assertRaisesRegex(RuntimeError, "injcal_gate"):
                cd_run.run_noise_tran(**opts)
            del result.logs["injcal_input"]
            with unittest.mock.patch.object(cd_run.noise_tran, "_begin_dut_record") as begin:
                with self.assertRaisesRegex(RuntimeError, "injcal_input"):
                    cd_run.noise_tran.write_noise_tran_evidence(result)
                begin.assert_not_called()

    def test_campaign_schema_bump_refuses_pre_reconciliation_resume_dir(self):
        self.assertGreaterEqual(cd_run.noise_tran.NOISE_TRAN_CAMPAIGN_SCHEMA, 2)
        with tempfile.TemporaryDirectory(prefix="noise-tran-oldschema-") as tmp:
            old_dir = Path(tmp)
            (old_dir / "decks").mkdir()
            (old_dir / "campaign.json").write_text(json.dumps({
                "corner": "tt",
                "temp_c": 27.0,
                "n_pickoff": 6,
                "seeds_per_point": 2,
                "dut": "schematic",
                "netlist_sha256": cd_run.noise_tran.evidence.sha256_file(cd_run._dut_fragment()),
                "schema": 1,
            }))
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                with self.assertRaisesRegex(RuntimeError, "DIFFERENT campaign"):
                    cd_run.run_noise_tran(
                        corner="tt", temp_c=27.0, n_pickoff=6, seeds_per_point=2,
                        quiet=True, resume_dir=old_dir,
                    )

    def test_stale_preamble_normalization_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="noise-tran-badpre-") as tmp:
            rdir = Path(tmp)
            (rdir / "decks").mkdir()
            (rdir / "campaign.json").write_text(json.dumps({
                "corner": "tt",
                "temp_c": 27.0,
                "n_pickoff": 6,
                "seeds_per_point": 2,
                "dut": "schematic",
                "netlist_sha256": cd_run.noise_tran.evidence.sha256_file(cd_run._dut_fragment()),
                "injection_normalization": cd_run.noise_tran.INJECTION_NORMALIZATION,
                "schema": cd_run.noise_tran.NOISE_TRAN_CAMPAIGN_SCHEMA,
            }))
            (rdir / "preamble.json").write_text(json.dumps({
                "injection_normalization": "legacy_unscaled",
            }))
            with _stubbed_noise_tran(_FakeNgspiceDecks()):
                with self.assertRaisesRegex(RuntimeError, "DIFFERENT injection normalization"):
                    cd_run.run_noise_tran(
                        corner="tt", temp_c=27.0, n_pickoff=6, seeds_per_point=2,
                        quiet=True, resume_dir=rdir,
                    )

    def test_drive_flag_only_accepted_for_noise_mode(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cd_run.main(["regen", "--drive", "balanced"])


if __name__ == "__main__":
    unittest.main()
