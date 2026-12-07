"""Unit tests for sim/harness/*.py -- pure logic only, no ngspice/PDK
required (mirrors gf180-sar-adc's sim/tests/test_harness.py convention of a
PDK-free unit-test stage ahead of the end-to-end simulation stages; see
sim/selftest.sh stage 1/4).

Ported (issue #8) from 2AMLogic/sky130-sar-adc's sim/tests/test_harness.py
(commit b80c144efbf467a586f728726cabb25c1eb5a1f2) -- unchanged, byte-for-
byte logic; every test here exercises the harness modules themselves
(pdk/corners/toolchain/evidence/testbench/runner/mc_runner), none of
which carry any ADC-specific behavior (verified while porting -- see
sim/README.md "Provenance"). Docstring references to "issue #NNN" below
are the ORIGINAL sky130-sar-adc issue numbers each test/regression was
written against, kept as historical citations, not this repo's own issue
numbering."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SIM_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SIM_DIR))

from harness import corners, evidence, measure, record, runner  # noqa: E402
from harness import evidence_store, mc_runner, pdk, testbench, toolchain  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_evidence_store import _fake_put  # noqa: E402


def _fake_pdk_info(**overrides) -> SimpleNamespace:
    fields = {
        "found": True,
        "variant": "sky130A",
        "variant_dir": Path("/fake/sky130A"),
        "ngspice_lib": "/fake/sky130.lib.spice",
        "error": "",
    }
    return SimpleNamespace(**(fields | overrides))


def _write_tb_manifest(tmp, manifest, fragment_text="R1 vdd 0 1k\n") -> Path:
    tb_dir = Path(tmp) / manifest["name"] / "testbench"
    tb_dir.mkdir(parents=True)
    (tb_dir / manifest["netlist_fragment"]).write_text(fragment_text)
    path = tb_dir / "tb.json"
    path.write_text(json.dumps(manifest))
    return path


class TestMeasureParse(unittest.TestCase):
    def test_parses_let_print_lines(self):
        log = "\n".join(
            [
                "Doing analysis at TEMP = 27.000000 and TNOM = 27.000000",
                "vgs_nfet = 7.036455e-01",
                "vdiv_ratio = 5.000000e-01",
                "not a measurement line",
            ]
        )
        parsed = measure.parse(log, ["vgs_nfet", "vdiv_ratio", "missing"])
        self.assertAlmostEqual(parsed["vgs_nfet"], 0.7036455)
        self.assertAlmostEqual(parsed["vdiv_ratio"], 0.5)
        self.assertNotIn("missing", parsed)

    def test_first_occurrence_wins(self):
        log = "x = 1.0\nx = 2.0\n"
        parsed = measure.parse(log, ["x"])
        self.assertEqual(parsed["x"], 1.0)


class TestCorners(unittest.TestCase):
    def test_mismatch_corner_for(self):
        self.assertEqual(corners.mismatch_corner_for("tt"), "tt_mm")
        with self.assertRaises(ValueError):
            corners.mismatch_corner_for("not_a_corner")

    def test_corner_id_format(self):
        self.assertEqual(corners.corner_id("ss", -40, 1.62), "ss_-40c_1.62v")
        self.assertEqual(corners.corner_id("tt", 27, 1.8), "tt_27c_1.80v")

    def test_supply_points_tolerance(self):
        pts = corners.supply_points(1.8, 0.10)
        self.assertEqual(pts, [1.62, 1.8, 1.98])

    def test_supply_points_zero_tolerance(self):
        self.assertEqual(corners.supply_points(1.8, 0.0), [1.8])

    def test_corner_matrix_summary_line_format(self):
        # Exact string shared by every experiment driver's "Corner matrix
        # run" evidence-record bullet (sky130-sar-adc issue #127) -- must stay
        # byte-identical to the inline format it replaced.
        line = corners.corner_matrix_summary_line(
            ["ff", "ss", "tt"], [-40.0, 27.0, 125.0], [1.62, 1.8, 1.98], 9
        )
        self.assertEqual(
            line,
            "- **Corner matrix run**: process=['ff', 'ss', 'tt'], "
            "temperature_c=[-40.0, 27.0, 125.0], supply_v=[1.62, 1.8, 1.98] "
            "(9 points, one-at-a-time per sim/README.md)",
        )

    def test_oat_grid_baseline_only(self):
        # All axes collapse to a single (baseline-only) value -> just the
        # baseline point, no duplicates.
        grid = corners.oat_grid("tt", 27, 1.8, ["tt"], [27], [1.8])
        self.assertEqual(grid, [("tt", 27, 1.8)])

    def test_oat_grid_single_axis_sweep(self):
        # Sweeping only the process axis: baseline point plus the other
        # process corners, each with temp/supply held at baseline.
        grid = corners.oat_grid("tt", 27, 1.8, ["tt", "ss", "ff"], [27], [1.8])
        self.assertEqual(
            grid,
            [
                ("tt", 27, 1.8),
                ("ss", 27, 1.8),
                ("ff", 27, 1.8),
            ],
        )

    def test_oat_grid_dedup_when_axis_value_equals_baseline(self):
        # The baseline process corner ("tt") also appears in the swept
        # process-corner list -- it must not be added twice.
        grid = corners.oat_grid("tt", 27, 1.8, ["tt", "ss"], [27], [1.8])
        self.assertEqual(grid, [("tt", 27, 1.8), ("ss", 27, 1.8)])
        self.assertEqual(len(grid), len(set(grid)))

    def test_oat_grid_full_three_axis_shape(self):
        # Full three-axis OAT star: 1 baseline + (|process|-1) +
        # (|temp|-1) + (|supply|-1) points, matching the star-not-factorial
        # shape the docstring describes.
        process_corners = ["tt", "ss", "ff", "sf", "fs"]
        temps_c = [-40, 27, 125]
        supply_v = [1.62, 1.8, 1.98]
        grid = corners.oat_grid("tt", 27, 1.8, process_corners, temps_c, supply_v)
        self.assertEqual(len(grid), 1 + 4 + 2 + 2)
        self.assertEqual(len(grid), len(set(grid)))
        self.assertEqual(grid[0], ("tt", 27, 1.8))


class TestEvidence(unittest.TestCase):
    def test_sha256_is_deterministic(self):
        a = evidence.sha256_text("hello")
        b = evidence.sha256_text("hello")
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)

    def test_sha256_differs_on_content_change(self):
        self.assertNotEqual(evidence.sha256_text("a"), evidence.sha256_text("b"))

    def test_record_id_shape(self):
        rid = evidence.new_record_id()
        # <YYYYMMDD>-<HHMMSS>-<short-sha-or-nogit>
        parts = rid.split("-")
        self.assertGreaterEqual(len(parts), 3)
        self.assertEqual(len(parts[0]), 8)
        self.assertEqual(len(parts[1]), 6)


def _race_worker(args):
    exp, rid = args
    r = evidence.reserve_record(Path(exp), ("corners",), record_id=rid)
    return r.record_id


class TestReservation(unittest.TestCase):
    """Issue #144: atomic exclusive-create reservation of evidence IDs."""

    RID = "20260101-000000-abc1234"

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.exp = Path(self._td.name)

    def test_frozen_time_and_commit_never_share_an_id(self):
        import datetime as dt
        frozen = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        with mock.patch.object(evidence, "_utcnow", return_value=frozen), \
                mock.patch.object(evidence, "_short_sha", return_value="abc1234"):
            self.assertEqual(evidence.new_record_id(), self.RID)
            a = evidence.reserve_record(self.exp, ("corners",))
            b = evidence.reserve_record(self.exp, ("corners",))
        self.assertEqual(a.record_id, self.RID)
        self.assertEqual(b.record_id, "20260101-000001-abc1234")
        self.assertNotEqual(a.record_path, b.record_path)

    def test_prepopulated_namespace_left_byte_identical(self):
        (self.exp / "records").mkdir()
        (self.exp / "netlist-snapshots").mkdir()
        (self.exp / "corners" / self.RID).mkdir(parents=True)
        files = {
            self.exp / "records" / f"{self.RID}.md": b"summary\n",
            self.exp / "netlist-snapshots" / f"{self.RID}.spice": b"* snap\n",
            self.exp / "corners" / self.RID / "tt.log": b"raw log\n",
        }
        for path, data in files.items():
            path.write_bytes(data)
        r = evidence.reserve_record(self.exp, ("corners",), record_id=self.RID)
        self.assertEqual(r.record_id, "20260101-000001-abc1234")
        for path, data in files.items():
            self.assertEqual(path.read_bytes(), data)

    def test_populated_snapshot_or_logs_without_record_are_skipped(self):
        (self.exp / "netlist-snapshots").mkdir()
        snap = self.exp / "netlist-snapshots" / f"{self.RID}.spice"
        snap.write_bytes(b"orphan\n")
        r = evidence.reserve_record(self.exp, ("corners",), record_id=self.RID)
        self.assertEqual(r.record_id, "20260101-000001-abc1234")
        self.assertEqual(snap.read_bytes(), b"orphan\n")
        # our backed-out stub for the skipped ID must not linger
        self.assertFalse((self.exp / "records" / f"{self.RID}.md").exists())
        (self.exp / "corners" / "20260101-000002-abc1234").mkdir(parents=True)
        r2 = evidence.reserve_record(self.exp, ("corners",), record_id=r.record_id)
        self.assertEqual(r2.record_id, "20260101-000003-abc1234")

    def test_exhausted_attempts_fail_clearly(self):
        with mock.patch.object(evidence, "MAX_RESERVE_ATTEMPTS", 2):
            evidence.reserve_record(self.exp, record_id=self.RID)
            evidence.reserve_record(self.exp, record_id=self.RID)
            with self.assertRaises(evidence.RecordCollisionError):
                evidence.reserve_record(self.exp, record_id=self.RID)

    def test_exclusive_writes_refuse_to_truncate(self):
        p = self.exp / "x.log"
        p.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            evidence.write_new_text(p, "new")
        self.assertEqual(p.read_bytes(), b"keep")
        (self.exp / "netlist-snapshots").mkdir()
        (self.exp / "netlist-snapshots" / f"{self.RID}.spice").write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            evidence.write_netlist_snapshot_text(self.exp, self.RID, "new")

    def test_publish_replaces_only_reservation_stub(self):
        r = evidence.reserve_record(self.exp, record_id=self.RID)
        self.assertIn(evidence.RESERVATION_MARKER, r.record_path.read_text())
        evidence.publish_record(r.record_path, "# final\n")
        self.assertEqual(r.record_path.read_text(), "# final\n")
        with self.assertRaises(evidence.RecordCollisionError):
            evidence.publish_record(r.record_path, "# other\n")
        self.assertEqual(r.record_path.read_text(), "# final\n")

    def test_concurrent_processes_get_distinct_namespaces(self):
        import multiprocessing as mp
        n = 6
        with mp.get_context("spawn").Pool(2) as pool:
            ids = pool.map(_race_worker, [(str(self.exp), self.RID)] * n)
        self.assertEqual(len(set(ids)), n)
        stubs = sorted(p.name for p in (self.exp / "records").iterdir())
        self.assertEqual(stubs, sorted(f"{i}.md" for i in ids))
        for i in ids:
            self.assertTrue((self.exp / "corners" / i).is_dir())

    def test_normal_runner_evidence_links_and_collision_does_not_overwrite(self):
        manifest = mock.MagicMock()
        manifest.experiment_dir = self.exp
        frag = self.exp / "frag.spice"
        frag.write_text("* dut\n")
        manifest.netlist_fragment = frag
        manifest.measure = {}
        manifest.checks = {}
        pt = runner.CornerPointResult(
            process_corner="tt", temp_c=27, supply_v=1.8, corner_id="tt_27_1p80",
            measures={}, log_path=self.exp / "corners" / self.RID / "tt_27_1p80.log",
            log_text="LOG\n", ok=True,
        )
        res = runner.RunResult(manifest=manifest, points=[pt], record_id=self.RID,
                               netlist_sha256="0" * 64, netlist_text=frag.read_text(),
                               overall_ok=True)
        # prior published record under the proposed ID must survive
        (self.exp / "records").mkdir()
        prior = self.exp / "records" / f"{self.RID}.md"
        prior.write_bytes(b"prior\n")
        info = mock.MagicMock(found=True, variant="v")
        with mock.patch.object(runner.pdk, "resolve", return_value=info), \
                mock.patch.object(runner.pdk, "resolved_commit", return_value="c"), \
                mock.patch.object(evidence, "environment_block", return_value=["env"]), \
                mock.patch.object(evidence, "REPO_ROOT", self.exp), \
                mock.patch.object(evidence_store, "put_files", _fake_put), \
                mock.patch.object(runner.corners_mod, "corner_matrix_summary_line",
                                  return_value="line", create=True), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                out = runner.write_evidence(res, {}, supersedes="prev-id")
            except Exception as e:  # pragma: no cover - surface unexpected shape
                self.fail(f"write_evidence raised {e!r}")
        self.assertEqual(prior.read_bytes(), b"prior\n")
        self.assertEqual(res.record_id, "20260101-000001-abc1234")
        text = out.read_text()
        self.assertNotIn(evidence.RESERVATION_MARKER, text)
        self.assertIn("prev-id", text)
        # raw bytes go to the artifact store (issue #198): only the manifest
        # and the record are written; nothing lands under corners/ or
        # netlist-snapshots/.
        self.assertFalse((self.exp / "corners").exists())
        self.assertFalse((self.exp / "netlist-snapshots").exists())
        manifest_doc = json.loads(
            (self.exp / "manifests" / "artifacts"
             / f"{self.exp.name}-{res.record_id}.manifest.json").read_text())
        self.assertEqual(
            [e["name"] for e in manifest_doc["entries"]],
            [f"sim/{self.exp.name}/corners/{res.record_id}/tt_27_1p80.log",
             f"sim/{self.exp.name}/netlist-snapshots/{res.record_id}.spice"])
        self.assertIn("## Stored evidence", text)


