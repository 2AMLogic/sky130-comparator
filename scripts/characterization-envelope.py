#!/usr/bin/env python3
"""T1 item 8's evidence envelope, with the freshness check run live (issue #86).

    python3 scripts/characterization-envelope.py             # emit the envelope
    python3 scripts/characterization-envelope.py --update    # re-pin after an edit
    python3 scripts/characterization-envelope.py --selftest  # hermetic negative controls

`klt signoff` grades T1 item 8 from a **command-backed** manifest entry --
`"8": {"command": ["python3", "scripts/characterization-envelope.py"]}` --
and grades it against *this* run's own stdout. So the envelope this script
prints is not a committed file being read back: it is computed on the spot,
and its `status` reports whether `sim/characterization-report.md` and every
artifact that report's "Evidence index" names are still byte-for-byte the
ones the pins in `sim/characterization-envelope.json` were taken from.

Why a command and not a file
----------------------------
`klt signoff --manifest` reports `input_verified` on every `met` citation --
"was the pinned hash checked against the artifact itself, or only against
another claim?". As of `klt` 0.6.0, the pin when this shape was chosen, a
`"kind": "generic"` envelope (the only kind T1 item 8 accepts) listed no
input-artifact field, so that answer was structurally always `null` and the
grader could not anchor the citation's freshness to anything. The gap was
filed upstream, generically, as 2AMLogic/klayout-tools#2403, and it is closed
at the pin: under the currently pinned `klt` 0.8.0 a command-backed `generic`
envelope with `provenance.input` is re-hashed and `input_verified` is
populated (observed 2026-11-23 by the probe recorded in issue #234). As of
0.6.0 the three file-backed shapes each failed a different way:

- pinned `content_hash`, no matching envelope provenance -> `unmet` /
  `unverifiable_provenance`;
- pinned `content_hash` + matching provenance -> `met`, but with 0.6.0's
  never-re-hashed `input_verified: null`, `scripts/check-t1-signoff.py`
  rule 3 warned on *every* run (at 0.8.0 the re-hash turns that standing
  warning into an affirmative pass);
- no pinned `content_hash` -> `met`, no warning, and **no freshness anchor at
  all** -- a rotted report would keep grading `met`, which
  `manifests/design-evidence-tiers.md`'s "Staleness is failure" forbids.

Running the hash comparison here, live, gives the anchor without a standing
warning: the emitted envelope deliberately carries **no `provenance` block**,
so the citation's `content_hash` is `null` and rule 3 never fires, while
drift still renders the item `unmet` because it changes this envelope's
`status`. Since 0.8.0 the grader could anchor this citation itself, so that
shape and the hand-rolled compare are kept by operator ruling (2026-11-23,
option b, issue #234), not because `klt` cannot.

The drift signal is the `status` field, NOT the exit code
---------------------------------------------------------
`klt signoff`'s `_grade_evidence` parses a command-backed entry's stdout
*before* it inspects `exit_status`, and "if stdout parses, the envelope flows
into `_classify`/`_check_passed` regardless of `exit_status`". A guard that
exited 1 while still printing `status: "pass"` would therefore grade `met`
anyway. This script derives its exit code *from* the status (never the other
way round) and the selftest asserts that invariant directly.

Stdout discipline: in emit mode stdout carries the envelope JSON and nothing
else. Diagnostics go to stderr.

Stdlib only, no virtualenv required. `report_cases` is shared with the other
`scripts/*.py` gates via `_gate_common.py` so the selftest output convention
cannot drift.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _gate_common import load_json, report_cases  # noqa: E402
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "sim/comparator-decision"))
from _shared import NOISE_EXTRACTION_INPUTS  # noqa: E402
from _t1_offset_evidence import ROW_OFFSET_EXTRACTED, check_offset_yield  # noqa: E402

REPORT_REL = "sim/characterization-report.md"
PINS_REL = "sim/characterization-envelope.json"

#: `klt signoff` requires `schema_version`, `kind` and `status` on a generic
#: envelope (`_GenericRequired`); everything else below is optional and is
#: never read by any grading rule.
ENVELOPE_SCHEMA_VERSION = 1

#: Where the report's machine-readable citation list starts. Everything after
#: this heading is the index; nothing before it is parsed as one, so the
#: per-row measurement tables (whose first column is a corner name, not a
#: path) can never be mistaken for citations.
INDEX_HEADING = "## Evidence index"

#: An index row: a Markdown table row whose first cell is a backticked
#: repo-relative path.
_INDEX_ROW_RE = re.compile(r"^\|\s*`([^`|]+)`\s*\|")

#: Any evidence record the report mentions *anywhere*. Used for the
#: under-indexing check: a figure cited in a row table but forgotten in the
#: index would otherwise be unpinned, and could rot unnoticed. This is one of
#: TWO sources feeding that check -- see `measurement_row_paths` below for the
#: other, which catches non-record artifacts this regex cannot match.
_RECORD_PATH_RE = re.compile(
    r"sim/comparator-decision/records/[0-9]{8}-[0-9]{6}-[0-9a-f]+\.md"
)

#: The numbered measurement sections' table rows: everything from '## 1.' up
#: to (not including) '## Coverage'. The provenance table at the top of the
#: report, and every heading before '## 1.', sit outside this window on
#: purpose -- their citations (`sim/pdk.json`, `design/comparator.sch`, the
#: testbench decks, etc.) are tooling/process mentions, not the report's own
#: measurement figures, and must not feed the under-indexing check.
_MEASUREMENT_SECTION_START_RE = re.compile(r"^## 1\. ", re.MULTILINE)
_MEASUREMENT_SECTION_END_RE = re.compile(r"^## Coverage", re.MULTILINE)

#: A backticked repo-relative path inside a measurement-section table row --
#: at least one directory separator and a file extension, so a plain
#: backticked corner name (`` `tt_mm` ``) or unit (`` `V/V` ``) can't match.
_MEASUREMENT_PATH_RE = re.compile(r"`([\w./-]+/[\w.-]+\.[\w]+)`")


def sha256_file(path: Path) -> str | None:
    """`sha256:<hex>` for `path`, or None when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 16), b""):
                digest.update(chunk)
    except OSError:
        return None
    return f"sha256:{digest.hexdigest()}"


