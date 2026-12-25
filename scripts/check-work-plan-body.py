#!/usr/bin/env python3
"""WORK_PLAN.md guide:plan-body region gate (issue #344, reconciled with
the Guide's stamp-on-write by issue #544): the text between
`<!-- guide:plan-body:start -->` and `<!-- guide:plan-body:end -->` is
renderer-owned -- `update_work_plan()` (.loom/roles/guide-documents.md)
compares `render_plan_body()`'s output against the committed region --
so ANY line the renderer cannot produce, and the Guide cannot normalize
away, makes `new_body != old_body` on every Guide tick, regardless of
label state, and the no-op debounce is unreachable: the #5890/#5930
docs-churn failure mode the role file marks DO NOT REINTRODUCE.

The observed recurrence (issue #344): two consecutive Guide docs PRs
(#342, #343) hand-typed a `_Generated: <timestamp> (snapshot; compare
against live labels)_` line as the first line inside the region, when
nothing in the Guide emitted or removed such a line. The stamp was
per-tick re-invention, and each copy cost a Judge `changes-requested`
pass plus a Doctor fix round trip on a PR whose substantive label-state
content was correct both times. This gate turns that recurrence into a
red CI run on the PR itself, before the Judge sees it.

One stamp line is legitimate since Loom #13909 (stamp-on-write, in this
repo since `8e7bb5cb`, 2026-12-04): the Guide's splice step writes
`_Generated: <UTC instant> (snapshot; compare against live labels)_` as
the region's FIRST line (`plan_stamp_line()`; `render_plan_body()` still
emits no such line), and normalizes the committed body through
`strip_plan_stamp()` before the equality test. That exact line -- and
only that line -- therefore never reaches the comparison and cannot make
an unchanged tick look changed. The gate mirrors `strip_plan_stamp()`,
the sed `1{/^_Generated: .* (snapshot; compare against live labels)_$/d;}`
-- line 1 only, anchored at column 0 and at the line end -- and denies
every other timestamp-stamp line: the `_Generated: ...` shape on any line
but the first (after body text, behind a blank line 1, doubled); an
indented or bare `Generated:` variant; a first line that only resembles
the stamp (another suffix, trailing whitespace). Each of those survives
`strip_plan_stamp()` and defeats the debounce exactly as before (issue
#544).

Line endings are the one divergence from the sed: `splitlines()` still
normalizes a CRLF working-tree checkout of an LF blob, so the stamp
passes there too, whereas a plan committed with literal CRLF bytes fails
the Guide's equality test on every line, stamp or none.

Deny-list, not renderer re-implementation: the gate cannot call the shell
renderer, and reimplementing `render_plan_body()` in Python would
duplicate the vendored role file and drift with it (rejected in issue
#344). The minimal mechanical check is the timestamp-stamp prefix above
(`\\b` keeps a word like `GeneratedX` from matching) plus the one
stripped shape. No committed WORK_PLAN.md line starts with "Generated"
(measured 2026-12-06 @ `884b8eca`: `grep -c Generated WORK_PLAN.md` ->
0 -- the committed region predates the stamp-on-write splice), so the
committed-tree case below exercises the stampless shape and the fixture
matrix the stamped one. Other renderer-drift shapes are out of scope
(issue #344).

`selftest` is hermetic: the case matrix runs on fixture text through the
same pure check the gate uses (no repo reads for the matrix itself), plus
one committed-tree regression case -- the checked-in WORK_PLAN.md must
pass. Covered: a clean region passes; the plan stamp passes as line 1,
alone or above body text, LF or CRLF; the same stamp fails on any other
line, behind a blank line 1, doubled, indented, bare (`Generated:`), with
another suffix or with trailing whitespace; the identical line outside
the markers passes; missing start / end / both markers fail; doubled
(unbalanced) and out-of-order markers fail; CRLF line endings extract and
scan the same; and region markdown the renderer legitimately emits
(headings, bullets, `_None._`) does not false-positive.

Same `_gate_common` convention as the other gates in this directory.

Stdlib only, no virtualenv required.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _gate_common import (FAILURES, dispatch, fail, ok,  # noqa: E402
                          report_cases, reset)

REPO_ROOT = Path(__file__).resolve().parents[1]
WORK_PLAN = Path("WORK_PLAN.md")

START_MARKER = "<!-- guide:plan-body:start -->"
END_MARKER = "<!-- guide:plan-body:end -->"

#: The timestamp-stamp prefix Guide ticks re-invent (issue #344). The
#: observed shape is `_Generated: <iso-stamp> (snapshot...)`; a bare
#: `Generated:` is the same stamp without the emphasis underscores.
#: Leading whitespace is tolerated -- an indented stamp defeats the
#: debounce just as thoroughly -- while `\\b` keeps a word merely starting
#: with "Generated" (e.g. `GeneratedX`) from matching.
STAMP_RE = re.compile(r"^\s*_?Generated\b")

#: The one line the deny-list above exempts: the plan stamp the Guide's
#: splice step writes as the region's first line (Loom #13909), in the
#: exact shape `strip_plan_stamp()` (.loom/roles/guide-documents.md)
#: removes before its equality test. Its sed,
#: `1{/^_Generated: .* (snapshot; compare against live labels)_$/d;}`,
#: as a full match: line 1 only, anchored at column 0 AND at the line
#: end. A near-miss (indented, bare `Generated:`, another suffix,
#: trailing text) is not stripped by the sed, so it must fail here too
#: (issue #544); keep in lockstep with the sed.
PLAN_STAMP_RE = re.compile(
    r"_Generated: .* \(snapshot; compare against live labels\)_")


def extract_region(text: str, name: str) -> tuple[list[str], int] | None:
    """The lines strictly between the plan-body markers, with the 1-based
    line number of the first body line; or None after failing.

    Fails (via `_gate_common.fail`) when either marker is missing, when
    either appears more than once (unbalanced), or when the start marker
    does not precede the end marker. `splitlines()` normalizes CRLF, so a
    Windows-checked-out file extracts the same region (issue #344 test
    plan). Split from the stamp scan so the selftest drives the whole
    matrix on fixture text.
    """
    lines = text.splitlines()
    starts = [n for n, line in enumerate(lines, 1) if START_MARKER in line]
    ends = [n for n, line in enumerate(lines, 1) if END_MARKER in line]
    if not starts and not ends:
        fail(f"{name}: neither {START_MARKER} nor {END_MARKER} found -- "
             "the renderer-owned region is missing entirely; without it "
             "update_work_plan() cannot compare or debounce at all")
        return None
    if not starts:
        fail(f"{name}: {START_MARKER} not found (end marker at line "
             f"{ends[0]}) -- unbalanced markers; the region cannot be "
             "extracted, so the renderer comparison is meaningless")
        return None
    if not ends:
        fail(f"{name}: {END_MARKER} not found (start marker at line "
             f"{starts[0]}) -- unbalanced markers; the region cannot be "
             "extracted, so the renderer comparison is meaningless")
        return None
    if len(starts) > 1 or len(ends) > 1:
        fail(f"{name}: markers are unbalanced -- {START_MARKER} appears "
             f"{len(starts)}x, {END_MARKER} appears {len(ends)}x; exactly "
             "one region must exist")
        return None
    if starts[0] >= ends[0]:
        fail(f"{name}: start marker (line {starts[0]}) does not precede "
             f"end marker (line {ends[0]}) -- the region is out of order")
        return None
    return lines[starts[0]:ends[0] - 1], starts[0] + 1


def check_plan_body(text: str, name: str) -> None:
    """The pure check: extract the region, exempt the line-1 plan stamp,
    deny every other timestamp stamp.

    Reports via `_gate_common.fail()`/`ok()`; the failure message names
    the offending line and tells the author the region is renderer-owned
    and carries no timestamp beyond the line-1 plan stamp (issues #344
    and #544 acceptance criteria).
    """
    extracted = extract_region(text, name)
    if extracted is None:
        return
    body, first_lineno = extracted
    # The same conditional line-1 delete as strip_plan_stamp(): drop the
    # plan stamp when -- and only when -- line 1 is exactly that shape,
    # then scan what the Guide's equality test would actually see.
    scan, scan_lineno = body, first_lineno
    if scan and PLAN_STAMP_RE.fullmatch(scan[0]):
        scan, scan_lineno = scan[1:], scan_lineno + 1
    stamped = [(lineno, line)
               for lineno, line in enumerate(scan, scan_lineno)
               if STAMP_RE.match(line)]
    if stamped:
        for lineno, line in stamped:
            fail(f"{name}:{lineno}: `{line.strip()}` -- a timestamp stamp "
                 "the guide:plan-body region may not carry. This region is "
                 "RENDERER-OWNED: update_work_plan() compares "
                 "render_plan_body()'s output against the committed "
                 "region, and the only stamp it normalizes away is "
                 "`_Generated: <UTC instant> (snapshot; compare against "
                 "live labels)_` as the region's FIRST line "
                 "(strip_plan_stamp(), Loom #13909). This line is not "
                 "that -- another shape, or not line 1 -- so it survives "
                 "the normalization, makes every Guide tick see a diff "
                 "and defeats the no-op debounce (issues #5890/#5930/#344). "
                 "Delete the line -- the file-level snapshot note belongs "
                 "OUTSIDE the markers")
        return
    ok(f"{name}: plan-body region clean ({len(body)} renderer-owned "
       f"line(s); line-1 plan stamp: "
       f"{'present' if scan_lineno != first_lineno else 'absent'}; "
       "no other timestamp stamp)")


def run_gate(args: argparse.Namespace) -> int:
    path = Path(args.repo_root).resolve() / WORK_PLAN
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        fail(f"{WORK_PLAN} not found at {path} -- the Guide roadmap file "
             "is gone from the repo")
        return 1
    except UnicodeDecodeError as exc:
        fail(f"{WORK_PLAN} is not valid UTF-8: {exc}")
        return 1
    check_plan_body(text, str(WORK_PLAN))
    if FAILURES:
        print(f"gate: {len(FAILURES)} failure(s) -- see above")
        return 1
    return 0


def run_selftest(args: argparse.Namespace) -> int:
    del args  # no options; the matrix is fixture text + one committed read
    repo = REPO_ROOT
    case_results = []

    def check(name: str, expect_fail: bool, text: str) -> None:
        # reset() clears the shared tally in place -- rebinding FAILURES
        # here would detach it from the list fail() appends to
        # (_gate_common).
        reset()
        check_plan_body(text, "fx-work-plan")
        case_results.append((name, (len(FAILURES) > 0) == expect_fail))

    def wrap(body: str) -> str:
        return f"intro prose\n{START_MARKER}\n{body}{END_MARKER}\noutro\n"

    # The plan stamp the Guide's splice step writes as the region's first
    # line (plan_stamp_line(), Loom #13909): the exact shape
    # strip_plan_stamp() removes, and the only stamp line the gate accepts.
    stamp = ("_Generated: 2026-11-18T13:45:00Z (snapshot; compare against "
             "live labels)_\n")
    # Region markdown the renderer legitimately emits (a slice of the
    # committed shape): headings, bullets, emphasis -- none of it starts
    # with "Generated", so none of it may trip the deny-list.
    legit_body = ("## Very Important\n\n_None._\n\n## Important\n\n"
                  "- **#288**: docs: condense target-spec Basis cells\n")

    check("accepts a clean region", False, wrap(legit_body))
    check("accepts an empty region (markers only)", False,
          wrap(""))
    check("accepts the plan stamp as the region's first line (Guide splice "
          "shape)", False, wrap(stamp + legit_body))
    check("accepts a stamp-only region (the splice of an empty render)",
          False, wrap(stamp))
    check("rejects the plan stamp on a non-first region line", True,
          wrap(legit_body + stamp))
    check("rejects a second stamp under a valid line-1 stamp", True,
          wrap(stamp + stamp))
    check("rejects the plan stamp on line 2 behind a blank line 1", True,
          wrap("\n" + stamp))
    check("rejects a bare Generated: stamp (no underscores) inside the "
          "region", True, wrap("Generated: 2026-11-18T00:00:00Z\n"))
    check("rejects a bare Generated: stamp in the line-1 plan stamp shape",
          True, wrap(stamp[1:]))
    check("rejects an indented plan stamp on line 1", True,
          wrap("  " + stamp))
    check("rejects a line-1 stamp missing the (snapshot; compare against "
          "live labels)_ suffix", True,
          wrap("_Generated: 2026-11-18T13:45:00Z (snapshot)_\n"))
    check("rejects a line-1 stamp with trailing whitespace", True,
          wrap(stamp.rstrip("\n") + " \n"))
    check("accepts the identical stamp line outside the markers (prose is "
          "free)", False,
          f"intro {START_MARKER}\n{legit_body}{END_MARKER}\n"
          f"_Generated: 2026-11-18T13:45:00Z (snapshot)_\n")
    check("accepts renderer-legitimate markdown that merely contains the "
          "word Generated mid-line", False,
          wrap("- see Generated artifacts in evidence/\n"))
    check("rejects a missing start marker", True,
          f"intro\n{legit_body}{END_MARKER}\noutro\n")
    check("rejects a missing end marker", True,
          f"intro\n{START_MARKER}\n{legit_body}outro\n")
    check("rejects a file with no markers at all (region absent)", True,
          "intro\nno region here\noutro\n")
    check("rejects a doubled start marker (unbalanced)", True,
          f"intro\n{START_MARKER}\n{START_MARKER}\n{END_MARKER}\n")
    check("rejects an out-of-order region (end before start)", True,
          f"intro\n{END_MARKER}\n{legit_body}{START_MARKER}\noutro\n")
    check("accepts a CRLF file whose region is clean", False,
          wrap(legit_body).replace("\n", "\r\n"))
    check("accepts a CRLF file whose region carries a line-1 plan stamp",
          False, wrap(stamp + legit_body).replace("\n", "\r\n"))
    check("rejects a CRLF file whose region carries the stamp on a "
          "non-first line", True,
          wrap(legit_body + stamp).replace("\n", "\r\n"))

    # Committed-tree regression case (hermetic stdlib read): the checked-in
    # WORK_PLAN.md must pass the gate, so a stamp strip_plan_stamp() cannot
    # remove cannot land on main unnoticed.
    try:
        committed = (repo / WORK_PLAN).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        case_results.append((f"reading committed {WORK_PLAN} ({exc})", False))
    else:
        reset()
        check_plan_body(committed, str(WORK_PLAN))
        case_results.append((f"committed {WORK_PLAN} passes the gate",
                             not FAILURES))

    return report_cases(case_results)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="WORK_PLAN.md guide:plan-body gate: the region between "
        "the plan-body markers is renderer-owned (issue #344); fail on any "
        "line carrying a _Generated:/Generated: timestamp stamp other than "
        "the plan stamp as line 1 (issue #544), or on missing/unbalanced "
        "markers"
    )
    sub = parser.add_subparsers(dest="mode", required=True)

    p_gate = sub.add_parser(
        "gate", help="fail if the committed WORK_PLAN.md plan-body region "
        "carries a timestamp stamp anywhere but a first-line plan stamp, "
        "or broken markers"
    )
    p_gate.add_argument("--repo-root", default=str(REPO_ROOT))

    return dispatch(parser, sub, argv, run_gate, run_selftest)


if __name__ == "__main__":
    raise SystemExit(main())