class TestRecordByteIdentity(unittest.TestCase):
    """record.begin_record()/finalize_record() -- extracted (issue #240)
    from the two byte-identical heads/tails of runner.write_evidence() and
    mc_runner.write_evidence(). sim/ records are append-only evidence, so
    the extraction's acceptance bar is that the emitted record text is
    byte-identical to the pre-extraction code's: the goldens below were
    captured from the pre-extraction write_evidence() bodies over these
    exact fixtures and patches (pdk/ngspice/git identity mocked, the real
    environment_block + footer_lines + corner_matrix_summary_line left
    running), and each test asserts equality with the record_text handed
    to the (mocked) evidence_store.store_run()."""

    _PDK = SimpleNamespace(found=True, variant="sky130A")

    @staticmethod
    def _fake_store_run(captured: dict) -> callable:
        def fake(**kw):
            captured["text"] = kw["record_text"]
            return kw["experiment_dir"] / "manifests" / "x.json"
        return fake

    def _patches(self, root: Path, captured: dict, ngspice_version: str = "ngspice-44"):
        return [
            mock.patch.object(pdk, "resolve", return_value=self._PDK),
            mock.patch.object(pdk, "resolved_commit", return_value="0123456789abcdef"),
            mock.patch.object(toolchain, "_ngspice_version", return_value=ngspice_version),
            mock.patch.object(evidence, "git_info", return_value=evidence.GitInfo(
                commit="c0ffee0", branch="main", dirty=False)),
            mock.patch.object(evidence, "REPO_ROOT", root),
            mock.patch.object(evidence_store, "store_run", self._fake_store_run(captured)),
        ]

    RUNNER_GOLDEN = """# Record 20260101-000000-abc1234

- **Record ID**: 20260101-000000-abc1234
- **Claim**: harness corner smoke passes its own checks
- **Netlist provenance**: schematic (`sim/harness-corner-smoke/testbench.spice`)
- **Corner matrix run**: process=['ss', 'tt'], temperature_c=[-40, 27], supply_v=[1.7, 1.8] (2 points, one-at-a-time per sim/README.md)
- **Note**: golden note
- **Overall**: FAIL

## Per-corner results

| corner-id | vgs_nfet | vdiv_ratio | pass/fail |
|---|---|---|---|
| `tt_27_1p80` | 0.7 | 0.5 | PASS |
| `ss_m40_1p70` | 0.65 | 0.48 | FAIL: vdiv_ratio=0.48 < min 0.49 |

## Per-axis sensitivity (spread %, other axes held at baseline)

| measurement | process | temperature | supply |
|---|---|---|---|
| `vgs_nfet` | 7.1 | 1.2 | 0.3 |
| `vdiv_ratio` | 4.2 | 0.8 | 0.1 |

## Environment

- PDK: sky130A @ 0123456789abcdef
- ngspice: ngspice-44
- Harness: sim/harness 0.1.0
- git: `c0ffee0` on `main` (clean)
- DUT netlist sha256: `0000000000000000000000000000000000000000000000000000000000000000`

- **Supersedes**: prev-id

Written by `sim/run_corners.py`. Append-only: never edit or delete this file -- a re-run or correction mints a new record-id and points back here via **Supersedes** (see `sim/README.md`).
"""

    def test_runner_record_text_is_byte_identical_to_pre_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = root / "sim" / "harness-corner-smoke"
            exp.mkdir(parents=True)
            frag = exp / "testbench.spice"
            frag.write_text("* dut netlist\n.include sky130.lib.spice\n.end\n")
            manifest = mock.MagicMock()
            manifest.experiment_dir = exp
            manifest.netlist_fragment = frag
            manifest.claim = "harness corner smoke passes its own checks"
            manifest.measure = {"vgs_nfet": {}, "vdiv_ratio": {}}
            manifest.checks = {}
            pts = [
                runner.CornerPointResult(
                    process_corner="tt", temp_c=27, supply_v=1.8, corner_id="tt_27_1p80",
                    measures={"vgs_nfet": 0.7, "vdiv_ratio": 0.5},
                    log_path=exp / "corners" / "20260101-000000-abc1234" / "tt_27_1p80.log",
                    log_text="LOG-TT\n", ok=True,
                ),
                runner.CornerPointResult(
                    process_corner="ss", temp_c=-40, supply_v=1.7, corner_id="ss_m40_1p70",
                    measures={"vgs_nfet": 0.65, "vdiv_ratio": 0.48},
                    log_path=exp / "corners" / "20260101-000000-abc1234" / "ss_m40_1p70.log",
                    log_text="LOG-SS\n", ok=False,
                    check_failures=["vdiv_ratio=0.48 < min 0.49"],
                ),
            ]
            spreads = {
                "vgs_nfet": {"process": 7.1, "temperature": 1.2, "supply": 0.3},
                "vdiv_ratio": {"process": 4.2, "temperature": 0.8, "supply": 0.1},
            }
            res = runner.RunResult(
                manifest=manifest, points=pts, record_id="20260101-000000-abc1234",
                netlist_sha256="0" * 64, netlist_text=frag.read_text(), overall_ok=False,
            )
            captured: dict = {}
            with contextlib.ExitStack() as stack:
                for p in self._patches(root, captured):
                    stack.enter_context(p)
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                out = runner.write_evidence(res, spreads, note="golden note",
                                            supersedes="prev-id")
        self.assertEqual(captured["text"], self.RUNNER_GOLDEN)
        self.assertEqual(
            out, exp / "records" / "20260101-000000-abc1234.md")

    MC_GOLDEN = """# Monte Carlo record 20260202-000000-def5678

- **Record ID**: 20260202-000000-def5678
- **Claim**: mc smoke separates mismatch from the negative control
- **Netlist provenance**: schematic (`sim/mc-smoke/testbench.spice`)
- **Statistical convention**: mismatch corner `tt_mm`, N=2, seed=7 (draws use seed, seed+1, ..., seed+N-1), PVT point process=tt temp=27C supply=1.8V
- **Negative control**: N=2 draws at the plain `tt` corner (mismatch DISABLED), same seed sequence -- PASS (stdev == 0 on every measurement)
- **Positive control**: N=2 draws at the `tt_mm` corner (mismatch ENABLED) must show stdev strictly greater than each measurement's `min_stdev` floor (default 0.0) -- PASS
- **Note**: golden mc note
- **Overall**: PASS

## Distributions (mismatch-enabled draws)

| measurement | N | mean | stdev | min | max |
|---|---|---|---|---|---|
| `vgs_nfet` | 2 | 0.702 | 0.002 | 0.7 | 0.704 |
| `vdiv_ratio` | 2 | 0.501 | 0.001 | 0.5 | 0.502 |

## Negative control (mismatch-disabled draws)

| measurement | N | mean | stdev (must be 0) | min | max |
|---|---|---|---|---|---|
| `vgs_nfet` | 2 | 0.7 | 0 | 0.7 | 0.7 |
| `vdiv_ratio` | 2 | 0.5 | 0 | 0.5 | 0.5 |

## Environment

- PDK: sky130A @ 0123456789abcdef
- ngspice: ngspice-44
- Harness: sim/harness 0.1.0
- git: `c0ffee0` on `main` (clean)
- DUT netlist sha256: `1111111111111111111111111111111111111111111111111111111111111111`
- MC seed: 7
- MC N: 2

- **Supersedes**: (none)

Written by `sim/monte_carlo.py`. Append-only: never edit or delete this file -- a re-run or correction mints a new record-id and points back here via **Supersedes** (see `sim/README.md`).
"""

    def test_mc_record_text_is_byte_identical_to_pre_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = root / "sim" / "mc-smoke"
            exp.mkdir(parents=True)
            frag = exp / "testbench.spice"
            frag.write_text("* mc dut netlist\n.include sky130.lib.spice\n.end\n")
            manifest = mock.MagicMock()
            manifest.experiment_dir = exp
            manifest.netlist_fragment = frag
            manifest.claim = "mc smoke separates mismatch from the negative control"
            manifest.measure = {"vgs_nfet": {}, "vdiv_ratio": {}}
            manifest.checks = {"vgs_nfet": {"min_stdev": 1e-3}}

            def draw(seed, vgs, vdiv):
                return mc_runner.Draw(
                    seed=seed, measures={"vgs_nfet": vgs, "vdiv_ratio": vdiv},
                    log_text=f"LOG-seed{seed}\n")

            res = mc_runner.McResult(
                manifest=manifest, process_corner="tt", mismatch_corner="tt_mm",
                temp_c=27, supply_v=1.8, seed=7, n=2,
                draws=[draw(7, 0.700, 0.500), draw(8, 0.704, 0.502)],
                negative_control_draws=[draw(7, 0.700, 0.500), draw(8, 0.700, 0.500)],
                record_id="20260202-000000-def5678", netlist_sha256="1" * 64,
                netlist_text=frag.read_text(),
            )
            captured: dict = {}
            with contextlib.ExitStack() as stack:
                for p in self._patches(root, captured):
                    stack.enter_context(p)
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                out = mc_runner.write_evidence(res, note="golden mc note", supersedes="")
        self.assertEqual(captured["text"], self.MC_GOLDEN)
        self.assertEqual(out, exp / "records" / "20260202-000000-def5678.md")


