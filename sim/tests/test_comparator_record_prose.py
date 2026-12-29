"""Tests for corner coverage and spec ratification claims in comparator records."""

import ast
import contextlib
import json
import re
import tempfile
import unittest
import unittest.mock
from pathlib import Path

# CI discovers sim.tests as a package. sim/selftest.sh discovers from tests/.
if __package__:
    from .test_comparator_decision import SIM_DIR, FakePdkInfo, cd_run
else:
    from test_comparator_decision import SIM_DIR, FakePdkInfo, cd_run

RETIRED_CLAIM_RE = re.compile(
    r"blocked on (the top-level README )?target-spec"
    r"|stays blocked on target-spec"
    r"|blocked\s+on.{0,120}?ratification"
)

SOURCE_STALE_CLAIM_RE = re.compile(
    r"no measurement"
    r"|not being gradeable"
    r"|issue #188"
)
STALE_CLAIM_RE = re.compile(
    SOURCE_STALE_CLAIM_RE.pattern
    + r"|still incomplete"
    r"|remains? open work"
    r"|what remains open"
    r"|declared gaps?"
    r"|partial_coverage"
    r"|\bunmet\b"
)

# The two live reports a subset-corner justification refers a reader to
# instead of restating their content (repo-relative paths, as the record
# text spells them), and the exact sign-off pointer all three writers
# emit for aggregate full-corner verification.
LIVE_REPORTS = (
    "sim/characterization-report.md",
    "manifests/t1-signoff-report.json",
)

# No row of the target-spec table is unratified since DR-015 (2026-12-13),
# so a live driver that calls one "DRAFT/OPEN" states a status the table
# no longer carries (issue #568).
UNRATIFIED_ROW_RE = re.compile(r"\bDRAFT\s*/\s*OPEN\b")

FULL_CORNER_POINTER = (
    "See `manifests/t1-signoff-report.json`, T1 sign-off item 5 "
    "(full corner verification vs a ratified spec), for full-corner "
    "verification"
)