def parse_index(report_text: str) -> list[str]:
    """The repo-relative artifact paths listed in the report's Evidence index,
    in document order, de-duplicated.

    Raises `ValueError` when the heading is absent -- a report with no index
    cites nothing checkable, which must not read as "nothing drifted".
    """
    marker = report_text.find(INDEX_HEADING)
    if marker < 0:
        raise ValueError(
            f"{REPORT_REL} has no '{INDEX_HEADING}' section -- there is "
            "nothing to pin"
        )
    seen: list[str] = []
    for line in report_text[marker:].splitlines():
        match = _INDEX_ROW_RE.match(line)
        if match:
            path = match.group(1).strip()
            if path not in seen:
                seen.append(path)
    if not seen:
        raise ValueError(f"{REPORT_REL}'s '{INDEX_HEADING}' section lists no paths")
    return seen


def mentioned_records(report_text: str) -> set[str]:
    return set(_RECORD_PATH_RE.findall(report_text))


def measurement_row_paths(report_text: str) -> set[str]:
    """Every backticked repo-relative path cited from a table row inside the
    numbered measurement sections ('## 1.' through '## 5.', ending at
    '## Coverage') -- record or not.

    Unlike `mentioned_records`, this is not anchored to the evidence-record
    filename family, so it also catches a non-record artifact (a probe deck,
    a `spec/decision-records/*.md` cited from a row rather than in prose)
    when it drifts out of the Evidence index. When the report has no '## 1.'
    heading at all -- as the hermetic selftest fixtures do -- this returns an
    empty set rather than raising, so the fixtures that predate the numbered
    sections are unaffected; only `mentioned_records` fires for them.
    """
    start = _MEASUREMENT_SECTION_START_RE.search(report_text)
    if start is None:
        return set()
    end = _MEASUREMENT_SECTION_END_RE.search(report_text, start.end())
    section = report_text[start.end() : end.start() if end else len(report_text)]
    paths: set[str] = set()
    for line in section.splitlines():
        if line.lstrip().startswith("|"):
            paths.update(_MEASUREMENT_PATH_RE.findall(line))
    return paths