class TestHarnessNetlistSnapshot(unittest.TestCase):
    """Issue #552: the generic PVT and Monte Carlo writers must hash and
    archive the SAME read of the DUT fragment -- the harness counterpart of
    sim/tests/test_comparator_decision.py::TestDutRecordSnapshot (#547).

    Before the fix, runner.run()/mc_runner.run() hashed one read_text() of
    manifest.netlist_fragment and record.finalize_record() re-read the path
    for the netlist-snapshots/ blob, so a fragment edited while the sweep
    ran published a `- DUT netlist sha256:` line identifying text other than
    the bytes stored beside it. Each test drives the real run() and
    write_evidence() with simulation and storage stubbed: store_run() is
    captured so the assertions see exactly the record text and blobs handed
    to the artifact store."""

    RID = "20260101-000000-abc1234"
    ORIGINAL = "* original DUT\n.end\n"
    CHANGED = "* changed DUT\n.end\n"

    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.exp = self.root / "sim" / "harness-corner-smoke"
        self.exp.mkdir(parents=True)
        self.stored: dict = {}
        stack.enter_context(mock.patch.object(pdk, "resolve", return_value=_fake_pdk_info()))
        stack.enter_context(mock.patch.object(pdk, "resolved_commit", return_value="0123456789abcdef"))
        stack.enter_context(mock.patch.object(toolchain, "_ngspice_version", return_value="ngspice-44"))
        stack.enter_context(mock.patch.object(evidence, "git_info", return_value=evidence.GitInfo(
            commit="c0ffee0", branch="main", dirty=False)))
        stack.enter_context(mock.patch.object(evidence, "REPO_ROOT", self.root))
        stack.enter_context(mock.patch.object(evidence, "new_record_id", return_value=self.RID))
        stack.enter_context(mock.patch.object(evidence_store, "store_run", self._capture_store_run))
        # Rendering re-reads the fragment per deck; stub it so the only
        # reads counted below are the evidence reads these tests are about.
        stack.enter_context(mock.patch.object(testbench, "_render_body", return_value=[]))
        stack.enter_context(mock.patch.object(toolchain, "run_ngspice", return_value="LOG\n"))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def _capture_store_run(self, **kw):
        self.stored = kw
        return kw["experiment_dir"] / "manifests" / "x.json"

    def _manifest(self, netlist_fragment) -> testbench.Manifest:
        return testbench.Manifest(
            experiment_dir=self.exp, name="harness-corner-smoke", claim="c",
            netlist_fragment=netlist_fragment, nominal_supply_v=1.8, supply_tolerance=0.0,
            temperatures_c=[27.0], process_corners=["tt"], measure={}, checks={},
        )

    def _changing_fragment(self) -> mock.Mock:
        """A fragment stand-in whose every read_text() returns the file's
        current text and then replaces the file, so a second read sees
        changed bytes (the #547 TestDutRecordSnapshot seam)."""
        path = self.exp / "testbench.spice"
        path.write_text(self.ORIGINAL)
        source = mock.Mock(spec=Path)
        source.relative_to.return_value = Path("sim/harness-corner-smoke/testbench.spice")

        def read_then_change():
            text = path.read_text()
            path.write_text(self.CHANGED)
            return text

        source.read_text.side_effect = read_then_change
        return source

    def _pvt(self, manifest):
        result, axis_spreads = runner.run(manifest, quiet=True)
        runner.write_evidence(result, axis_spreads)

    def _mc(self, manifest):
        result = mc_runner.run(manifest, "tt", 27.0, 1.8, seed=7, n=2, quiet=True)
        mc_runner.write_evidence(result)

    def assert_snapshot_matches_published_digest(self) -> str:
        snapshot = self.stored["blobs"][f"netlist-snapshots/{self.RID}.spice"]
        digest = hashlib.sha256(snapshot.encode("utf-8")).hexdigest()
        self.assertIn(
            f"- DUT netlist sha256: `{digest}`", self.stored["record_text"].splitlines()
        )
        return snapshot

    def test_pvt_writer_archives_the_text_it_hashed(self):
        source = self._changing_fragment()
        self._pvt(self._manifest(source))
        self.assertEqual(self.assert_snapshot_matches_published_digest(), self.ORIGINAL)
        source.read_text.assert_called_once_with()

    def test_mc_writer_archives_the_text_it_hashed(self):
        source = self._changing_fragment()
        self._mc(self._manifest(source))
        self.assertEqual(self.assert_snapshot_matches_published_digest(), self.ORIGINAL)
        source.read_text.assert_called_once_with()

    def test_stable_fragment_digest_and_snapshot_are_unchanged(self):
        # sha256_file(p) is sha256_text(p.read_text()): threading the text
        # through changes neither a published digest nor the archived bytes.
        text = "* stable DUT\n.include sky130.lib.spice\n.end\n"
        for label, drive in (("pvt", self._pvt), ("mc", self._mc)):
            with self.subTest(writer=label):
                fragment = self.exp / f"{label}.spice"
                fragment.write_text(text)
                drive(self._manifest(fragment))
                self.assertEqual(
                    self.stored["blobs"][f"netlist-snapshots/{self.RID}.spice"], text
                )
                self.assertIn(
                    f"- DUT netlist sha256: `{evidence.sha256_file(fragment)}`",
                    self.stored["record_text"].splitlines(),
                )


