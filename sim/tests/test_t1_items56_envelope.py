"""Hermetic tests for scripts/t1-items56-envelope.py's offset and power
requests (issues #505, #568): no klt, no PDK, no ngspice.

The generator spells none of the offset pick-off inputs itself: the
calibration sweep and the transient stop come from the offset driver
(sim/comparator-decision/offset.py), and the pick-off time both `.meas` cards
interpolate at is the one definition the driver's own waveform reader samples
(nearest sample) -- `offset.pickoff_time_ns()`. The tests change the driver
inputs in memory and follow the requests, and lock the committed requests'
bytes at today's settings.

The item-5 power request is held the same way to `power.py`: its deck, its
window of retained periods and its transient stop are the driver's, and
`--check` reads the committed report against the committed records.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_spec = importlib.util.spec_from_file_location(
    "t1_items56_envelope", REPO_ROOT / "scripts" / "t1-items56-envelope.py")
env = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(env)
from _t1_power_evidence import power_record_uw  # noqa: E402
from harness import evidence_store  # noqa: E402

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
        for t, v in [(0.0, 0.0), (5.5e-9, 1.0), (5.6e-9, 2.0), (5.7e-9, 3.0),
                     (5.81e-9, 4.0)]))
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


POWER = "power-request.json"
POWER_BODY = "bodies/power-body-extracted.spice"  # as the request names it, relative to klt-t1/


def _power_card(request_text: str) -> dict:
    return json.loads(request_text)["measurements"][0]


def _stage_inputs(root: Path):
    for rel in env._selftest_files():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dest)


def _signoff_gate(root: Path):
    tier_report = REPO_ROOT / "manifests/t1-signoff-report.json"
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts/check-t1-signoff.py"), "gate",
         "--repo-root", str(root), "--committed", str(tier_report),
         "--fresh-report", str(tier_report)], capture_output=True, text=True)


class OffsetReplacementTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        _stage_inputs(self.root)
        self.t1 = self.root / env.KLT_T1_DIR.relative_to(REPO_ROOT)
        # Build the raw-output campaign from the archive, then put the
        # archive back: it stays the stale predecessor these tests reject.
        archive = {path: path.read_bytes() for path in (
            *(self.t1 / name for name in env.EXTRACTED_OFFSET_REPORTS),
            *(self.t1 / env.ITEM6_SAMPLES[f"extracted-{c}"] for c in env.EXTRACTED_MC_CORNERS))}
        env._raw_offset_fixture(self.t1)
        self.campaign = self.t1 / "replacement"
        self.campaign.mkdir()
        body_hash = env.sha256_file(self.t1 / "bodies" / env.EXTRACTED_BODY)[7:]
        for name in env.EXTRACTED_OFFSET_REPORTS:
            data = (self.t1 / name).read_text()
            old_hash = json.loads(data)["environment"]["netlist_sha256"]
            report = json.loads(data.replace(old_hash, body_hash))
            # Reordering genuine draws preserves the yield statistics while
            # distinguishing both populations from their archived samples.
            report["corners"].reverse()
            (self.campaign / name).write_text(json.dumps(report))
        for path, data in archive.items():
            path.write_bytes(data)

        self.manifest_path = self.root / "manifests/sky130-comparator.json"
        self.manifest = json.loads(self.manifest_path.read_text())
        with unittest.mock.patch.object(env, "REPO_ROOT", self.root), \
             unittest.mock.patch.object(env, "KLT_T1_DIR", self.t1):
            self.citations = [self.make_yield(corner) for corner in env.EXTRACTED_MC_CORNERS]
        self.manifest["evidence"]["6.analog"] = self.manifest["evidence"]["6"] + self.citations
        # Restore the extracted row for the successor campaign. The bare
        # declaration still contains the archive's gap.
        self.manifest["spec_rows"]["6.analog"] = [
            {"id": env.ROW_OFFSET_EXTRACTED} if row["id"] == env.ROW_OFFSET_EXTRACTED else row
            for row in self.manifest["spec_rows"]["6"]
        ]
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.ff_samples = self.campaign / env.ITEM6_SAMPLES["extracted-ff_mm"]

    def make_yield(self, corner):
        leg = f"extracted-{corner}"
        # Supply the uncalibrated klt yield-samples output from the new inputs.
        raw = json.loads((self.t1 / env.ITEM6_SAMPLES[leg]).read_text())
        measurement, = raw["measurements"]
        for role, population in (("nominal", measurement), ("negative_control", measurement["negative_control"])):
            source = raw["derivation"][role]
            path = self.campaign / Path(source["path"]).name
            source.update(path=str(path.relative_to(self.root)), content_hash=env.sha256_file(path))
            report = json.loads(path.read_text())
            population["samples"] = [c["measurements"][0]["value"] for c in report["corners"]]
        measurement["name"] = "pkdiff_mv"
        raw["derivation"].pop("input_referral", None)
        result = subprocess.CompletedProcess([], 0, stdout=json.dumps(raw))
        with unittest.mock.patch.object(env.subprocess, "run", return_value=result) as run:
            self.assertEqual(env.main(["--yield-step", corner, "--extracted", "--campaign-dir", "replacement"]), 0)
        for role in ("nominal", "negative_control"):
            self.assertIn(raw["derivation"][role]["path"], run.call_args.args[0])

        samples = self.campaign / env.ITEM6_SAMPLES[leg]
        report = json.loads((self.t1 / env.ITEM6_REPORTS[leg]).read_text())
        report["samples"] = str(samples.relative_to(self.root))
        versioned = samples.with_name(f"qualified-{corner}-v2.json")
        versioned.write_text(json.dumps(report))
        return {"file": str(versioned.relative_to(self.root)), "rows": [env.ROW_OFFSET_EXTRACTED],
                "content_hash": env.sha256_file(samples)}

    def repin_ff(self, samples):
        self.ff_samples.write_text(json.dumps(samples))
        self.citations[-1]["content_hash"] = env.sha256_file(self.ff_samples)
        self.manifest_path.write_text(json.dumps(self.manifest))

    def assert_rejected(self, diagnostic):
        self.assertIn(diagnostic, "\n".join(env._check_tree(self.root)))
        gate = _signoff_gate(self.root)
        self.assertEqual(gate.returncode, 1, gate.stdout + gate.stderr)
        self.assertIn(diagnostic, gate.stdout)

    def test_versioned_campaign_passes_with_archived_samples_preserved(self):
        for corner in env.EXTRACTED_MC_CORNERS:
            path = env.ITEM6_SAMPLES[f"extracted-{corner}"]
            doc = json.loads((self.campaign / path).read_text())
            archive = json.loads((self.t1 / path).read_text())
            self.assertNotEqual(doc["measurements"][0]["samples"], archive["measurements"][0]["samples"])
            for role, source in env.supporting_reports(self.campaign, corner).items():
                self.assertEqual(doc["derivation"][role], {"path": str(source.relative_to(self.root)),
                                                          "content_hash": env.sha256_file(source)})
        self.assertEqual(env._check_tree(self.root), [])
        gate = _signoff_gate(self.root)
        self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)

    def test_characterization_cannot_repin_an_archived_yield(self):
        report = self.root / "sim/characterization-report.md"
        archived = (self.t1 / env.ITEM6_REPORTS["extracted-tt_mm"]).relative_to(self.root)
        for source, expected in [(self.citations[0]["file"], 0), (archived, 1)]:
            with self.subTest(source=source):
                report.write_text(f"## Evidence index\n\n| `{source}` | 1 | offset |\n")
                result = subprocess.run(
                    [sys.executable, str(REPO_ROOT / "scripts/characterization-envelope.py"),
                     "--repo-root", str(self.root), "--update"],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                if expected:
                    self.assertIn("stale", result.stderr)

    def test_coverage_requires_both_distinct_measured_corners(self):
        schematic = self.manifest["evidence"]["6"]
        tt, ff = self.citations
        for entries, missing in (([tt], "ff_mm"), ([ff], "tt_mm"),
                                 ([tt, dict(tt)], "ff_mm"), ([], "tt_mm, ff_mm")):
            with self.subTest(entries=[entry["file"] for entry in entries]):
                self.manifest["evidence"]["6.analog"] = schematic + entries
                self.manifest_path.write_text(json.dumps(self.manifest))
                self.assert_rejected(f"missing extracted offset corner(s): {missing}")

    def test_yield_must_use_the_ratified_limit_settings(self):
        path = self.root / self.citations[-1]["file"]
        original = path.read_text()
        for field, value in (("target_sigma", 1.0), ("min", -30.0), ("max", 30.0)):
            with self.subTest(field=field):
                report = json.loads(original)
                measurement, = report["measurements"]
                measurement["limits"][field] = value
                if field == "target_sigma":
                    measurement["sigma_target"]["k"] = value
                path.write_text(json.dumps(report))
                self.assert_rejected("ratified offset limits")

        # A correct limits header alone cannot vouch for the applied target.
        report = json.loads(original)
        report["measurements"][0]["sigma_target"]["k"] = 1.0
        path.write_text(json.dumps(report))
        self.assert_rejected("ratified offset limits")

    def test_cited_limits_file_and_confidence_override_are_checked(self):
        path = self.root / self.citations[-1]["file"]
        report = json.loads(path.read_text())
        canonical = self.root / report["limits"]
        original_spec = canonical.read_text()
        spec = json.loads(original_spec)
        cited_spec = self.campaign / "limits.json"
        report["limits"] = str(cited_spec.relative_to(self.root))
        path.write_text(json.dumps(report))
        cited_spec.write_text(json.dumps(spec))
        self.assertEqual(env._check_tree(self.root), [])

        spec["measurements"]["vos_ir_mv"]["target_sigma"] = 1.0
        cited_spec.write_text(json.dumps(spec))
        self.assert_rejected("ratified offset limits")

        canonical.write_text(cited_spec.read_text())
        cited_spec.write_text(original_spec)
        self.assert_rejected("ratified offset limits")

        canonical.write_text(original_spec)
        report["confidence"] = 0.50
        path.write_text(json.dumps(report))
        self.assert_rejected("ratified offset limits")

    def test_repinned_archived_samples_or_calibration_are_stale(self):
        archive = json.loads((self.t1 / env.ITEM6_SAMPLES["extracted-ff_mm"]).read_text())
        current = json.loads(self.ff_samples.read_text())
        self.repin_ff(dict(current, measurements=archive["measurements"]))
        self.assert_rejected("samples disagree")

        old = self.t1 / env.FF_CALIB_REPORT
        current["derivation"]["calibration"] = {"path": str(old.relative_to(self.root)),
                                                "content_hash": env.sha256_file(old)}
        self.repin_ff(current)
        self.assert_rejected("stale extracted offset report")

    def test_a_changed_calibration_divisor_is_rejected(self):
        # Double the fitted tt gain and refresh the sample pins: the measured
        # raw draws are unchanged, so samples referred by the old divisor fail.
        calibration = self.campaign / env.EXTRACTED_CALIB_REPORT
        report = json.loads(calibration.read_text())
        for point in report["corners"]:
            point["measurements"][0]["value"] *= 2
        calibration.write_text(json.dumps(report))
        path = self.campaign / env.ITEM6_SAMPLES["extracted-tt_mm"]
        samples = json.loads(path.read_text())
        samples["derivation"]["calibration"]["content_hash"] = env.sha256_file(calibration)
        path.write_text(json.dumps(samples))
        self.citations[0]["content_hash"] = env.sha256_file(path)
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.assert_rejected("tt_mm input referral")
        self.assert_rejected("samples disagree")

    def test_yield_statistics_must_match_the_measured_draws(self):
        path = self.root / self.citations[-1]["file"]
        result = json.loads(path.read_text())
        result["measurements"][0]["distribution"]["mean"] += 1
        path.write_text(json.dumps(result))
        self.assert_rejected("stale yield distribution")

    def test_repinned_calibration_with_an_old_worker_receipt_is_stale(self):
        calibration = self.campaign / env.FF_CALIB_REPORT
        report = json.loads(calibration.read_text())
        report["environment"]["remote"]["runner_netlist_closure"] = [{"sha256": "0" * 64}]
        calibration.write_text(json.dumps(report))
        samples = json.loads(self.ff_samples.read_text())
        samples["derivation"]["calibration"]["content_hash"] = env.sha256_file(calibration)
        self.repin_ff(samples)
        self.assert_rejected("Spot worker receipt")


class OffsetCitationTests(unittest.TestCase):
    def test_qualified_citations_take_precedence_in_both_gates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _stage_inputs(root)
            t1 = env.KLT_T1_DIR.relative_to(REPO_ROOT)
            env._raw_offset_fixture(root / t1)
            path = root / "manifests/sky130-comparator.json"
            manifest = json.loads(path.read_text())
            evidence = manifest["evidence"]
            schematic = [entry for entry in evidence["6"] if "offset_sigma" in entry["rows"]]
            extracted = []
            for corner in env.EXTRACTED_MC_CORNERS:
                leg = f"extracted-{corner}"
                samples = root / t1 / env.ITEM6_SAMPLES[leg]
                extracted.append({"file": str(t1 / env.ITEM6_REPORTS[leg]),
                                  "content_hash": env.sha256_file(samples),
                                  "rows": [env.ROW_OFFSET_EXTRACTED]})

            # Re-pin the yields to their real samples, but give the eight
            # measured legs an obsolete body. The sample pins alone still pass.
            for name in env.EXTRACTED_OFFSET_REPORTS:
                measured = root / t1 / name
                doc = json.loads(measured.read_text())
                doc["environment"]["netlist_sha256"] = "0" * 64
                measured.write_text(json.dumps(doc))

            manifest["spec_rows"]["6.analog"] = [
                {"id": env.ROW_OFFSET}, {"id": env.ROW_OFFSET_EXTRACTED}]
            evidence["6"] = schematic
            evidence["6.analog"] = schematic + extracted
            path.write_text(json.dumps(manifest))
            gate = _signoff_gate(root)
            self.assertEqual(gate.returncode, 1, gate.stdout + gate.stderr)
            for result in ("\n".join(env._check_tree(root)), gate.stdout):
                for name in env.EXTRACTED_OFFSET_REPORTS:
                    self.assertIn(f"stale extracted offset report: {name} ", result)
                for corner in env.EXTRACTED_MC_CORNERS:
                    for source in ("nominal", "negative_control"):
                        self.assertIn(f"stale {source} source for samples-extracted-{corner}", result)

            # The same archive under the shadowed bare key is inert.
            evidence["6"], evidence["6.analog"] = evidence["6.analog"], schematic
            manifest["spec_rows"]["6.analog"] = [{"id": env.ROW_OFFSET}]
            path.write_text(json.dumps(manifest))
            self.assertEqual(env._check_tree(root), [])
            gate = _signoff_gate(root)
            self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)


class PowerRequestTests(unittest.TestCase):
    """The item-5 power request (DR-015). One `klt sim` card over the
    extracted DUT integrates the way `run.py power` does -- the deck, the
    retained periods' window and the transient stop all come from
    power.py -- and `--check` holds the committed report to the committed
    records. Hermetic: no klt, no PDK, no ngspice.
    """

    def test_committed_request_grades_power_at_the_dr015_bound(self):
        doc = json.loads((env.KLT_T1_DIR / POWER).read_text())
        self.assertEqual(doc["netlist"], f"bodies/{env.POWER_BODY}")
        # the same seven graded corners, by the same exclusion, as the others
        self.assertEqual(doc["exclude"], json.loads(
            (env.KLT_T1_DIR / "regen-request.json").read_text())["exclude"])
        meas = doc["measurements"]
        self.assertEqual([m["name"] for m in meas], ["power"])
        self.assertEqual(meas[0]["unit"], "uW")
        self.assertEqual(meas[0]["limits"], {"max": 750.0})
        self.assertEqual(meas[0]["spec_row"], "power")

    def test_card_averages_the_delivered_power_over_the_retained_periods(self):
        p = env.power
        period = p.POWER_PERIOD_NS
        meas = _power_card((env.KLT_T1_DIR / POWER).read_text())
        # power.py's period k window is [t0 + k*P, t0 + (k+1)*P) with t0 one
        # period in; the retained periods are settle..n-1, so their union is
        # [t0 + settle*P, t0 + n*P). Delivered power is positive (-i(Vdd)).
        self.assertEqual(
            meas["spice"],
            ".meas tran power AVG par('-vdd_val*i(vdd)*1e6') "
            f"FROM={period * (p.POWER_SETTLE_PERIODS + 1):g}n "
            f"TO={period * (p.POWER_N_PERIODS + 1):g}n",
        )
        # power.py's SIGN check, as a plausibility bound: a sign error reads
        # negative and must not grade pass against a one-sided maximum.
        self.assertEqual(meas["plausible_range"], {"min": 0})

    def test_analysis_is_the_transient_power_pys_deck_runs(self):
        p = env.power
        doc = json.loads((env.KLT_T1_DIR / POWER).read_text())
        deck = p._power_deck(
            env._StubPdkInfo(), "tt", 27.0, "x", period_ns=p.POWER_PERIOD_NS,
            duty=p.POWER_DUTY, vindiff_mv=p.POWER_VINDIFF_MV,
            cload_ff=p.POWER_CLOAD_FF, n_periods=p.POWER_N_PERIODS,
            vdd=p.POWER_VDD_MAX)
        self.assertIn(f"tran {doc['analysis']['args']}".replace("n ", "n ", 1), deck)

    def test_request_follows_the_driver_inputs(self):
        # power.py's settling, period count, bound and supply top move in
        # memory; the window, the stop and the limit move with them.
        p = env.power
        with unittest.mock.patch.object(p, "POWER_SETTLE_PERIODS", 4), \
             unittest.mock.patch.object(p, "POWER_N_PERIODS", 10), \
             unittest.mock.patch.object(p, "POWER_TARGET_UW", 600.0), \
             unittest.mock.patch.object(p, "POWER_VDD_MAX", 2.0):
            doc = json.loads(env._emit_requests(None)[POWER])
        meas = _power_card(json.dumps(doc))
        self.assertEqual(meas["limits"], {"max": 600.0})
        self.assertIn("FROM=50n TO=110n", meas["spice"])
        self.assertEqual(doc["analysis"]["args"], "0.005n 110.1n")

    def test_body_is_run_pys_power_deck_on_the_extracted_dut(self):
        p = env.power
        body = (env.KLT_T1_DIR / POWER_BODY).read_text()
        self.assertEqual(env._shared.dut_provenance(), "schematic")
        self.assertEqual(
            body, env._extracted_power_body(env._StubPdkInfo(), env.PEX_FRAGMENT))
        # machinery klt sim owns is omitted; the stimulus, loads and the
        # extracted DUT are the driver's own lines
        lines = body.splitlines()
        self.assertFalse(
            any(l.strip() in (".control", ".end") or l.startswith((".lib ", ".temp "))
                for l in lines), "klt sim's own cards survived in the body")
        self.assertNotIn("wrdata", body)
        self.assertIn(f".param vdd_val = {p.POWER_VDD_MAX:g}", body)
        self.assertIn(f"Vclk CLK 0 PULSE(0 {{vdd_val}} {p.POWER_PERIOD_NS}n", body)
        self.assertIn(f"Cloadp OUTP 0 {p.POWER_CLOAD_FF}f", body)
        pex = env.PEX_FRAGMENT.read_text()
        self.assertIn(next(l for l in pex.splitlines() if l.startswith("XM_")), body)
        schematic = (env.FRAGMENT).read_text()
        self.assertNotIn(next(l for l in schematic.splitlines() if l.startswith("XM_")), body)

    def _staged(self, mutate):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _stage_inputs(root)
            mutate(root)
            return env._check_tree(root)

    def test_committed_report_measures_what_the_records_measured(self):
        self.assertEqual(env._check_tree(env.REPO_ROOT), [])

    def test_power_record_with_stored_evidence_passes_both_gates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _stage_inputs(root)
            rid = env.POWER_RECORD_IDS["tt", 27]
            path = root / env.POWER_RECORDS_REL / f"{rid}.md"
            manifest = evidence_store.manifest_path(root, "comparator-decision", rid)
            entries = [
                {"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                for name, data in (("power.log", b"log"), ("deck.spice", b"deck"))
            ]
            with path.open("a") as record:
                record.write(evidence_store.summary_section(
                    str(manifest.relative_to(root)), {"entries": entries}, []))
            self.assertEqual(env._check_tree(root), [])
            gate = _signoff_gate(root)
            self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)

    def test_power_record_requires_one_point_in_one_power_table(self):
        rid = env.POWER_RECORD_IDS["tt", 27]
        record = (REPO_ROOT / env.POWER_RECORDS_REL / f"{rid}.md").read_text()
        dut_hash = hashlib.sha256((REPO_ROOT / "layout/comparator.pex.spice").read_bytes()).hexdigest()
        table = next(block for block in record.split("\n\n") if block.startswith("| Corner |"))
        _, divider, point = table.splitlines()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / f"{rid}.md"
            for case, text in (("missing row", record.replace(point, "")),
                               ("two rows", record.replace(point, point + "\n" + point)),
                               ("two tables", record + "\n" + table)):
                with self.subTest(case=case):
                    path.write_text(text)
                    with self.assertRaisesRegex(ValueError, "expected one power measurement row"):
                        power_record_uw(path, "tt", 27, dut_hash)
            # Without the divider, two data rows must not look like one point.
            path.write_text(record.replace(divider, point))
            with self.assertRaisesRegex(ValueError, "malformed power measurement table"):
                power_record_uw(path, "tt", 27, dut_hash)

    def test_archived_power_report_with_its_own_pin_is_stale(self):
        def cite_archive(root: Path):
            manifest_path = root / "manifests/sky130-comparator.json"
            manifest = json.loads(manifest_path.read_text())
            entry = next(e for e in manifest["evidence"]["5"] if "power" in e["rows"])
            archive = Path(entry["file"]).with_name("report-power.json")
            shutil.copy2(REPO_ROOT / archive, root / archive)
            report = json.loads((root / archive).read_text())
            entry.update(file=str(archive), content_hash=report["provenance"]["input"]["content_hash"])
            manifest_path.write_text(json.dumps(manifest))

            # Even a tier report that graded item 5 met must not certify this citation.
            gate = _signoff_gate(root)
            self.assertEqual(gate.returncode, 1, gate.stderr)
            self.assertIn(f"stale power report: {archive}", gate.stdout)

        problems = self._staged(cite_archive)
        self.assertTrue(any("stale power report" in p and "report-power.json" in p
                            for p in problems), problems)

    def test_report_check_bites_on_a_value_the_records_do_not_support(self):
        def inflate(root: Path):
            manifest_path = root / "manifests/sky130-comparator.json"
            manifest = json.loads(manifest_path.read_text())
            entry = next(e for e in manifest["evidence"]["5"] if "power" in e["rows"])
            path = root / entry["file"]
            doc = json.loads(path.read_text())
            doc["corners"][0]["measurements"][0]["value"] *= 1 + 2 * env.power.POWER_CONV_TOL
            alternate = path.with_name("alternate-power.json")
            alternate.write_text(json.dumps(doc))
            entry["file"] = str(alternate.relative_to(root))
            manifest_path.write_text(json.dumps(manifest))
        problems = self._staged(inflate)
        self.assertEqual(len(problems), 1, problems)
        self.assertRegex(problems[0], r"disagrees with record 2026\d{4}-\d{6}-[0-9a-f]+ \(")

    def test_later_record_at_another_duty_does_not_replace_campaign_evidence(self):
        def add_record(root: Path):
            point = ("ss", -40)
            record_id = env.POWER_RECORD_IDS[point]
            path = root / env.POWER_RECORDS_REL / f"{record_id}.md"
            stamp, commit = record_id.rsplit("-", 1)
            later_stamp = datetime.strptime(stamp, "%Y%m%d-%H%M%S") + timedelta(seconds=1)
            later = path.with_name(f"{later_stamp:%Y%m%d-%H%M%S}-{commit}.md")
            self.assertGreater(later.stem, record_id)

            dut_hash = hashlib.sha256((root / "layout/comparator.pex.spice").read_bytes()).hexdigest()
            measured = power_record_uw(path, *point, dut_hash)
            different = measured * 1.3
            text = path.read_text().replace(record_id, later.stem)
            text = text.replace(f"| {measured:g} |", f"| {different:g} |")
            later.write_text(text)
            self.assertGreater(
                abs(power_record_uw(later, *point, dut_hash) / measured - 1),
                env.power.POWER_CONV_TOL,
            )
            self.assertIn("evaluate duty 0.5", text)
            later.write_text(text.replace("evaluate duty 0.5", "evaluate duty 0.7"))
        self.assertEqual(self._staged(add_record), [])

    def test_reference_requires_passing_record_and_point_self_checks(self):
        for before, after in (("**Overall**: PASS", "**Overall**: FAIL"),
                              ("| OK |", "| CONVERGENCE: spread exceeds tolerance |")):
            with self.subTest(after=after):
                def fail_check(root: Path):
                    path = root / env.POWER_RECORDS_REL / "20261226-051458-9ed3d26.md"
                    path.write_text(path.read_text().replace(before, after))
                (problem,) = self._staged(fail_check)
                self.assertIn("20261226-051458-9ed3d26", problem)
                self.assertIn("self-check", problem)

    def test_report_must_identify_the_measured_body_even_when_the_pin_matches(self):
        def change_measured_body(root: Path):
            path = root / "sim/comparator-decision/klt-t1" / env.POWER_REPORT
            report = json.loads(path.read_text())
            report["environment"]["netlist_sha256"] = "0" * 64
            path.write_text(json.dumps(report))

        (problem,) = self._staged(change_measured_body)
        self.assertIn("stale power report", problem)

    def test_record_on_a_different_extraction_cannot_support_the_power_report(self):
        def change_dut(root: Path):
            record_id = env.POWER_RECORD_IDS["ss", -40]
            path = root / env.POWER_RECORDS_REL / f"{record_id}.md"
            dut_hash = hashlib.sha256((root / "layout/comparator.pex.spice").read_bytes()).hexdigest()
            path.write_text(path.read_text().replace(dut_hash, "0" * 64))

        (problem,) = self._staged(change_dut)
        self.assertIn("record measured a different DUT netlist", problem)

    def test_report_check_bites_on_a_missing_record_and_a_missing_corner(self):
        def drop_record(root: Path):
            for record in (root / "sim/comparator-decision/records").glob("*.md"):
                record.unlink()
        problems = self._staged(drop_record)
        self.assertEqual(len(problems), 7, problems)
        self.assertTrue(any("no extracted power record at ss/-40.0C" in p for p in problems), problems)

        def drop_corner(root: Path):
            path = root / f"sim/comparator-decision/klt-t1/{env.ITEM5_REPORTS['power']}"
            doc = json.loads(path.read_text())
            doc["corners"].pop()
            path.write_text(json.dumps(doc))
        (problem,) = self._staged(drop_corner)
        self.assertRegex(problem, r"not the seven graded corners")


if __name__ == "__main__":
    unittest.main()