def compute_pins(root: Path) -> dict:
    """The freshness block for the *current* tree -- what `--update` writes."""
    report_path = root / REPORT_REL
    report_text = report_path.read_text(encoding="utf-8")
    artifacts = []
    for rel in parse_index(report_text):
        artifacts.append({"path": rel, "content_hash": sha256_file(root / rel)})
    return {
        "generator": ["python3", "scripts/characterization-envelope.py"],
        "report": {
            "path": REPORT_REL,
            "content_hash": sha256_file(report_path),
        },
        "artifacts": artifacts,
    }


def record_input_errors(root: Path, rel: str) -> list[str]:
    """Check the measured input separately from the hash of the record itself."""
    if not _RECORD_PATH_RE.fullmatch(rel):
        return []
    try:
        record = (root / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"cannot read measurement record {rel}: {exc}"]
    provenance = re.findall(
        r"^(?:- )?\*\*Netlist provenance\*\*:?[ \t]+(.+)$", record, re.M
    )
    if len(provenance) != 1:
        return [f"{rel}: missing or ambiguous netlist provenance"]
    if provenance[0].startswith("schematic-derived"):
        return []
    if not provenance[0].startswith("POST-LAYOUT / EXTRACTED"):
        return [f"{rel}: unrecognized netlist provenance"]

    writer = re.search(
        r"^Written by `sim/comparator-decision/run\.py ([\w-]+)`", record, re.M
    )
    sources = NOISE_EXTRACTION_INPUTS.get(writer[1]) if writer else None
    if sources:
        fields = [(f"Extraction input {name} sha256", name) for name in sources]
    else:
        fields = [("DUT netlist sha256", "comparator.pex.spice")]
    errors = []
    for label, name in fields:
        digests = re.findall(
            rf"^- {re.escape(label)}: `([0-9a-f]{{64}})`(?:[ \t].*)?$", record, re.M
        )
        actual = sha256_file(root / "layout" / name)
        if actual is None or len(digests) != 1 or f"sha256:{digests[0]}" != actual:
            errors.append(f"{rel}: measured {label} {digests} does not match layout/{name} ({actual})")
    return errors


def measurement_input_errors(root: Path, rel: str) -> list[str]:
    path = Path(rel)
    if not (path.is_relative_to("sim/comparator-decision/klt-t1") and path.suffix == ".json"):
        return record_input_errors(root, rel)
    try:
        report = load_json(root / path, "characterization evidence")
        if "samples" in report and any(
            m.get("spec_row") == ROW_OFFSET_EXTRACTED for m in report.get("measurements", [])
        ):
            _, errors = check_offset_yield(root, report)
            return [f"{rel}: {error}" for error in errors]
        netlist = report.get("netlist")
        if isinstance(netlist, dict) and netlist.get("scope") == "repo":
            source = (root / netlist["path"]).resolve()
            if not source.is_relative_to(root.resolve()):
                return [f"{rel}: netlist is outside the repository"]
            measured = report["environment"]["netlist_sha256"]
            if f"sha256:{measured}" != sha256_file(source):
                return [f"{rel}: measured netlist does not match {netlist['path']}"]
    except (AttributeError, KeyError, OSError, TypeError, ValueError, SystemExit) as error:
        return [f"{rel}: invalid characterization evidence: {error}"]
    return []