class TestRecordFailClosedGates(unittest.TestCase):
    """record.record_preflight() / record.store_record_fail_closed() --
    the fail-closed artifact-store gates (issue #198) the two harness CLIs
    install, extracted (issue #240) from their byte-for-byte identical
    copies so the user-facing refusal wording lives in one place. Exit
    code 10 and both messages are pinned here because
    test_evidence_store.py's TestCliFailsClosed asserts the observable
    CLI behavior end-to-end."""

    def test_preflight_ok_returns_zero(self):
        with mock.patch.object(evidence_store, "preflight"):
            self.assertEqual(record.record_preflight(), 0)

    def test_preflight_refusal_prints_and_returns_ten(self):
        err = io.StringIO()
        with mock.patch.object(evidence_store, "preflight",
                               side_effect=evidence_store.StoreError("no broker")), \
                contextlib.redirect_stderr(err):
            rc = record.record_preflight()
        self.assertEqual(rc, 10)
        self.assertEqual(
            err.getvalue(),
            "EVIDENCE CANNOT BE STORED -- nothing run, nothing written: no broker\n")

    def test_store_gate_returns_the_record_path(self):
        path = Path("/tmp/records/x.md")
        self.assertIs(record.store_record_fail_closed(lambda: path), path)

    def test_store_gate_prints_and_returns_ten_on_store_error(self):
        err = io.StringIO()

        def boom():
            raise evidence_store.StoreError("broker refused")
        with contextlib.redirect_stderr(err):
            rc = record.store_record_fail_closed(boom)
        self.assertEqual(rc, 10)
        self.assertEqual(
            err.getvalue(),
            "EVIDENCE NOT STORED -- nothing committed (fail closed): broker refused\n")


class TestRunKltYield(unittest.TestCase):
    """evidence.run_klt_yield() -- shared plumbing extracted (issue #131)
    from the two byte-identical `_run_klt_yield` private helpers PR #130
    introduced independently in sim/cdac-array-transfer/run_mc.py and
    sim/enob-estimate/run_enob.py. Mirrors those two helpers' own behavior
    exactly: `klt` missing / a malformed report / an `"error"` key all
    return None rather than raising, so a missing/broken toolchain becomes
    an honest evidence-record gap instead of a crash."""

    def _measurements(self):
        return [
            {
                "name": "x",
                "unit": "LSB",
                "samples": [0.1, 0.2, 0.3],
                "limits": {"min": -1.0, "max": 1.0, "target_yield": 0.99},
            },
        ]

    def test_missing_klt_binary_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "yield-reports" / "rec.json"
            with mock.patch.object(evidence.subprocess, "run", side_effect=FileNotFoundError()):
                report = evidence.run_klt_yield(self._measurements(), out_path)
        self.assertIsNone(report)
        self.assertFalse(out_path.exists())

    def test_timeout_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "yield-reports" / "rec.json"
            with mock.patch.object(
                evidence.subprocess, "run",
                side_effect=subprocess.TimeoutExpired(cmd=["klt"], timeout=60),
            ):
                report = evidence.run_klt_yield(self._measurements(), out_path)
        self.assertIsNone(report)
        self.assertFalse(out_path.exists())

    def test_malformed_json_output_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "yield-reports" / "rec.json"
            fake_proc = subprocess.CompletedProcess(args=["klt"], returncode=0, stdout="not json", stderr="")
            with mock.patch.object(evidence.subprocess, "run", return_value=fake_proc):
                report = evidence.run_klt_yield(self._measurements(), out_path)
        self.assertIsNone(report)
        self.assertFalse(out_path.exists())

    def test_error_key_in_report_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "yield-reports" / "rec.json"
            fake_proc = subprocess.CompletedProcess(
                args=["klt"], returncode=1, stdout=json.dumps({"error": "no native extension"}), stderr="",
            )
            with mock.patch.object(evidence.subprocess, "run", return_value=fake_proc):
                report = evidence.run_klt_yield(self._measurements(), out_path)
        self.assertIsNone(report)

    def test_valid_report_is_returned_and_written_to_out_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "yield-reports" / "rec.json"
            fake_report = {"measurements": [{"name": "x", "n": 3}]}
            fake_proc = subprocess.CompletedProcess(
                args=["klt"], returncode=0, stdout=json.dumps(fake_report), stderr="",
            )
            with mock.patch.object(evidence.subprocess, "run", return_value=fake_proc) as run_mock:
                report = evidence.run_klt_yield(self._measurements(), out_path)
            self.assertEqual(report, fake_report)
            self.assertTrue(out_path.is_file())
            self.assertEqual(json.loads(out_path.read_text()), fake_report)
            called_args = run_mock.call_args.args[0]
            self.assertEqual(called_args[:2], ["klt", "yield"])
            self.assertEqual(called_args[3], "--format")
            self.assertTrue(called_args[2].endswith(".json"))