def _string_constants(path):
    """Every string literal in one module, with adjacent implicit
    concatenations joined (an f-string run arrives as one `JoinedStr`
    whose `Constant` parts concatenate in order), whitespace collapsed.

    The join is the point: offset.py and regen.py split the retired
    clause across source lines ("... blocked on the top-level README "
    "target-spec table's ratification ..."), so a per-literal match
    would inherit exactly the blind spot that let #258's sweep skip
    them (issue #284, Champion note 1)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    inside_joined = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            inside_joined.update(id(child) for child in ast.walk(node))
    texts = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            texts.append("".join(
                part.value for part in node.values
                if isinstance(part, ast.Constant)
                and isinstance(part.value, str)
            ))
        elif (isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in inside_joined):
            texts.append(node.value)
    return [" ".join(t.split()) for t in texts]


class TestSubsetCornerCampaignReason(unittest.TestCase):
    """Offset, regen, and reset records describe the corners each run covered.

    These append-only records used to repeat obsolete claims about spec
    ratification (#284), power measurements, and T1 sign-off (#486). The
    source scan guards those phrases across the drivers. The subset-corner
    justification points readers to the live reports for aggregate results.
    Generic grading words such as "unmet" are checked in that justification.
    """

    def test_helper_restates_reason_without_retired_claim(self):
        text = " ".join(cd_run.subset_corner_campaign_reason().split())
        self.assertNotRegex(text, RETIRED_CLAIM_RE)
        self.assertIn(
            "this run covers only that single PVT point, not a full ratified "
            "PVT corner sweep or Monte Carlo campaign",
            text,
        )
        self.assertIn("Supply/power", text)
        self.assertIn("all five of the target-spec table's rows are RATIFIED", text)
        self.assertNotRegex(text, UNRATIFIED_ROW_RE)
        self.assertIn(FULL_CORNER_POINTER, text)
        # issue #486: no unguarded project-status claim survives, and the
        # record points to the two live reports for aggregate results.
        self.assertNotRegex(text, STALE_CLAIM_RE)
        for report in LIVE_REPORTS:
            self.assertIn(report, text)

    def test_stale_claim_regex_bites_on_the_retired_wording(self):
        for retired in (
            "Supply/power coverage (the one DRAFT/OPEN row -- no ratified "
            "bound and no measurement yet)",
            "T1 sign-off item 5 (full corner verification vs a ratified "
            "spec) not being gradeable yet",
            "issue #188",
        ):
            self.assertRegex(retired, SOURCE_STALE_CLAIM_RE)
            self.assertRegex(retired, STALE_CLAIM_RE)
        # DR-015 left no unratified row: the retired "one DRAFT/OPEN row"
        # wording is now caught by its own guard, in every module.
        for retired in (
            "Supply/power coverage (the one DRAFT/OPEN row -- no ratified "
            "bound and no measurement yet)",
            "only Supply/power stays DRAFT/OPEN",
            "DRAFT/OPEN power row remains unratified",
            "the target-spec table's Supply/power row is still DRAFT / OPEN",
        ):
            self.assertRegex(retired, UNRATIFIED_ROW_RE)

        for retired in (
            "a full ratified PVT corner sweep and Monte Carlo campaign "
            "remain open work",
            "it is not the full ratified PVT matrix, which remains open work",
            "so what remains open is Supply/power coverage",
            "and the full-corner coverage T1 sign-off item 5 (full corner "
            "verification vs a ratified spec) requires, which is still "
            "incomplete",
            "that item's grade and its declared gaps are in "
            "`manifests/t1-signoff-report.json`",
            "partial_coverage",
            "unmet",
        ):
            self.assertRegex(retired, STALE_CLAIM_RE)
            self.assertNotRegex(retired, SOURCE_STALE_CLAIM_RE)

    def _assert_no_stale_source_claims(self, path):
        for text in _string_constants(path):
            self.assertNotRegex(
                text, RETIRED_CLAIM_RE,
                msg=f"{path.name} re-asserts the retired claim "
                    f"(issue #284): {text!r}",
            )
            self.assertNotRegex(
                text, SOURCE_STALE_CLAIM_RE,
                msg=f"{path.name} re-asserts a stale power / sign-off "
                    f"claim (issue #486): {text!r}",
            )
            self.assertNotRegex(
                text, UNRATIFIED_ROW_RE,
                msg=f"{path.name} calls a target-spec row unratified; "
                    f"every row has been RATIFIED since DR-015 (issue #568): "
                    f"{text!r}",
            )

    def test_no_live_module_reintroduces_the_stale_claims(self):
        for path in sorted((SIM_DIR / "comparator-decision").glob("*.py")):
            self._assert_no_stale_source_claims(path)

    def test_source_scan_allows_unmet_thresholds_in_a_docstring(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regen.py"
            path.write_text(
                'def _classify_decision():\n'
                '    """Return None when both crossing thresholds are unmet."""\n',
                encoding="utf-8",
            )
            self._assert_no_stale_source_claims(path)

    def test_reset_keeps_its_own_justification_and_restates_the_reason(self):
        texts = _string_constants(
            SIM_DIR / "comparator-decision" / "reset.py")
        clause = [t for t in texts if "full ratified PVT matrix" in t]
        self.assertEqual(
            len(clause), 1,
            "reset.py's subset-corner justification moved or vanished",
        )
        self.assertNotRegex(clause[0], RETIRED_CLAIM_RE)
        self.assertNotRegex(clause[0], STALE_CLAIM_RE)
        self.assertIn(
            "this run covers those sampled corners rather than the full "
            "ratified PVT matrix",
            clause[0],
        )
        self.assertIn(FULL_CORNER_POINTER, clause[0])


class TestSubsetCornerRecordLinesOmitStaleClaims(unittest.TestCase):
    """Issue #486 at the writer level. `TestSubsetCornerCampaignReason`
    checks the shared helper's string in isolation; this renders the
    `Corner matrix run` field each of the three writers that carry a
    subset-corner justification actually hands to `_finalize_record` --
    `offset.write_offset_bisect_evidence`, `regen.write_regen_evidence`,
    `reset.write_reset_evidence` -- with the record plumbing mocked out,
    and holds each line to three properties: it names the points that were
    really sampled and what the run itself covered, it keeps reset's own
    reason for spanning both temperature extremes against both process
    skews and the guarded ratification wording, and it carries no unguarded
    project-wide power or sign-off status claim, pointing at the two live
    reports instead. A writer that stopped calling the helper, or wrapped
    it in a stale clause of its own, fails here rather than in the next
    record."""

    def setUp(self):
        cd_run.set_dut_provenance("schematic")

    @staticmethod
    def _render(module, writer, *args):
        """Run `writer(*args)` with `_begin_dut_record`, `_record_header`
        and `_finalize_record` mocked out and the per-point logs discarded,
        and return the lines it handed to `_finalize_record`.

        `_begin_dut_record` is stubbed for either signature: a writer that
        passes `netlist_text_fn` has it accepted and never invoked, so no
        deck is built.

        Works in either DUT provenance: an extracted-mode writer also
        compares against its schematic-level record through
        `_shared.simulation_versions`, which needs a resolved PDK, so that
        seam is stubbed as well."""
        captured = {}

        def fake_finalize(lines, *a, **k):
            captured["lines"] = lines
            return Path("unused")

        def fake_begin(kind, *a, **k):
            return FakePdkInfo(), "rec", "sha", Path("r.md"), Path("c")

        with contextlib.ExitStack() as stack:
            patch = stack.enter_context
            patch(unittest.mock.patch.object(
                module, "_begin_dut_record", fake_begin))
            patch(unittest.mock.patch.object(
                module, "_record_header", lambda rid, **k: []))
            patch(unittest.mock.patch.object(
                module, "_finalize_record", fake_finalize))
            patch(unittest.mock.patch.object(
                module._shared, "simulation_versions",
                lambda info: ("sky130A @ fixture", "ngspice-fixture")))
            patch(unittest.mock.patch.object(
                module.evidence, "write_new_text", lambda *a, **k: None))
            writer(*args)
        return captured["lines"]

    @staticmethod
    def _corner_matrix_line(lines):
        hits = [ln for ln in lines
                if ln.startswith("- **Corner matrix run**: ")]
        assert len(hits) == 1, "expected exactly one Corner matrix run field"
        return " ".join(hits[0].split())

    @staticmethod
    def _reset_points():
        pts = []
        for corner, temp_c in cd_run.reset.DEFAULT_RESET_CORNERS:
            for holds in (True, False):
                pts.append(cd_run.reset.ResetPoint(
                    corner=corner, temp_c=temp_c,
                    variant="as-drawn" if holds else "gnd-tied",
                    worst_diff_v=0.0 if holds else 0.9,
                    min_precharge_v=1.79 if holds else 0.9,
                    max_latch_vgs_v=0.0 if holds else 0.9,
                    max_abs_idd_a=3e-5 if holds else 1e-3,
                    log_text="",
                ))
        return pts

    def _assert_rationale_without_stale_claims(self, line):
        self.assertIn("subset-corner justification", line)
        self.assertNotRegex(line, STALE_CLAIM_RE)
        self.assertNotRegex(line, RETIRED_CLAIM_RE)
        self.assertIn(FULL_CORNER_POINTER, line)
        for report in LIVE_REPORTS:
            self.assertIn(report, line)

    def test_record_line_rejects_unmet_grading_claim(self):
        line = self._corner_matrix_line(self._render(
            cd_run.reset, cd_run.reset.write_reset_evidence,
            self._reset_points()))
        with self.assertRaisesRegex(AssertionError, "Regex matched: 'unmet'"):
            self._assert_rationale_without_stale_claims(
                line + " Full-corner verification is unmet.")

    def test_offset_bisect_record_names_its_point(self):
        result = cd_run.offset.OffsetBisectResult(
            corner="ss", temp_c=-40.0,
            wrong_edge_bracket=(-0.05, -0.03),
            resolved_edge_bracket=(-0.05, -0.03),
            converged=True,
            probes=[(-10.0, "WRONG-POLARITY"), (10.0, "resolved")],
        )
        line = self._corner_matrix_line(self._render(
            cd_run.offset, cd_run.offset.write_offset_bisect_evidence,
            result))
        self.assertTrue(
            line.startswith(
                "- **Corner matrix run**: process=['ss'], "
                "temperature_c=[-40.0], supply_v=[1.8] (1 PVT point -- "
                "**subset-corner justification**: single-point "
                "characterization"),
            line)
        self.assertIn(
            "this run covers only that single PVT point, not a full ratified "
            "PVT corner sweep or Monte Carlo campaign",
            line,
        )
        self._assert_rationale_without_stale_claims(line)

    def test_regen_record_names_its_point(self):
        points = [cd_run.regen.RegenPoint(vindiff_mv=50.0, regen_time_ns=0.4,
                                          log_text="")]
        line = self._corner_matrix_line(self._render(
            cd_run.regen, cd_run.regen.write_regen_evidence,
            points, "ff", 125.0))
        self.assertTrue(
            line.startswith(
                "- **Corner matrix run**: process=['ff'], "
                "temperature_c=[125.0], supply_v=[1.8] (1 PVT point -- "
                "**subset-corner justification**: single-point "
                "characterization"),
            line)
        self.assertIn(
            "this run covers only that single PVT point, not a full ratified "
            "PVT corner sweep or Monte Carlo campaign",
            line,
        )
        self._assert_rationale_without_stale_claims(line)

    def test_reset_record_names_its_points_and_keeps_its_own_reason(self):
        line = self._corner_matrix_line(self._render(
            cd_run.reset, cd_run.reset.write_reset_evidence,
            self._reset_points()))
        self.assertTrue(
            line.startswith(
                "- **Corner matrix run**: ff/-40.0C, ff/125.0C, ss/-40.0C, "
                "ss/125.0C, tt/27.0C at supply_v=[1.8], each run for BOTH "
                "variants (10 runs total -- **subset-corner justification**: "
                "a reset-integrity check is a functional-correctness screen"),
            line)
        # the reset-specific reason for the point set survives the edit
        self.assertIn(
            "deliberately spans both temperature extremes against both the "
            "slow and the fast process skew, plus the nominal point", line)
        self.assertIn(
            "this run covers those sampled corners rather than the full "
            "ratified PVT matrix",
            line,
        )
        self._assert_rationale_without_stale_claims(line)

    def test_the_referenced_reports_exist_and_item_5_is_real(self):
        """A pointer is only better than a restated status if it resolves:
        both reports are in-tree, and "T1 sign-off item 5" names exactly
        one item whose title is the parenthetical the record carries."""
        repo = SIM_DIR.parent
        for report in LIVE_REPORTS:
            self.assertTrue((repo / report).is_file(), report)
        signoff = json.loads(
            (repo / "manifests/t1-signoff-report.json")
            .read_text(encoding="utf-8"))
        titles = [item["title"] for item in signoff["items"]
                  if item.get("tier") == "T1" and item.get("id") == 5]
        self.assertEqual(len(titles), 1, titles)
        reset_clause = [
            t for t in _string_constants(
                SIM_DIR / "comparator-decision" / "reset.py")
            if "full ratified PVT matrix" in t]
        self.assertEqual(len(reset_clause), 1)
        for text in (cd_run.subset_corner_campaign_reason(), reset_clause[0]):
            self.assertIn(f"({titles[0].lower()})", " ".join(text.split()))


EXTRACTED_COUNTERFACTUAL_PREFIX = (
    "- **How the counterfactual is made post-layout**"
)
FIXED_RESISTANCE_RE = re.compile(r"\d\s*(?:[km]?ohms?\b|Ω)", re.IGNORECASE)
EDIT_COUNT_RE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"\s+(?:\w+\s+)?(?:tokens?|lines?|edits?)\b",
    re.IGNORECASE,
)


class TestResetExtractedCounterfactualParagraph(unittest.TestCase):
    """Issue #514: the post-layout paragraph of a `reset` record restated
    the steering sources' extracted series resistance ("310.07 ohm each")
    and counted the edit it describes ("exactly two tokens"). The committed
    fragment's two star-leg resistors are 290.638685436 ohm, so every record
    the writer minted described an extraction that no longer existed, and
    nothing failed. The paragraph now states the rule -- each steering
    source moves from `TAIL2` to `GND` keeping its extracted resistance,
    and every finger of a split device moves -- and points at the fragment
    for the values.

    This renders `write_reset_evidence` in extracted mode with the record
    writer fixture above and holds that one paragraph to two properties: it
    describes the move, and it carries no resistance value and no edit
    count. The bite tests prove the guards match the retired wording, which
    stays readable in the append-only committed records."""

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")
        cd_run.set_dut_provenance("extracted")

    @property
    def paragraph(self):
        hits = [
            ln for ln in TestSubsetCornerRecordLinesOmitStaleClaims._render(
                cd_run.reset, cd_run.reset.write_reset_evidence,
                TestSubsetCornerRecordLinesOmitStaleClaims._reset_points())
            if ln.startswith(EXTRACTED_COUNTERFACTUAL_PREFIX)
        ]
        self.assertEqual(
            len(hits), 1,
            "expected exactly one post-layout counterfactual field")
        return " ".join(hits[0].split())

    def test_paragraph_describes_the_move_and_points_at_the_fragment(self):
        self.assertIn("from `TAIL2` to `GND`", self.paragraph)
        self.assertIn("extracted series resistance", self.paragraph)
        self.assertIn("every finger", self.paragraph)
        self.assertIn("`layout/comparator.pex.spice`", self.paragraph)

    def test_paragraph_carries_no_resistance_value_or_edit_count(self):
        self.assertNotRegex(self.paragraph, FIXED_RESISTANCE_RE)
        self.assertNotRegex(self.paragraph, EDIT_COUNT_RE)

    def test_resistance_guard_bites_on_the_retired_wording(self):
        for retired in ("(310.07 ohm each, value unchanged)",
                        "series resistance (75.87 / 97.49 ohm)"):
            with self.subTest(retired=retired):
                self.assertRegex(retired, FIXED_RESISTANCE_RE)

    def test_edit_count_guard_bites_on_the_retired_wording(self):
        for retired in ("the two decks differ by exactly two tokens",
                        "the whole injection is two changed tokens",
                        "edits exactly 2 lines"):
            with self.subTest(retired=retired):
                self.assertRegex(retired, EDIT_COUNT_RE)


EXTRACTED_INJECTION_PREFIX = "- **How the injection is made post-layout**"
FINGER_GEOMETRY_RE = re.compile(r"\bW\s*=\s*\d")
NOT_EXERCISED_RE = re.compile(r"\bnot exercised\b", re.IGNORECASE)


class TestNoiseTranExtractedInjectionParagraph(unittest.TestCase):
    """Issue #519: the post-layout paragraph of a `noise-tran` record
    restated the steering gates' extracted star-leg resistance ("75.87 /
    97.49 ohm") and counted the edit it describes ("the whole injection is
    two changed tokens") -- the defect #514 fixed in the `reset` writer,
    left in this one. The committed fragment's two star-leg resistors are
    81.0300268944 and 98.7474814997 ohm, so every record the writer minted
    described an extraction that no longer existed, and nothing failed. The
    paragraph now states the rule -- each steering gate's star leg is
    re-pointed onto its injected node keeping its extracted resistance, and
    every finger of a split device is driven from the one injected node --
    and points at the fragment for the names and values.

    This renders `write_noise_tran_evidence` in extracted mode with the
    record writer fixture above and holds that one paragraph to three
    properties: it states the injection rule, it names the fragment, and it
    carries no resistance value, no edit count and no finger geometry. The
    bite tests prove the guards match the retired wording, which stays
    readable in the append-only committed records. A schematic-mode render
    must not carry the paragraph at all."""

    def setUp(self):
        self.addCleanup(cd_run.set_dut_provenance, "schematic")
        cd_run.set_dut_provenance("extracted")

    @staticmethod
    def _result():
        points = [
            {"k": k, "v_mv": v, "m": 16, "plus_ones": 13,
             "minus_ones": 3, "unresolved": 0}
            for k, v in ((0.75, 0.1129), (1.5, 0.2258))
        ]
        return cd_run.NoiseTranResult(
            corner="tt", temp_c=27.0,
            preamp=cd_run.noise.NoiseResult(
                differential_rms_v=6.59e-4,
                op_tailp_v=1.2, op_outp1_v=1.1, op_outn1_v=1.1,
                log_text="", corner="tt", temp_c=27.0,
            ),
            latch=cd_run.LatchNoiseResult(
                gate_differential_rms_v=3.1e-4, op_tail2_v=0.9, log_text="",
                corner="tt", temp_c=27.0, gate_cm_v=1.18,
                cl_ff=cd_run.noise_tran.LATCH_NOISE_CL_FF,
            ),
            trnoise_factor=0.86, na_input=5.4e-4, na_gate=3.6e-4,
            cal_achieved_input_rms_v=4.66e-4, cal_achieved_gate_rms_v=3.1e-4,
            cal_achieved_input_diff_rms_v=6.59e-4, cal_achieved_gate_diff_rms_v=4.4e-4,
            gain_v_per_v=30.46, gain_cal_points=[],
            pickoff_diffs=[0.0] * 64, sigma_pickoff_mv=0.1506,
            sigma_pickoff_ci90_mv=(0.1294, 0.1678),
            decision_points=points, sigma_decision_mv=0.1421,
            logs={
                "preamp_noise": "", "latch_noise": "",
                "injcal_input": "cal_std_p=4.66e-4\ncal_std_n=4.66e-4\ncal_std_diff=6.59e-4\n",
                "injcal_gate": "cal_std_p=3.1e-4\ncal_std_n=3.1e-4\ncal_std_diff=4.4e-4\n",
            },
        )

    def _injection_paragraphs(self, lines):
        return [
            ln for ln in lines if ln.startswith(EXTRACTED_INJECTION_PREFIX)
        ]

    @property
    def paragraph(self):
        hits = self._injection_paragraphs(
            TestSubsetCornerRecordLinesOmitStaleClaims._render(
                cd_run.noise_tran,
                cd_run.noise_tran.write_noise_tran_evidence,
                self._result()))
        self.assertEqual(
            len(hits), 1,
            "expected exactly one post-layout injection field")
        return " ".join(hits[0].split())

    def test_paragraph_states_the_rule_and_points_at_the_fragment(self):
        self.assertIn("RE-POINTS each steering gate's star-leg resistor",
                      self.paragraph)
        self.assertIn("onto the injected nodes `GST_P`/`GST_N`",
                      self.paragraph)
        self.assertIn("extracted series resistance", self.paragraph)
        self.assertIn("every finger is driven from the one injected node",
                      self.paragraph)
        self.assertIn("`layout/comparator.pex.spice`", self.paragraph)

    def test_paragraph_carries_no_resistance_edit_count_or_finger_geometry(
            self):
        self.assertNotRegex(self.paragraph, FIXED_RESISTANCE_RE)
        self.assertNotRegex(self.paragraph, EDIT_COUNT_RE)
        self.assertNotRegex(self.paragraph, FINGER_GEOMETRY_RE)
        self.assertNotRegex(self.paragraph, NOT_EXERCISED_RE)

    def test_resistance_guard_bites_on_the_retired_wording(self):
        for retired in (
                "that terminal's share of the net's series resistance "
                "(75.87 / 97.49 ohm), so there is no node",
                "each keeping its own 81.03 ohm leg"):
            with self.subTest(retired=retired):
                self.assertRegex(retired, FIXED_RESISTANCE_RE)

    def test_edit_count_guard_bites_on_the_retired_wording(self):
        for retired in (
                "byte-identical to the committed fragment, so the whole "
                "injection is two changed tokens.",
                "exactly two tokens change"):
            with self.subTest(retired=retired):
                self.assertRegex(retired, EDIT_COUNT_RE)

    def test_finger_geometry_guards_bite_on_the_retired_wording(self):
        for retired in (
                "the steering pair is drawn as ONE W=8 device each, and the "
                "split devices on this layout are the W=13 input pair",
                "It is not exercised here -- the steering pair"):
            with self.subTest(retired=retired):
                self.assertTrue(
                    FINGER_GEOMETRY_RE.search(retired)
                    or NOT_EXERCISED_RE.search(retired))

    def test_schematic_render_carries_no_injection_paragraph(self):
        cd_run.set_dut_provenance("schematic")
        lines = TestSubsetCornerRecordLinesOmitStaleClaims._render(
            cd_run.noise_tran, cd_run.noise_tran.write_noise_tran_evidence,
            self._result())
        self.assertEqual(self._injection_paragraphs(lines), [])


class TestNoiseReport(unittest.TestCase):
    def test_summary_carries_ac_stretch_failures_from_the_cited_logs(self):
        report = (SIM_DIR / "characterization-report.md").read_text()
        summary = next(line for line in report.splitlines()
                       if line.startswith("| 2 | Input-referred noise |"))
        ac_section = report.split("### Loop-broken AC preamp noise", 1)[1].split("\n### ", 1)[0]
        records = re.findall(
            r"^\| `(\w+)`/[^|]+\|.*`sim/comparator-decision/records/([\w-]+)\.md` \|$",
            ac_section, re.MULTILINE,
        )
        self.assertEqual(len(records), 7)
        breaches = 0
        for corner, record_id in records:
            log = SIM_DIR / "comparator-decision" / "corners" / record_id / "noise.log"
            measurement = next(line for line in log.read_text().splitlines()
                               if line.startswith("inoise_total ="))
            rms_v = float(measurement.split("=")[1])
            _, clears_stretch = cd_run.noise.grade_noise_bounds(rms_v)
            if not clears_stretch:
                breaches += 1
                self.assertIn(f"{corner} {rms_v * 1000:.7f}", summary)
        self.assertIn(f"Breached at {breaches} of {len(records)}", summary)


class TestRatificationProseMatchesReadmeTable(unittest.TestCase):
    """Issue #290: the comparator-decision drivers hardcode the top-level
    README target-spec table's per-row ratification status into the text
    they write into append-only `sim/comparator-decision/records/`
    evidence, and nothing failed if the table's statuses drifted -- the
    same silent-falsification failure mode the #246 / #258 / #284 chain
    fixed for the retired "blocked on ratification" claim (whose guard,
    `TestSubsetCornerCampaignReason`, keys on the retired *wording*, not
    on the *status facts* the replacement prose asserts).

    The eight live sites, all correct against the committed table today
    (no row is DRAFT / OPEN since DR-015 ratified Supply/power, 2026-12-13):

    - `_shared.CLAIM_TEXT` -- names Offset sigma, Input-referred noise,
      and Kickback RATIFIED (DR-002), Decision time vs. overdrive
      RATIFIED (DR-005), Supply/power RATIFIED (DR-015);
    - `_shared.subset_corner_campaign_reason()` -- "all five of the ...
      rows are RATIFIED ...";
    - `reset.py`'s corner-matrix clause -- "the target-spec table's five
      rows are all RATIFIED (DR-002, DR-005, DR-015)";
    - `offset.py`, `noise.py`, `noise_tran.py`, `kickback.py`, `power.py`
      -- one "Ratified bound comparison" line each, claiming its own row
      RATIFIED.

    This test parses each table row's leading bold status token
    (`**RATIFIED**` vs `**DRAFT / OPEN**`; trailing qualifiers such as
    the noise row's RE-OPENED/RE-CLOSED history and Kickback's
    COMPLIANT clause are ignored) and asserts the prose agrees: the
    multi-row sites name exactly the table's RATIFIED row set and its
    DRAFT/OPEN row set, and each per-row site's row is RATIFIED in the
    table. A future status change -- a DR un-ratifying a row, or a
    DR-006-style re-open of a RATIFIED row -- now fails here instead of
    silently falsifying every record written afterwards. The negative
    tests mutate a COPY of the table text (never the README) to prove
    the guard bites on every row.

    Test-only change: no README, record, or decision-record content is
    modified (issue #290's acceptance criteria)."""

    README = SIM_DIR.parent / "README.md"

    # Table row name -> the name the driver prose uses for it (the prose
    # writes "Supply/power" without spaces; the table's cell is
    # "Supply / power").
    ROW_NAMES = {
        "Offset sigma": "Offset sigma",
        "Input-referred noise": "Input-referred noise",
        "Decision time vs. overdrive": "Decision time vs. overdrive",
        "Kickback": "Kickback",
        "Supply / power": "Supply/power",
    }

    # CLAIM_TEXT's status clauses, as (regex over the whitespace-collapsed
    # text, status asserted, table rows the clause names). A pattern
    # failing to match means the wording drifted and this test's row
    # bookkeeping must be re-cut alongside it.
    CLAIM_TEXT_CLAUSES = (
        (r"the Offset sigma, Input-referred noise, and Kickback rows "
         r"are RATIFIED",
         "RATIFIED", ("Offset sigma", "Input-referred noise", "Kickback")),
        (r"Decision time vs\. overdrive is RATIFIED",
         "RATIFIED", ("Decision time vs. overdrive",)),
        (r"per DR-015 \(2026-12-13\) Supply/power is RATIFIED",
         "RATIFIED", ("Supply / power",)),
    )

    # subset_corner_campaign_reason()'s status clauses, same shape.
    SUBSET_REASON_CLAUSES = (
        (r"all five of the target-spec table's rows are RATIFIED "
         r"\(DR-002: Offset sigma, Input-referred noise, Kickback; "
         r"DR-005: Decision time vs\. overdrive; DR-015: Supply/power\)",
         "RATIFIED", ("Offset sigma", "Input-referred noise", "Kickback",
                      "Decision time vs. overdrive", "Supply / power")),
    )

    # reset.py's clause is a whole-table claim: every row RATIFIED --
    # checked as such below.
    RESET_CLAUSE_PATTERNS = (
        r"the target-spec table's five rows are all RATIFIED "
        r"\(DR-002, DR-005, DR-015\)",
    )

    # Per-row "Ratified bound comparison" sites: (module file, table row).
    PER_ROW_SITES = (
        ("offset.py", "Offset sigma"),
        ("noise.py", "Input-referred noise"),
        ("noise_tran.py", "Input-referred noise"),
        ("kickback.py", "Kickback"),
        ("power.py", "Supply / power"),
    )

    def _readme_row_statuses(self, readme_text=None):
        """Parse README.md's target-spec table into
        {row name: "RATIFIED" | "DRAFT / OPEN"} from each row's leading
        bold status token. `readme_text` lets the negative tests parse a
        mutated copy instead of the committed file."""
        if readme_text is None:
            readme_text = self.README.read_text(encoding="utf-8")
        statuses = {}
        in_table = False
        for line in readme_text.splitlines():
            stripped = line.strip()
            if not stripped.startswith("|"):
                if in_table:
                    break  # the table ended; stop scanning
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if cells[:2] == ["Parameter", "Status"]:
                in_table = True
                continue
            if not in_table:
                continue
            if all(set(c) <= set("-: ") for c in cells):
                continue  # the |---|---| separator row
            m = re.match(r"\*\*(RATIFIED|DRAFT / OPEN)\b", cells[1])
            self.assertIsNotNone(
                m,
                f"unrecognized leading status token in the target-spec "
                f"table's {cells[0]!r} row: {cells[1]!r} -- the prose "
                f"sites and this parser must move together (issue #290)",
            )
            statuses[cells[0]] = m.group(1)
        return statuses

    def _assert_prose_agrees_with(self, statuses):
        """Cross-check the seven hardcoded status claims against the
        parsed table. Raises AssertionError on any disagreement, so the
        negative tests can drive it with mutated table copies."""
        prose_ratified = {
            self.ROW_NAMES[r] for r, s in statuses.items() if s == "RATIFIED"}
        prose_draft = {
            self.ROW_NAMES[r] for r, s in statuses.items()
            if s == "DRAFT / OPEN"}

        # (a) the multi-row sites must name exactly the table's
        # RATIFIED row set and its DRAFT/OPEN row set.
        for text, clauses, what in (
            (" ".join(cd_run._shared.CLAIM_TEXT.split()),
             self.CLAIM_TEXT_CLAUSES, "_shared.CLAIM_TEXT"),
            (" ".join(cd_run.subset_corner_campaign_reason().split()),
             self.SUBSET_REASON_CLAUSES,
             "_shared.subset_corner_campaign_reason()"),
        ):
            claimed_ratified, claimed_draft = set(), set()
            for pattern, status, rows in clauses:
                self.assertRegex(
                    text, pattern,
                    f"{what}'s status wording drifted; re-cut it and this "
                    f"test's row bookkeeping together (issue #290): "
                    f"expected {pattern!r}",
                )
                (claimed_ratified if status == "RATIFIED"
                 else claimed_draft).update(
                     self.ROW_NAMES[r] for r in rows)
            self.assertEqual(
                claimed_ratified, prose_ratified,
                f"{what} claims {sorted(claimed_ratified)} RATIFIED "
                f"but the table says {sorted(prose_ratified)} "
                f"(issue #290)",
            )
            self.assertEqual(
                claimed_draft, prose_draft,
                f"{what} claims {sorted(claimed_draft)} DRAFT/OPEN "
                f"but the table says {sorted(prose_draft)} "
                f"(issue #290)",
            )

        # (b) reset.py's whole-table claim: its clause must still say
        # every row is RATIFIED, and the table must agree -- no row
        # DRAFT/OPEN, every row RATIFIED.
        reset_texts = _string_constants(
            SIM_DIR / "comparator-decision" / "reset.py")
        clause = [t for t in reset_texts if "full ratified PVT matrix" in t]
        self.assertEqual(
            len(clause), 1,
            "reset.py's subset-corner clause moved or vanished "
            "(issue #290)",
        )
        for pattern in self.RESET_CLAUSE_PATTERNS:
            self.assertRegex(
                clause[0], pattern,
                "reset.py's corner-matrix status wording drifted; re-cut "
                f"it and this test together (issue #290): expected "
                f"{pattern!r}",
            )
        self.assertEqual(
            prose_draft, set(),
            f"reset.py's clause claims every row RATIFIED but the table "
            f"says {sorted(prose_draft)} are DRAFT/OPEN (issue #290)",
        )
        self.assertEqual(
            prose_ratified, set(self.ROW_NAMES.values()),
            f"reset.py's clause claims every row RATIFIED but the table "
            f"says {sorted(prose_ratified)} are (issue #290)",
        )

        # (c) each per-row site claims its own row, and the table agrees.
        for filename, row in self.PER_ROW_SITES:
            texts = _string_constants(
                SIM_DIR / "comparator-decision" / filename)
            self.assertTrue(
                any(f"the {row} row is RATIFIED" in t for t in texts),
                f"{filename} no longer states the {row} row's RATIFIED "
                f"status; re-cut it and this test together (issue #290)",
            )
            self.assertEqual(
                statuses[row], "RATIFIED",
                f"{filename} still claims the {row} row RATIFIED, but "
                f"the table now says {statuses[row]!r} (issue #290)",
            )

    def _flip_leading_status(self, readme_text, row, new_token):
        """Return a COPY of `readme_text` with `row`'s leading bold
        status token replaced by `new_token` -- a stand-in for the README
        change the prose failed to track. The real README is never
        written (issue #290's acceptance criteria)."""
        lines = readme_text.splitlines(keepends=True)
        prefix = f"| {row} |"
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                new_line, n = re.subn(
                    r"\*\*(?:RATIFIED|DRAFT / OPEN)\b",
                    f"**{new_token}**", line, count=1)
                self.assertEqual(
                    n, 1, f"no leading status token found on {row!r}'s "
                    f"table row -- the parser and this helper drifted")
                lines[i] = new_line
                return "".join(lines)
        self.fail(f"row {row!r} not found in the table text")

    def test_prose_agrees_with_the_committed_table(self):
        """The cross-check itself, against the committed README (issue
        #290 acceptance criterion 3: passes on current main, changing no
        README/record/DR content)."""
        statuses = self._readme_row_statuses()
        self.assertEqual(
            set(statuses), set(self.ROW_NAMES),
            "README target-spec table rows were added, removed, or "
            "renamed -- the prose sites and this test must move together "
            "(issue #290)",
        )
        self._assert_prose_agrees_with(statuses)

    def test_no_row_is_draft(self):
        """The committed table leaves no row DRAFT / OPEN: DR-015
        (2026-12-13) ratified Supply/power, the last open row. The
        cross-check asserts it through the prose -- every site claims
        the RATIFIED set and none claims a DRAFT/OPEN row -- and the
        parsed table is checked directly so the fact is stated, not
        inferred (issue #568)."""
        statuses = self._readme_row_statuses()
        self.assertEqual(
            {r for r, s in statuses.items() if s == "DRAFT / OPEN"}, set(),
            "a target-spec row is DRAFT / OPEN again; the prose sites "
            "and this test must be re-cut together (issue #290)",
        )
        self._assert_prose_agrees_with(statuses)

    def test_guard_bites_when_any_row_flips_to_draft(self):
        """Negative case, on a mutated COPY of the table: flipping ANY
        row to DRAFT / OPEN without touching the prose must fail the
        cross-check (issue #290 acceptance criterion 1) -- the
        DR-006-style re-open, and the un-ratification of the row DR-015
        ratified last. Every row is flipped in turn, so no row's
        RATIFIED status can quietly stop being checked."""
        statuses = self._readme_row_statuses()
        ratified_rows = sorted(
            r for r, s in statuses.items() if s == "RATIFIED")
        self.assertEqual(len(ratified_rows), len(self.ROW_NAMES))
        for row in ratified_rows:
            with self.subTest(row=row):
                mutated = self._flip_leading_status(
                    self.README.read_text(encoding="utf-8"),
                    row, "DRAFT / OPEN")
                # Only the cross-check may raise inside the block: the
                # parse of the mutated copy runs outside it, so a parse
                # failure cannot satisfy the test.
                mutated_statuses = self._readme_row_statuses(mutated)
                with self.assertRaisesRegex(AssertionError, "issue #290"):
                    self._assert_prose_agrees_with(mutated_statuses)


if __name__ == "__main__":
    unittest.main()