def verify(root: Path) -> tuple[str, dict, list[str]]:
    """Re-hash the report and its cited artifacts against the committed pins.

    Returns `(status, verification, failures)` where `status` is `"pass"`
    only when `failures` is empty. Every anticipated problem -- a missing
    pins file, an unparsable one, a vanished report -- is reported as a
    failure here rather than raised, so the caller always has a well-formed
    envelope to print: an unparsable stdout would render
    `unreadable_evidence`/`command_failed`, which is also `unmet` but says
    less about why.
    """
    failures: list[str] = []
    verification: dict = {
        "report": {"path": REPORT_REL, "pinned": None, "actual": None, "match": False},
        "artifacts": {
            "pinned": 0,
            "verified": 0,
            "drifted": [],
            "missing": [],
        },
        "index": {"unpinned": [], "stale_pins": [], "unindexed_records": []},
    }

    pins_path = root / PINS_REL
    try:
        pins_doc = json.loads(pins_path.read_text(encoding="utf-8"))
    except OSError:
        failures.append(f"pins file not readable: {PINS_REL}")
        return "fail", verification, failures
    except json.JSONDecodeError as exc:
        failures.append(f"pins file is not valid JSON: {PINS_REL}: {exc}")
        return "fail", verification, failures
    if not isinstance(pins_doc, dict):
        failures.append(f"pins file is not a JSON object: {PINS_REL}")
        return "fail", verification, failures

    freshness = pins_doc.get("freshness")
    if not isinstance(freshness, dict):
        failures.append(f"pins file has no 'freshness' object: {PINS_REL}")
        return "fail", verification, failures

    report_pin = freshness.get("report")
    if not isinstance(report_pin, dict) or not isinstance(
        report_pin.get("content_hash"), str
    ):
        failures.append(
            "pins file 'freshness.report' is not an object with a "
            f"content_hash string: {PINS_REL}"
        )
        return "fail", verification, failures
    pinned_report = report_pin["content_hash"]
    pinned_artifacts = freshness.get("artifacts")
    if not isinstance(pinned_artifacts, list):
        failures.append(f"pins file has no 'freshness.artifacts' array: {PINS_REL}")
        return "fail", verification, failures

    report_path = root / REPORT_REL
    actual_report = sha256_file(report_path)
    verification["report"]["pinned"] = pinned_report
    verification["report"]["actual"] = actual_report
    if actual_report is None:
        failures.append(f"report not readable: {REPORT_REL}")
    elif actual_report != pinned_report:
        failures.append(
            f"{REPORT_REL} drifted: pinned {pinned_report}, actual "
            f"{actual_report} -- re-run with --update"
        )
    else:
        verification["report"]["match"] = True

    pinned_paths = []
    verification["artifacts"]["pinned"] = len(pinned_artifacts)
    for entry in pinned_artifacts:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("path"), str)
            or not isinstance(entry.get("content_hash"), str)
        ):
            failures.append(
                f"malformed pin entry in {PINS_REL} (needs string 'path' and "
                f"'content_hash'): {entry!r}"
            )
            continue
        rel = entry["path"]
        pinned_paths.append(rel)
        actual = sha256_file(root / rel)
        if actual is None:
            verification["artifacts"]["missing"].append(rel)
            failures.append(f"cited artifact missing or unreadable: {rel}")
        elif actual != entry.get("content_hash"):
            verification["artifacts"]["drifted"].append(rel)
            failures.append(
                f"cited artifact drifted: {rel} (pinned "
                f"{entry.get('content_hash')}, actual {actual}) -- re-run "
                "with --update"
            )
        else:
            errors = measurement_input_errors(root, rel)
            if errors:
                failures.extend(errors)
                verification["artifacts"]["drifted"].append(rel)
            else:
                verification["artifacts"]["verified"] += 1

    # The index must agree with the pins in BOTH directions, and the report
    # body must not cite an evidence record the index forgot: a pin set that
    # is merely a subset of what the report leans on is not a freshness
    # anchor for the parts it omits.
    if actual_report is not None:
        report_text = report_path.read_text(encoding="utf-8")
        try:
            indexed = parse_index(report_text)
        except ValueError as exc:
            failures.append(str(exc))
            indexed = []
        unpinned = [rel for rel in indexed if rel not in pinned_paths]
        stale = [rel for rel in pinned_paths if rel not in indexed]
        # Union, not either check alone: the record-family regex and the
        # measurement-row-table scan cover different citation shapes (prose
        # vs. table row; record filename vs. any path), and neither
        # subsumes the other -- see `measurement_row_paths`'s docstring for
        # why the fixtures without numbered sections still need
        # `mentioned_records` to fire.
        cited = mentioned_records(report_text) | measurement_row_paths(report_text)
        unindexed = sorted(cited - set(indexed))
        verification["index"]["unpinned"] = unpinned
        verification["index"]["stale_pins"] = stale
        verification["index"]["unindexed_records"] = unindexed
        for rel in unpinned:
            failures.append(
                f"{REPORT_REL} indexes {rel} but the pins do not cover it "
                "-- re-run with --update"
            )
        for rel in stale:
            failures.append(
                f"pins cover {rel} but {REPORT_REL}'s index no longer lists "
                "it -- re-run with --update"
            )
        for rel in unindexed:
            failures.append(
                f"{REPORT_REL} cites {rel} (an evidence record, or a "
                "measurement-section table-row artifact) but does not list "
                "it in the Evidence index -- it would go unpinned"
            )

    return ("pass" if not failures else "fail"), verification, failures