class TestRunnerHelpers(unittest.TestCase):
    def _run_ngspice_error(self, **run_kwargs):
        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory())
            stack.enter_context(mock.patch.object(toolchain.shutil, "copyfile"))
            mock_run = stack.enter_context(mock.patch.object(toolchain.subprocess, "run", **run_kwargs))
            with self.assertRaises(RuntimeError) as ctx:
                toolchain.run_ngspice("* netlist\n.end\n", Path(tmp), "corner_0")
        return str(ctx.exception), mock_run

    def test_spread_pct(self):
        self.assertAlmostEqual(corners.spread_pct([0.9, 0.9, 0.9]), 0.0)
        self.assertAlmostEqual(corners.spread_pct([0.81, 0.9, 0.99]), 20.0)

    def test_spread_pct_empty(self):
        self.assertEqual(corners.spread_pct([]), 0.0)

    def test_evaluate_checks_min_max(self):
        failures = runner._evaluate_checks("x", {"min": 0.5, "max": 1.0}, 0.3, {})
        self.assertEqual(len(failures), 1)
        self.assertIn("< min", failures[0])

    def test_evaluate_checks_axis_floor(self):
        checks = {"min_spread_pct_by_axis": {"process": 5.0}}
        ok = runner._evaluate_checks("x", checks, 1.0, {"process": 10.0})
        self.assertEqual(ok, [])
        bad = runner._evaluate_checks("x", checks, 1.0, {"process": 1.0})
        self.assertEqual(len(bad), 1)

    def test_evaluate_checks_axis_ceiling(self):
        checks = {"max_spread_pct_by_axis": {"process": 1.0}}
        bad = runner._evaluate_checks("x", checks, 1.0, {"process": 5.0})
        self.assertEqual(len(bad), 1)

    def test_spread_failures_message_wording_is_shared_verbatim(self):
        """The exact wording every grading path emits and committed records
        are read back by -- the byte-identity contract issue #235's
        consolidation depends on. Unprefixed; callers add their own."""
        checks = {"min_spread_pct_by_axis": {"temperature": 17.0},
                  "max_spread_pct_by_axis": {"supply": 40.0}}
        self.assertEqual(
            corners.spread_failures("td", checks, {"temperature": 5.0, "supply": 99.0}),
            ["td: temperature-axis spread 5% below floor 17.0%",
             "td: supply-axis spread 99% above ceiling 40.0%"],
        )

    def test_spread_failures_skip_axis_without_a_spread(self):
        self.assertEqual(
            corners.spread_failures("x", {"min_spread_pct_by_axis": {"process": 5.0}}, {}),
            [],
        )

    def test_min_max_failures_unprefixed(self):
        self.assertEqual(
            corners.min_max_failures("x", {"min": 0.5}, 0.3),
            ["x=0.3 < min 0.5"],
        )
        self.assertEqual(corners.min_max_failures("x", {}, 0.3), [])

    def test_run_ngspice_raises_on_nonzero_return_code(self):
        """A crashed/erroring ngspice must surface as an explicit harness
        error, not silently fall through to "no measurement parsed" (issue
        #8). Both runner.py and mc_runner.py delegate to the shared
        toolchain.run_ngspice() (issue #10), so this exercises it once via
        the shared location on behalf of both call sites."""
        message, _ = self._run_ngspice_error(
            return_value=subprocess.CompletedProcess(
                args=["ngspice"], returncode=1, stdout="", stderr="fatal error"
            )
        )
        self.assertIn("exited 1", message)

    def test_run_ngspice_raises_on_timeout(self):
        """Both runner.py and mc_runner.py delegate to the shared
        toolchain.run_ngspice() (issue #10), so this exercises it once via
        the shared location on behalf of both call sites."""
        message, _ = self._run_ngspice_error(
            side_effect=subprocess.TimeoutExpired(cmd=["ngspice"], timeout=120)
        )
        self.assertIn("timed out", message)

    def test_run_ngspice_timeout_with_bytes_output_does_not_crash(self):
        """Regression test (found while gathering evidence for issue #61):
        a REAL subprocess timeout can populate TimeoutExpired.stdout with
        bytes while .stderr stays None (or vice versa) even though
        subprocess.run() was called with text=True -- CPython only
        re-decodes those attributes on the Windows retry path; on POSIX,
        TimeoutExpired's own partial-output attributes (captured inside
        Popen.communicate() before the timeout fired) are not guaranteed to
        have gone through the text-mode decode step the successful-
        completion path does, and ngspice -b's stderr is very often empty
        (None) while stdout is not. The prior implementation's `(exc.stdout
        or "") + (exc.stderr or "")` raised `TypeError: can't concat str to
        bytes` in exactly this MIXED-types case (`"" + bytes` or `bytes +
        ""`) -- concatenating two REAL bytes values, or two None values,
        both happen to work fine in plain Python, which is why this needs
        the mixed case specifically to reproduce. Masked the real "ngspice
        timed out" RuntimeError with an unrelated crash -- reproduced live
        via sim/sampling-frontend/run_hold_kick.py (#61) hitting a genuine
        ngspice timeout on a contended machine. test_run_ngspice_raises_
        on_timeout() above does not catch this: it constructs
        TimeoutExpired with no output at all (both attributes default to
        None), which the buggy code also handled fine -- only a bytes/None
        mix was broken."""
        message, _ = self._run_ngspice_error(
            side_effect=subprocess.TimeoutExpired(
                cmd=["ngspice"], timeout=120, output=b"partial stdout\n", stderr=None
            )
        )
        self.assertIn("timed out", message)
        self.assertIn("partial stdout", message)

    def test_toolchain_timeout_s_defaults_when_unset(self):
        """No SIM_NGSPICE_TIMEOUT_S override -> the historical 120s default
        (sky130-sar-adc issue #133)."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(toolchain.TIMEOUT_ENV_VAR, None)
            self.assertEqual(toolchain.toolchain_timeout_s(), toolchain.DEFAULT_TOOLCHAIN_TIMEOUT_S)

    def test_toolchain_timeout_s_honors_env_override(self):
        """SIM_NGSPICE_TIMEOUT_S raises (or lowers) the budget without
        touching source (sky130-sar-adc issue #133)."""
        with mock.patch.dict(os.environ, {toolchain.TIMEOUT_ENV_VAR: "300"}):
            self.assertEqual(toolchain.toolchain_timeout_s(), 300.0)

    def test_toolchain_timeout_s_rejects_non_numeric_override(self):
        with mock.patch.dict(os.environ, {toolchain.TIMEOUT_ENV_VAR: "not-a-number"}):
            with self.assertRaises(RuntimeError) as ctx:
                toolchain.toolchain_timeout_s()
        self.assertIn(toolchain.TIMEOUT_ENV_VAR, str(ctx.exception))

    def test_toolchain_timeout_s_rejects_non_positive_override(self):
        with mock.patch.dict(os.environ, {toolchain.TIMEOUT_ENV_VAR: "0"}):
            with self.assertRaises(RuntimeError):
                toolchain.toolchain_timeout_s()

    def test_run_ngspice_uses_env_override_and_reports_it_in_the_timeout(self):
        """The timeout diagnostic message reports the ACTUAL (overridden)
        budget used, and tells the user how to raise it further
        (sky130-sar-adc issue #133) -- not the old hardcoded '120s'
        literal."""
        with mock.patch.dict(os.environ, {toolchain.TIMEOUT_ENV_VAR: "7"}):
            message, mock_run = self._run_ngspice_error(
                side_effect=subprocess.TimeoutExpired(cmd=["ngspice"], timeout=7)
            )
        self.assertEqual(mock_run.call_args.kwargs["timeout"], 7.0)
        self.assertIn("timed out after 7s", message)
        self.assertIn(toolchain.TIMEOUT_ENV_VAR, message)


class TestSpreadCheckValidation(unittest.TestCase):
    """Load-time validation of manifest spread checks (issue #274): an
    unknown spread axis, or a spread-carrying check absent from its
    block's `measure`, fails at manifest load instead of being silently
    ungraded at grading time. spread_failures()'s runtime skip is
    untouched (pinned unchanged by
    test_spread_failures_skip_axis_without_a_spread above)."""

    def test_rejects_unknown_axis_naming_path_block_check_and_valid_set(self):
        for key in ("min_spread_pct_by_axis", "max_spread_pct_by_axis"):
            with self.assertRaises(ValueError) as ctx:
                corners.validate_spread_checks(
                    "tb.json [checks]", {"x": "expr"},
                    {"x": {key: {"tepmreature": 5.0}}},
                )
            msg = str(ctx.exception)
            self.assertIn("tb.json [checks]", msg)   # manifest path + block
            self.assertIn("'x'", msg)                # check name
            self.assertIn("'tepmreature'", msg)      # offending key
            self.assertIn(key, msg)
            self.assertIn("['process', 'supply', 'temperature']", msg)

    def test_rejects_spread_carrying_check_absent_from_measure(self):
        with self.assertRaises(ValueError) as ctx:
            corners.validate_spread_checks(
                "tb.json [checks]", {"x": "expr"},
                {"x": {"min": 0.5},
                 "ghost": {"min_spread_pct_by_axis": {"process": 1.0}}},
            )
        msg = str(ctx.exception)
        self.assertIn("tb.json [checks]", msg)
        self.assertIn("'ghost'", msg)
        self.assertIn("'measure'", msg)

    def test_report_only_block_rejects_any_spread_key(self):
        # spreads_graded=False (issue #295): a block nothing spread-grades
        # (ladder.json's reverse_ladder) must reject a correctly spelled
        # floor or ceiling at load too -- the same silently-ungraded
        # pass/fail line as the typo case, minus the typo.
        for key in ("min_spread_pct_by_axis", "max_spread_pct_by_axis"):
            with self.assertRaises(ValueError) as ctx:
                corners.validate_spread_checks(
                    "ladder.json [reverse_ladder.checks]", {"x": "expr"},
                    {"x": {key: {"temperature": 5.0}}},
                    spreads_graded=False,
                )
            msg = str(ctx.exception)
            self.assertIn("'x'", msg)
            self.assertIn("report-only", msg)
        # Non-spread entries still pass untouched.
        corners.validate_spread_checks(
            "ladder.json [reverse_ladder.checks]", {"x": "expr"},
            {"x": {"min": 0.001, "max": 25.0}, "y": {"min_stdev": 1e-6}},
            spreads_graded=False,
        )

    def test_accepts_min_max_min_stdev_and_non_spread_entries(self):
        # mc-smoke's min_stdev-only check (whose name IS in measure) and a
        # non-spread check absent from measure must both stay accepted --
        # the validator is not a whole-schema allowlist (issue #274 AC).
        corners.validate_spread_checks(
            "tb.json [checks]",
            {"vgs_nfet": "v(nbias)", "floored": "v(x)"},
            {"vgs_nfet": {"min": 0.3, "max": 1.2, "min_stdev": 1e-6},
             "unmeasured": {"min": 1.0},
             "floored": {"min": 0.5,
                         "min_spread_pct_by_axis": {"process": 1.0},
                         "max_spread_pct_by_axis": {"supply": 40.0}}},
        )

    def test_accepts_empty_checks_and_empty_spread_blocks(self):
        corners.validate_spread_checks("tb.json [checks]", {"x": "e"}, {})
        corners.validate_spread_checks(
            "tb.json [checks]", {"x": "e"},
            {"x": {"min_spread_pct_by_axis": {}}},
        )

    def test_load_rejects_typo_axis_instead_of_grading_nothing(self):
        # AC (issue #274): a tb.json with a typo'd axis name fails to
        # LOAD -- the harness must not run and report a passing,
        # silently-ungraded floor.
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_tb_manifest(tmp, {
                "name": "fake", "netlist_fragment": "fake.spice",
                "nominal_supply_v": 1.8,
                "measure": {"v": "v(vdd)"},
                "checks": {"v": {"min_spread_pct_by_axis":
                                 {"tepmreature": 5.0}}},
            })
            with self.assertRaises(ValueError) as ctx:
                testbench.load(path)
        self.assertIn("tepmreature", str(ctx.exception))
        self.assertIn("tb.json", str(ctx.exception))

    def test_committed_tb_manifests_still_load(self):
        # Guard against an over-strict validator (issue #274 AC): every
        # committed harness manifest must load unchanged.
        for exp in ("harness-corner-smoke", "mc-smoke"):
            manifest = testbench.load(SIM_DIR / exp / "testbench" / "tb.json")
            self.assertTrue(manifest.measure)

    def test_committed_ladder_manifest_blocks_pass_validation(self):
        # ladder.json is loaded by ladder.load_manifest(), not
        # testbench.load() -- so its two blocks are validated directly
        # here (issue #274 AC), each with the flag its real call site
        # passes: the top-level block graded (default) and the
        # reverse_ladder block report-only (issue #295). The real load
        # path is pinned by test_comparator_regeneration.py's load-path
        # tests.
        raw = json.loads(
            (SIM_DIR / "comparator-regeneration" / "testbench" / "ladder.json")
            .read_text()
        )
        corners.validate_spread_checks(
            "ladder.json [checks]", raw["measure"], raw["checks"])
        rev = raw["reverse_ladder"]
        corners.validate_spread_checks(
            "ladder.json [reverse_ladder.checks]", rev["measure"], rev["checks"],
            spreads_graded=False)

    def test_spread_axes_enum_matches_both_grading_paths(self):
        """Drift pin (issue #274 AC): SPREAD_AXES -- what
        validate_spread_checks accepts -- must equal the axis keys both
        grading paths actually emit, else the enum has drifted from what
        is graded (an accepted-but-ungraded axis, or a rejected-but-graded
        one). Neither path needs ngspice here: ladder.axis_spreads is
        pure dict math over a synthetic response, and runner.run()'s
        ngspice call is mocked."""
        from test_comparator_regeneration import ladder

        manifest = {"process_corners": ["tt", "ss"],
                    "temperatures_c": [27, 125], "nominal_supply_v": 1.8}
        points = [
            {"process": "tt", "temp": 27.0, "supply": 1.8, "id": "base",
             "vals": {"v": 1.0}},
            {"process": "ss", "temp": 27.0, "supply": 1.8, "id": "ss",
             "vals": {"v": 2.0}},
            {"process": "tt", "temp": 125.0, "supply": 1.8, "id": "hot",
             "vals": {"v": 3.0}},
        ]
        ladder_spreads = ladder.axis_spreads(points, ["v"], manifest)
        self.assertEqual(set(ladder_spreads["v"]), set(corners.SPREAD_AXES))
        self.assertEqual(set(ladder_spreads["v"]),
                         {"process", "temperature", "supply"})

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fragment = tmp_path / "fake.spice"
            fragment.write_text("R1 vdd 0 1k\n")
            manifest = testbench.Manifest(
                experiment_dir=tmp_path, name="fake", claim="",
                netlist_fragment=fragment, nominal_supply_v=1.8,
                supply_tolerance=0.0, temperatures_c=[27, 125],
                process_corners=["tt", "ss"], measure={"v": "v(vdd)"},
                checks={},
            )

            with mock.patch.object(runner.pdk, "resolve",
                                   return_value=_fake_pdk_info()):
                with mock.patch.object(runner.toolchain, "run_ngspice",
                                       return_value="v = 1.0\n"):
                    _, axis_spreads = runner.run(manifest)
        self.assertEqual(set(axis_spreads["v"]), set(corners.SPREAD_AXES))
        self.assertEqual(set(axis_spreads["v"]),
                         {"process", "temperature", "supply"})


class TestTestbenchManifest(unittest.TestCase):
    def test_load_manifest_and_build_netlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest_json = _write_tb_manifest(tmp, {
                "name": "fake-experiment", "claim": "test fixture only",
                "netlist_fragment": "fake.spice", "nominal_supply_v": 1.8,
                "supply_tolerance": 0.1, "temperatures_c": [27],
                "process_corners": ["tt"], "measure": {"v": "v(vdd)"}, "checks": {},
            }, fragment_text="Vdd vdd 0 dc {vdd_val}\nR1 vdd 0 1k\n")
            manifest = testbench.load(manifest_json)
            self.assertEqual(manifest.name, "fake-experiment")
            self.assertEqual(manifest.nominal_supply_v, 1.8)
            self.assertEqual(manifest.measure, {"v": "v(vdd)"})

            netlist = testbench.build_netlist(manifest, _fake_pdk_info(), "tt", 27, 1.8)
            self.assertIn(".lib /fake/sky130.lib.spice tt", netlist)
            self.assertIn(".temp 27", netlist)
            self.assertIn(".param vdd_val = 1.8", netlist)
            self.assertIn("let v = v(vdd)", netlist)
            self.assertIn("print v", netlist)

    def test_sabotage_forces_tt_but_not_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_tb_manifest(tmp, {
                "name": "fake", "netlist_fragment": "fake.spice",
                "nominal_supply_v": 1.8, "measure": {"v": "v(vdd)"},
            })
            manifest = testbench.load(path)

            netlist = testbench.build_netlist(
                manifest, _fake_pdk_info(), "ss", 125, 1.8, sabotage=True
            )
            self.assertIn(".lib /fake/sky130.lib.spice tt", netlist)
            self.assertIn(".temp 125", netlist)


def _draws(*xs):
    return [mc_runner.Draw(seed=seed, measures={"x": x}, log_text="")
            for seed, x in enumerate(xs, start=1)]


class TestMcRunner(unittest.TestCase):
    def test_distribution_stats(self):
        draws = _draws(1.0, 3.0)
        dists = mc_runner.distributions(draws, ["x"])
        self.assertEqual(dists["x"].n, 2)
        self.assertAlmostEqual(dists["x"].mean, 2.0)
        self.assertAlmostEqual(dists["x"].minimum, 1.0)
        self.assertAlmostEqual(dists["x"].maximum, 3.0)

    def test_negative_control_ok_when_deterministic(self):
        result = SimpleNamespace(negative_control_draws=_draws(5.0, 5.0))
        ok, failures = mc_runner.negative_control_ok(result, ["x"])
        self.assertTrue(ok)
        self.assertEqual(failures, [])

    def test_negative_control_fails_when_seed_leaks_variance(self):
        result = SimpleNamespace(negative_control_draws=_draws(5.0, 5.1))
        ok, failures = mc_runner.negative_control_ok(result, ["x"])
        self.assertFalse(ok)
        self.assertEqual(len(failures), 1)

    def test_positive_control_ok_when_draws_vary(self):
        result = SimpleNamespace(draws=_draws(5.0, 5.1))
        ok, failures = mc_runner.positive_control_ok(result, ["x"])
        self.assertTrue(ok)
        self.assertEqual(failures, [])

    def test_positive_control_fails_when_draws_are_degenerate(self):
        """The exact regression issue #8 describes: if MC_MM_SWITCH ever
        stopped taking effect, the mismatch-enabled draws would collapse to
        a point -- stdev == 0 -- just like the negative control. This must
        fail, not silently pass as "a perfectly plausible distribution of
        width zero"."""

        result = SimpleNamespace(draws=_draws(5.0, 5.0))
        ok, failures = mc_runner.positive_control_ok(result, ["x"])
        self.assertFalse(ok)
        self.assertEqual(len(failures), 1)
        self.assertIn("not >", failures[0])

    def test_positive_control_no_samples_parsed_fails(self):
        result = SimpleNamespace(draws=[])
        ok, failures = mc_runner.positive_control_ok(result, ["x"])
        self.assertFalse(ok)
        self.assertIn("no mismatch-enabled samples parsed", failures[0])

    def test_positive_control_honors_manifest_min_stdev_floor(self):
        """A manifest-declared `min_stdev` floor (kept out of harness code,
        per corners.py's convention) is enforced even when the bare
        stdev > 0 check would have passed -- guards against a spread that
        is technically nonzero but too small to trust (e.g. floating-point
        noise)."""

        result = SimpleNamespace(draws=_draws(5.0, 5.0 + 1e-9))
        ok, failures = mc_runner.positive_control_ok(
            result, ["x"], checks={"x": {"min_stdev": 1e-6}}
        )
        self.assertFalse(ok)
        self.assertIn("min_stdev floor", failures[0])

        # The same draws pass with no floor declared (default 0.0).
        ok2, failures2 = mc_runner.positive_control_ok(result, ["x"])
        self.assertTrue(ok2)
        self.assertEqual(failures2, [])


def _patch_toolchain(stack, cfg, **pdk_overrides):
    info = _fake_pdk_info(open_pdks_commit_expected=cfg["open_pdks"], **pdk_overrides)
    stack.enter_context(mock.patch.object(pdk, "resolve", return_value=info))
    ngspice = stack.enter_context(mock.patch.object(
        toolchain, "_ngspice_version", return_value=f"ngspice-{cfg['ngspice_min_major']}"
    ))
    xschem = stack.enter_context(mock.patch.object(
        toolchain, "_xschem_version", return_value=cfg["xschem_tag"]
    ))
    return ngspice, xschem


class TestToolchainDriftVsWarning(unittest.TestCase):
    """The status-1 (drift, fatal) vs warning (recorded, non-fatal) split.

    check_env() reaches out to the real ngspice/xschem/PDK on the machine, so
    these tests patch the three probes rather than requiring any of them --
    the point under test is the classification, not the probing.
    """

    def setUp(self):
        cfg = toolchain._load()
        self.pinned_pdk = cfg["open_pdks"]
        self.below_floor = f"ngspice-{cfg['ngspice_min_major'] - 1}"
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.ngspice, self.xschem = _patch_toolchain(stack, cfg)
        self.verified_commit = stack.enter_context(mock.patch.object(
            pdk, "resolved_commit_verified", return_value=self.pinned_pdk
        ))

    def test_xschem_drift_is_a_warning_not_a_failure(self):
        self.xschem.return_value = "0.0.1-definitely-not-the-pin"
        result = toolchain.check_env()
        self.assertEqual(result.status, 0)
        self.assertEqual(result.messages, [])
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("not fatal", result.warnings[0])

    def test_ngspice_below_floor_is_fatal_drift(self):
        self.ngspice.return_value = self.below_floor
        result = toolchain.check_env()
        self.assertEqual(result.status, 1)
        self.assertEqual(len(result.messages), 1)
        self.assertIn("below floor", result.messages[0])

    def test_missing_ngspice_is_skippable_not_drift(self):
        self.ngspice.return_value = None
        self.assertEqual(toolchain.check_env().status, 3)

    def test_pdk_commit_drift_is_fatal(self):
        self.verified_commit.return_value = "0" * 40
        result = toolchain.check_env()
        self.assertEqual(result.status, 1)
        self.assertIn("!= pinned", result.messages[0])

    def test_unverifiable_pdk_provenance_fails_closed(self):
        """A PDK install whose commit can't be verified (no readable
        SOURCES; resolved_commit_verified() returns None) must NOT satisfy
        the pin -- it is drift-fatal (#178), not a warning, and never a
        silent pass (issue #8: pdk.resolved_commit()'s "<pin> (unverified
        -- ...)" display string happens to startswith() the pin)."""
        self.verified_commit.return_value = None
        result = toolchain.check_env()
        self.assertEqual(result.status, 1)
        self.assertEqual(len(result.messages), 1)
        self.assertIn("unverifiable", result.messages[0])
        self.assertIn(self.pinned_pdk, result.messages[0])

    def test_allow_drift_downgrades_to_ok_but_keeps_the_message(self):
        self.ngspice.return_value = self.below_floor
        result = toolchain.check_env(allow_drift=True)
        self.assertEqual(result.status, 0)
        self.assertEqual(len(result.messages), 1)

    # -- report_env(): the one implementation behind every --check-env
    # spelling (sim/run_corners.py and sim/comparator-decision/run.py), whose
    # printed shape used to be duplicated verbatim in both drivers and
    # asserted nowhere (issue #108).

    def _report_env_stdout(self, **kwargs) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            status = toolchain.report_env(**kwargs)
        return status, buf.getvalue()

    def test_report_env_prints_summary_then_warnings_then_messages(self):
        """status 0 WITH a message: proves report_env() prints
        result.messages independently of result.status, and pins the
        summary -> warnings -> messages order plus both line prefixes."""
        self.ngspice.return_value = self.below_floor
        self.xschem.return_value = "0.0.1-definitely-not-the-pin"
        status, out = self._report_env_stdout(allow_drift=True)

        self.assertEqual(status, 0)
        self.assertIn("ngspice: ", out)  # summary() block
        self.assertIn("PDK: ", out)

        warn_lines = [ln for ln in out.splitlines() if ln.startswith("  ! warning: ")]
        msg_lines = [ln for ln in out.splitlines() if ln.startswith("  - ")]
        self.assertEqual(len(warn_lines), 1)
        self.assertIn("not fatal", warn_lines[0])
        self.assertEqual(len(msg_lines), 1)
        self.assertIn("below floor", msg_lines[0])

        # summary first, then the warning, then the message.
        self.assertLess(out.index("ngspice: "), out.index(warn_lines[0]))
        self.assertLess(out.index(warn_lines[0]), out.index(msg_lines[0]))

    def test_report_env_returns_drift_status_unchanged(self):
        """Same install as above without allow_drift: status 1 (the drift
        exit code sim/README.md documents), message still printed. This is
        sim/comparator-decision/run.py --check-env's effective behaviour."""
        self.ngspice.return_value = self.below_floor
        status, out = self._report_env_stdout()

        self.assertEqual(status, 1)
        msg_lines = [ln for ln in out.splitlines() if ln.startswith("  - ")]
        self.assertEqual(len(msg_lines), 1)
        self.assertIn("below floor", msg_lines[0])

    def test_report_env_returns_missing_status_unchanged(self):
        self.ngspice.return_value = None
        status, out = self._report_env_stdout()

        self.assertEqual(status, 3)
        self.assertIn("  - ngspice not found on PATH", out)


def _resolve_with_root(root, resolve):
    with mock.patch.dict(os.environ, {"PDK_ROOT": str(root), "PDK": "sky130A"}):
        return resolve()


def _write_present_pdk(root):
    ngspice_lib = Path(root) / "sky130A" / pdk.load_pdk_json()["ngspice_lib"]
    ngspice_lib.parent.mkdir(parents=True)
    ngspice_lib.write_text("")


class TestPdkResolve(unittest.TestCase):
    """Direct coverage of resolve()'s three return paths -- missing variant
    dir, missing ngspice lib, and success -- previously only exercised
    indirectly via toolchain.check_env() (TestToolchainDriftVsWarning
    above), per issue #34."""

    def test_missing_variant_dir_is_not_found_with_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = _resolve_with_root(tmp, pdk.resolve)
            self.assertFalse(info.found)
            self.assertIn("no PDK variant directory", info.error)

    def test_missing_ngspice_lib_is_not_found_with_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "sky130A").mkdir()
            info = _resolve_with_root(tmp, pdk.resolve)
            self.assertFalse(info.found)
            self.assertIn("no ngspice model library", info.error)

    def test_fully_present_pdk_resolves_found_with_no_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_present_pdk(tmp)
            info = _resolve_with_root(tmp, pdk.resolve)
            self.assertTrue(info.found)
            self.assertEqual(info.error, "")