def build_envelope(status: str, verification: dict, failures: list[str]) -> dict:
    """The `"kind": "generic"` envelope `klt signoff` grades item 8 on.

    Deliberately carries **no `provenance` block**. That was a `klt` 0.6.0
    fact: 0.6.0 would read a `provenance.input.content_hash` into the
    citation without ever re-hashing it (`generic` had no
    `_INPUT_ARTIFACT_FIELDS` entry then), which is exactly the
    `input_verified: null` + non-empty `content_hash` shape
    `scripts/check-t1-signoff.py` rule 3 warns on. At the pinned 0.8.0 the
    re-hash happens and `input_verified` is populated (observed 2026-11-23
    by the probe recorded in issue #234); the no-`provenance` shape is kept
    by operator ruling (2026-11-23, option b), so the hashes live under
    `verification` instead, where no grading rule reads them and no gate
    rule mistakes them for a grader-verified pin.
    """
    verified = verification["artifacts"]["verified"]
    pinned = verification["artifacts"]["pinned"]
    if status == "pass":
        summary = (
            f"{REPORT_REL} and {verified}/{pinned} cited artifacts match their pins. "
            "Indexed post-layout measurements match the current extraction. "
            "The report identifies the available measurements and gaps for each spec row."
        )
    else:
        summary = (
            f"STALE OR INCOMPLETE: {len(failures)} freshness failure(s) "
            f"against {REPORT_REL}; the aggregated characterization report "
            "no longer matches the evidence it cites."
        )
    envelope = {
        "schema_version": ENVELOPE_SCHEMA_VERSION,
        "kind": "generic",
        "status": status,
        "summary": summary,
        "source": REPORT_REL,
        "verification": verification,
    }
    if failures:
        envelope["verification"]["failures"] = failures
    return envelope


def run_emit(root: Path, stream=None, quiet: bool = False) -> int:
    status, verification, failures = verify(root)
    envelope = build_envelope(status, verification, failures)
    print(json.dumps(envelope, indent=2), file=stream or sys.stdout)
    if not quiet:
        for line in failures:
            print(f"characterization-envelope: FAIL: {line}", file=sys.stderr)
    # Derived FROM the status, never the other way round -- see the module
    # docstring: klt parses stdout before it looks at the exit code.
    return 0 if status == "pass" else 1