class TestPdkResolveOrRaise(unittest.TestCase):
    """resolve_or_raise() -- the resolve()-or-RuntimeError helper shared by
    the seven PDK-resolving call sites in sim/comparator-decision/run.py
    (extracted in sky130-sar-adc issue #195, where it was deduped across
    that repo's own callers)."""

    def test_missing_pdk_raises_runtime_error_with_resolve_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError) as ctx:
                _resolve_with_root(tmp, pdk.resolve_or_raise)
            self.assertIn("no PDK variant directory", str(ctx.exception))

    def test_fully_present_pdk_returns_the_resolved_info(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_present_pdk(tmp)
            info = _resolve_with_root(tmp, pdk.resolve_or_raise)
            self.assertTrue(info.found)
            self.assertEqual(info.error, "")


def _parse_csv(text, n_vectors):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "out.csv"
        path.write_text(text)
        return toolchain.read_wrdata_csv(path, n_vectors)


class TestReadWrdataCsv(unittest.TestCase):
    """toolchain.read_wrdata_csv() -- the ngspice `wrdata` CSV parser
    shared by the five call sites in sim/comparator-decision/run.py
    (extracted in sky130-sar-adc issue #195, where it was deduped across
    that repo's own callers)."""

    def test_parses_repeated_time_column_per_vector(self):
        # 2 vectors -> 4 columns per row: time0 outp time1 outn
        t, outp, outn = _parse_csv(
            "0.0 0.9 0.0 0.9\n"
            "1e-9 1.1 1e-9 0.7\n"
            "2e-9 1.7 2e-9 0.1\n",
            n_vectors=2,
        )
        self.assertEqual(t, [0.0, 1e-9, 2e-9])
        self.assertEqual(outp, [0.9, 1.1, 1.7])
        self.assertEqual(outn, [0.9, 0.7, 0.1])

    def test_skips_blank_and_non_numeric_lines(self):
        t, outp, outn = _parse_csv(
            "\n"
            "Values in table:\n"
            "0.0 0.5 0.0 0.5\n"
            "\n"
            "1e-9 0.6 1e-9 0.4\n",
            n_vectors=2,
        )
        self.assertEqual(t, [0.0, 1e-9])
        self.assertEqual(outp, [0.5, 0.6])
        self.assertEqual(outn, [0.5, 0.4])

    def test_short_rows_below_expected_columns_are_dropped(self):
        # expected_cols = 2*3 = 6; a stray 4-column row must be skipped,
        # not misread as a valid (but wrong) row.
        t, a_vec, b_vec, c_vec = _parse_csv(
            "0.0 0.1 0.0 0.1\n"
            "1e-9 0.2 1e-9 0.3 1e-9 0.4\n",
            n_vectors=3,
        )
        self.assertEqual(t, [1e-9])
        self.assertEqual(a_vec, [0.2])
        self.assertEqual(b_vec, [0.3])
        self.assertEqual(c_vec, [0.4])


class TestPdkResolvedCommit(unittest.TestCase):
    """pdk.resolved_commit() (display) vs. resolved_commit_verified()
    (fail-closed gate input) -- issue #8: these used to be the same
    function, and the fallback's "<pin> (unverified -- ...)" display
    string happened to startswith() the pin, silently satisfying
    toolchain.check_env()'s drift gate for an install of unknown
    provenance. Issue #178: the SOURCES file is now the primary signal;
    the ciel path hash is secondary."""

    OLD = "c6d73a35f524070e85faff4a6a9eef49553ebc2b"
    PIN = "f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7"

    def _info(self, variant_dir, expected=None):
        return _fake_pdk_info(variant_dir=variant_dir,
                              open_pdks_commit_expected=expected or self.PIN)

    def _variant(self, tmp, commit_dir, sources):
        d = Path(tmp) / "ciel" / "sky130" / "versions" / commit_dir / "sky130A"
        d.mkdir(parents=True)
        if sources is not None:
            (d / "SOURCES").write_text(sources)
        return d

    def test_on_pin_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.PIN, f"open_pdks {self.PIN}\n")
            self.assertEqual(pdk.resolved_commit_verified(self._info(d)), self.PIN)
            self.assertEqual(pdk.resolved_commit(self._info(d)), self.PIN)

    def test_sources_other_commit_is_reported_as_that_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.OLD, f"open_pdks {self.OLD}\n")
            self.assertEqual(pdk.resolved_commit_verified(self._info(d)), self.OLD)

    def test_missing_sources_fails_closed_even_with_pin_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.PIN, None)
            self.assertIsNone(pdk.resolved_commit_verified(self._info(d)))
            self.assertIn("UNVERIFIED", pdk.resolved_commit(self._info(d)))

    def test_sources_without_open_pdks_line_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.PIN, "skywater-pdk deadbeef\n")
            self.assertIsNone(pdk.resolved_commit_verified(self._info(d)))

    def test_sources_disagreeing_with_path_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.PIN, f"open_pdks {self.OLD}\n")
            self.assertIsNone(pdk.resolved_commit_verified(self._info(d)))
            self.assertIn("UNVERIFIED", pdk.resolved_commit(self._info(d)))

    def test_hand_install_with_sources_is_verifiable(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "some-hand-install" / "sky130A"
            d.mkdir(parents=True)
            (d / "SOURCES").write_text(f"open_pdks {self.PIN}\n")
            self.assertEqual(pdk.resolved_commit_verified(self._info(d)), self.PIN)

    def test_non_ciel_layout_without_sources_is_unverifiable(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain_dir = Path(tmp) / "some-hand-install" / "sky130A"
            plain_dir.mkdir(parents=True)
            self.assertIsNone(pdk.resolved_commit_verified(self._info(plain_dir)))
            display = pdk.resolved_commit(self._info(plain_dir))
            self.assertTrue(display.startswith(self.PIN))
            self.assertIn("unverified", display)

    def test_nonexistent_path_is_unverifiable_not_an_error(self):
        info = self._info(Path("/definitely/does/not/exist/sky130A"), "c" * 40)
        self.assertIsNone(pdk.resolved_commit_verified(info))
        self.assertTrue(pdk.resolved_commit(info).startswith("c" * 40))

    def test_stray_old_tree_fails_check_env_against_pin(self):
        """End to end: a leftover tree at c6d73a3 resolved via PDK_ROOT is
        drift-fatal against the pinned f6eeac7."""
        with tempfile.TemporaryDirectory() as tmp:
            d = self._variant(tmp, self.OLD, f"open_pdks {self.OLD}\n")
            with contextlib.ExitStack() as stack:
                _patch_toolchain(stack, toolchain._load(), variant_dir=d)
                result = toolchain.check_env()
            self.assertEqual(result.status, 1)
            self.assertIn("!= pinned", result.messages[0])


if __name__ == "__main__":
    unittest.main()