def run_update(root: Path, quiet: bool = False) -> int:
    pins_path = root / PINS_REL
    try:
        existing = json.loads(pins_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        existing = {}
    # A parsable but non-object document (list, string, number, null) is
    # treated like an absent one: rebuild from scratch. Hashes come solely
    # from compute_pins, so nothing pass-shaped is carried over.
    if not isinstance(existing, dict):
        existing = {}
    existing_summary = existing.get("summary")
    if not isinstance(existing_summary, str):
        existing_summary = None
    freshness = compute_pins(root)
    missing = [a["path"] for a in freshness["artifacts"] if a["content_hash"] is None]
    if freshness["report"]["content_hash"] is None:
        print(
            f"characterization-envelope: cannot read {REPORT_REL}", file=sys.stderr
        )
        return 1
    if missing:
        for rel in missing:
            print(
                f"characterization-envelope: FAIL: indexed artifact does not "
                f"exist: {rel}",
                file=sys.stderr,
            )
        return 1
    errors = [
        error for entry in freshness["artifacts"]
        for error in measurement_input_errors(root, entry["path"])
    ]
    if errors:
        for error in errors:
            print(f"characterization-envelope: FAIL: {error}", file=sys.stderr)
        return 1
    doc = {
        "schema_version": ENVELOPE_SCHEMA_VERSION,
        "kind": "generic",
        "status": "pass",
        "summary": existing_summary
        or (
            "Reference shape for T1 item 8's generic evidence envelope, and "
            "the freshness pins scripts/characterization-envelope.py checks "
            "against. NOT cited directly by manifests/sky130-comparator.json "
            "-- the manifest cites the command, so the hash comparison "
            "happens live."
        ),
        "source": REPORT_REL,
        "freshness": freshness,
    }
    pins_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    if not quiet:
        print(
            f"characterization-envelope: re-pinned {PINS_REL} "
            f"({len(freshness['artifacts'])} artifact(s) + the report)",
            file=sys.stderr,
        )
    return 0


# --------------------------------------------------------------------------- #
# Hermetic selftest -- the negative controls that prove the drift guard bites
# --------------------------------------------------------------------------- #

_FIXTURE_REPORT = """# Fixture characterization report

Row 1 rests on `sim/comparator-decision/records/20260101-000000-abc1234.md`.

## Evidence index

| Artifact | Row(s) | What it carries |
|---|---|---|
| `sim/comparator-decision/records/20260101-000000-abc1234.md` | 1 | fixture |
| `spec/decision-records/DR-000-fixture.md` | 1 | fixture |
"""


def _make_fixture(
    tmp: Path,
    report_text: str = _FIXTURE_REPORT,
    extra_files: Mapping[str, str] | None = None,
) -> Path:
    """The fixture skeleton every selftest scenario is built on.

    `report_text` swaps in a different report body; `extra_files` maps
    repo-relative paths to contents for any artifact that body cites beyond
    the two the skeleton always writes (parent directories are created as
    needed).
    """
    root = tmp
    (root / "sim" / "comparator-decision" / "records").mkdir(parents=True)
    (root / "spec" / "decision-records").mkdir(parents=True)
    (root / REPORT_REL).write_text(report_text, encoding="utf-8")
    (
        root / "sim/comparator-decision/records/20260101-000000-abc1234.md"
    ).write_text("- **Netlist provenance**: schematic-derived\n", encoding="utf-8")
    (root / "spec/decision-records/DR-000-fixture.md").write_text(
        "fixture DR\n", encoding="utf-8"
    )
    # Load-bearing ordering: every extra artifact must exist BEFORE
    # `run_update` pins the report's citations. `sha256_file` returns None for
    # a path it cannot read, so a file written after the pin step would be
    # pinned as a null hash instead of its contents.
    for rel, text in (extra_files or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    run_update(root, quiet=True)
    return root


#: A fixture with a numbered measurement section citing a non-record
#: artifact from a table row -- the shape issue #102 fixes. `_FIXTURE_REPORT`
#: above has no '## 1.' heading at all, so it can only ever exercise
#: `_RECORD_PATH_RE`; this fixture exercises `measurement_row_paths` instead.
_FIXTURE_REPORT_WITH_MEASUREMENT_ROW = """# Fixture characterization report with a measurement row

## 1. Fixture measurement

| Quantity | Figure | Source |
|---|---|---|
| something | 1.23 | `spec/fixture-support/probe.spice` |

## Coverage

Nothing else measured.

## Evidence index

| Artifact | Row(s) | What it carries |
|---|---|---|
| `sim/comparator-decision/records/20260101-000000-abc1234.md` | 1 | fixture |
| `spec/decision-records/DR-000-fixture.md` | 1 | fixture |
| `spec/fixture-support/probe.spice` | 1 | fixture non-record artifact, cited from a measurement row |
"""


def _make_fixture_with_measurement_row(tmp: Path) -> Path:
    return _make_fixture(
        tmp,
        _FIXTURE_REPORT_WITH_MEASUREMENT_ROW,
        {"spec/fixture-support/probe.spice": "* fixture probe deck\n"},
    )


def _emit(root: Path) -> tuple[int, dict]:
    """Run the emit path exactly as `klt signoff` would, capturing stdout."""
    import io

    buf = io.StringIO()
    code = run_emit(root, stream=buf, quiet=True)
    return code, json.loads(buf.getvalue())


def run_selftest() -> int:
    cases: list[tuple[str, bool]] = []
    invariant_holds = True

    # Build each fixture skeleton ONCE; every scenario then copies its
    # template (shutil.copytree) instead of re-running `_make_fixture()` +
    # `run_update()` on identical inputs -- the pattern
    # scripts/check-sim-append-only.py took in #463.
    templates_tmp = tempfile.TemporaryDirectory()
    templates = Path(templates_tmp.name)
    default_template = _make_fixture(templates / "default")
    row_template = _make_fixture_with_measurement_row(templates / "row")

    def scenario(name, mutate=None, expect_status="fail", template=None):
        nonlocal invariant_holds
        with tempfile.TemporaryDirectory() as td:
            root = shutil.copytree(
                default_template if template is None else template,
                Path(td), dirs_exist_ok=True,
            )
            if mutate is not None:
                mutate(root)
            code, env = _emit(root)
        passed = env.get("status") == expect_status
        passed = passed and (code == 0) == (expect_status == "pass")
        # The invariant this whole design rests on: klt reads stdout before
        # exit_status, so a nonzero exit must NEVER be accompanied by
        # `status: "pass"`.
        if code != 0 and env.get("status") == "pass":
            invariant_holds = False
        cases.append((name, passed))
        return env

    env = scenario("drift-free tree emits status: pass", expect_status="pass")

    # Keep the record and its pin identical while changing just the extraction.
    # For noise the recorded DUT netlist hash is the per-corner deck hash.
    fixture_id = "sim/comparator-decision/records/20260101-000000-abc1234.md"
    for bench in ("power", "noise", "noise-tran"):
        layout = {"layout/comparator.pex.spice": "full DUT\n"}
        lines = ["- **Netlist provenance**: POST-LAYOUT / EXTRACTED"]
        measured = layout["layout/comparator.pex.spice"] if bench == "power" else "test deck\n"
        lines.append(f"- DUT netlist sha256: `{hashlib.sha256(measured.encode()).hexdigest()}`")
        for name in NOISE_EXTRACTION_INPUTS.get(bench, ()):
            contents = layout.setdefault("layout/" + name, name + "\n")
            digest = hashlib.sha256(contents.encode()).hexdigest()
            lines.append(f"- Extraction input {name} sha256: `{digest}`")
        lines.append(f"Written by `sim/comparator-decision/run.py {bench}`.")
        template = _make_fixture(
            templates / bench, extra_files={fixture_id: "\n".join(lines), **layout}
        )
        scenario(f"current extracted {bench} record passes", expect_status="pass", template=template)
        for path in layout:
            scenario(
                f"{bench} record with a stale {path} fails despite matching its pin",
                lambda root, path=path: (root / path).write_text("new extraction\n"),
                template=template,
            )

    body_path = "sim/comparator-decision/klt-t1/bodies/power-body-extracted.spice"
    report_path = "sim/comparator-decision/klt-t1/report-power.json"
    body = "* measured body\n"
    power_report = {
        "netlist": {"scope": "repo", "path": body_path},
        "environment": {"netlist_sha256": hashlib.sha256(body.encode()).hexdigest()},
    }
    template = _make_fixture(
        templates / "power-envelope",
        _FIXTURE_REPORT + f"| `{report_path}` | 5 | power |\n",
        {report_path: json.dumps(power_report), body_path: body},
    )
    scenario("a measured power envelope passes", expect_status="pass", template=template)
    scenario("a power envelope from an older body fails despite matching its pin",
             lambda root: (root / body_path).write_text("* new body\n"), template=template)

    cases.append(
        (
            "envelope carries the three _GenericRequired fields",
            isinstance(env.get("schema_version"), int)
            and env.get("kind") == "generic"
            and isinstance(env.get("status"), str),
        )
    )
    cases.append(
        (
            "envelope carries NO provenance block (kept by operator ruling "
            "2026-11-23 option b; see issue #234)",
            "provenance" not in env,
        )
    )

    scenario(
        "edited report emits status: fail",
        lambda root: (root / REPORT_REL).write_text(
            _FIXTURE_REPORT + "\nan unpinned edit\n", encoding="utf-8"
        ),
    )

    scenario(
        "missing cited record emits status: fail",
        lambda root: (
            root / "sim/comparator-decision/records/20260101-000000-abc1234.md"
        ).unlink(),
    )

    scenario(
        "modified cited record emits status: fail",
        lambda root: (
            root / "sim/comparator-decision/records/20260101-000000-abc1234.md"
        ).write_text("tampered\n", encoding="utf-8"),
    )

    scenario(
        "record cited in the body but absent from the index emits status: fail",
        _repin_without_line("20260101-000000-abc1234.md` | 1 | fixture"),
    )

    scenario(
        "non-record artifact cited from a measurement-section table row but "
        "absent from the index emits status: fail (issue #102)",
        _repin_without_line("spec/fixture-support/probe.spice` | 1 | fixture"),
        template=row_template,
    )

    scenario(
        "missing pins file emits status: fail (and still valid JSON)",
        lambda root: (root / PINS_REL).unlink(),
    )

    scenario(
        "unparsable pins file emits status: fail",
        lambda root: (root / PINS_REL).write_text("{not json", encoding="utf-8"),
    )

    scenario(
        "pin for an artifact the index no longer lists emits status: fail",
        _add_stale_pin,
    )

    def _set_freshness(key, value):
        def mutate(root):
            doc = json.loads((root / PINS_REL).read_text(encoding="utf-8"))
            doc["freshness"][key] = value
            (root / PINS_REL).write_text(json.dumps(doc), encoding="utf-8")

        return mutate

    for label, value in (
        ("string", "deadbeef"),
        ("list", ["deadbeef"]),
        ("number", 7),
        ("null", None),
        ("object without content_hash", {}),
        ("object with non-string content_hash", {"content_hash": 5}),
    ):
        scenario(
            f"freshness.report as {label} emits status: fail",
            _set_freshness("report", value),
        )

    for label, text in (
        ("list", "[]"),
        ("string", '"x"'),
        ("number", "3"),
        ("null", "null"),
    ):
        scenario(
            f"non-object top-level pins document ({label}) emits status: fail",
            lambda root, text=text: (root / PINS_REL).write_text(
                text, encoding="utf-8"
            ),
        )

    for label, entries in (
        ("string entry", ["x"]),
        ("null entry", [None]),
        ("entry without path", [{"content_hash": "ab"}]),
        ("entry without content_hash", [{"path": "a/b.md"}]),
        ("entry with non-string content_hash", [{"path": "a/b.md", "content_hash": 1}]),
    ):
        scenario(
            f"malformed artifact pin ({label}) emits status: fail",
            _set_freshness("artifacts", entries),
        )

    def _update_from_list(root):
        (root / PINS_REL).write_text("[1, 2]", encoding="utf-8")
        run_update(root, quiet=True)

    scenario(
        "--update over a non-object pins document recovers to a verifying pin set",
        _update_from_list,
        expect_status="pass",
    )

    cases.append(
        ("no failing path ever printed status: pass on a nonzero exit", invariant_holds)
    )

    # And the live tree: the committed report and pins must agree, or the
    # committed manifest's item-8 citation is already stale.
    live_status, _, live_failures = verify(REPO_ROOT)
    cases.append(
        (
            f"committed tree verifies clean ({'; '.join(live_failures) or 'no drift'})",
            live_status == "pass",
        )
    )

    templates_tmp.cleanup()
    return report_cases(cases)


def _repin_without_line(needle: str):
    """A mutator dropping every index row containing `needle`, then
    re-pinning, so the report body still cites the dropped artifact: the
    under-indexing case.  Two callers: the evidence record
    (``...abc1234.md` | 1 | fixture``) and, for issue #102's live defect,
    the non-record measurement-section table-row artifact
    (``spec/fixture-support/probe.spice` | 1 | fixture``) -- a citation that
    narrow before the fix (only `_RECORD_PATH_RE`) would keep passing after
    `--update` even though it rots unpinned."""

    def mutate(root: Path) -> None:
        text = (root / REPORT_REL).read_text(encoding="utf-8")
        trimmed = "\n".join(
            line for line in text.splitlines() if needle not in line
        )
        (root / REPORT_REL).write_text(trimmed + "\n", encoding="utf-8")
        run_update(root, quiet=True)

    return mutate


def _add_stale_pin(root: Path) -> None:
    """Pin an artifact the index does not list -- the stale-pin case."""
    extra = root / "spec/decision-records/DR-001-fixture.md"
    extra.write_text("another fixture DR\n", encoding="utf-8")
    doc = json.loads((root / PINS_REL).read_text(encoding="utf-8"))
    doc["freshness"]["artifacts"].append(
        {
            "path": "spec/decision-records/DR-001-fixture.md",
            "content_hash": sha256_file(extra),
        }
    )
    (root / PINS_REL).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Emit T1 item 8's generic evidence envelope, with the report's "
            "freshness checked live."
        )
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--update",
        action="store_true",
        help="re-pin sim/characterization-envelope.json from the current report",
    )
    group.add_argument(
        "--selftest",
        action="store_true",
        help="hermetic fixture test of the drift guard (no klt, no network)",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="tree to verify (default: this script's repository)",
    )
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()
    root = Path(args.repo_root).resolve()
    if args.update:
        return run_update(root)
    return run_emit(root)


if __name__ == "__main__":
    raise SystemExit(main())
