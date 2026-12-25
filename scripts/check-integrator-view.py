#!/usr/bin/env python3
"""CI gate for the rule-9 integrator view (issue #36).

    python3 scripts/check-integrator-view.py gate
    python3 scripts/check-integrator-view.py selftest

`gate` validates the committed manifests/integrator-view.json against this
tree so the view cannot rot silently: required keys must be present, every
non-null cited path must exist in-tree (a stale GDS/netlist/schematic path
FAILS here rather than pointing an integrator at a vanished file), and the
maturity rung must agree with the graded verdict of record
(manifests/t1-signoff-report.json) -- a view claiming "T1" while the
signoff report grades tier null, or vice versa, FAILS. The prose in
`maturity_rung_basis` is held to the same report: it must name the report's
path (so it can never cite a vanished record), and if it states an
`N/M T1 items met` figure, that figure FAILS unless it agrees with the
report's `t1_met_count`/`t1_item_count` (issue #50).

Honest nulls are first-class: a null `gds.path` or `measured_area.value_um2`
is accepted -- but ONLY with a "not yet produced" note beside it, so an
integrator reads a deliberate absence, never an accidentally-empty field.
Once a field carries a real value, the same gate holds it to the same
existence check (issue #36's edge case: "the validator must accept both
but never a stale path").

Once a GDS and a measured area are both published, the area is held to the
compose report its note cites (issue #571): `measured_area.value_um2` must
agree with the `bbox_um` span area of layout/compose-report.json within
0.1 um^2, and a note stating `<W> x <H> um` must agree with that span within
0.01 um. Both limits are inclusive. The report must have finite, positive
spans. An honest null in either field or an absent report skips the cross-check.

`selftest` exercises the validation logic against hermetic fixtures (no
network, no klt binary, no PDK) so the gate's own behavior is itself a
recorded, repeatable check -- including the negative controls that prove
the rot detector actually bites (sim/selftest.sh's stage-4 discipline: a
monitor that cannot fail grades nothing).

Stdlib only, no virtualenv required. The two-path (gate / selftest) shape
mirrors scripts/check-t1-signoff.py (issue #31), and the two share one copy
of the gate-output convention (`fail`/`ok`/`load_json`, issue #56) plus the
selftest tally and argv dispatch tails (`report_cases`/`dispatch`, issue
#69) by importing them from scripts/_gate_common.py, so they cannot drift.

Exit codes: 0 gate pass, 1 gate failure, 2 usage error.
"""

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
from decimal import Decimal, DecimalException, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _gate_common import (FAILURES, dispatch, fail, load_json,  # noqa: E402
                          ok, report_cases, reset)

REPO_DEFAULTS = {
    "view": "manifests/integrator-view.json",
    "signoff_report": "manifests/t1-signoff-report.json",
    "compose_report": "layout/compose-report.json",
}

AREA_TOL_UM2 = Decimal("0.1")
DIM_TOL_UM = Decimal("0.01")

# The `<W> x <H> um` figure measured_area.note states for the composed bbox.
BBOX_NUMBER = r"[+−-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+−-]?\d+)?"
BBOX_NOTE_RE = re.compile(
    rf"(?<![\w.+−-])({BBOX_NUMBER})\s*[x×]\s*({BBOX_NUMBER})\s*(?:um|µm)\b"
)

REQUIRED_KEYS = (
    "schema_version",
    "block",
    "top_cell",
    "ports",
    "netlist",
    "gds",
    "measured_area",
    "maturity_rung",
    "maturity_rung_basis",
    "provenance",
)

PORT_DIRECTIONS = ("input", "output", "inout", "power")

TIER_LADDER = ("T1", "T2", "T3", "T4")


def expected_rung(signoff_report: dict) -> str:
    """Map the graded verdict of record onto the view's rung vocabulary.

    The report's `tier` is null until every T1 item is met (issue #31's
    honest pre-T1 convention); the view says "pre-T1" for that state and
    the tier id itself once the grader awards one.
    """
    tier = signoff_report.get("tier")
    if tier is None:
        return "pre-T1"
    if tier in TIER_LADDER:
        return tier
    raise ValueError(
        f"signoff report carries an unrecognized tier {tier!r} -- expected "
        f"null or one of {TIER_LADDER}; regenerate the report"
    )


def decimal_number(value) -> Decimal:
    # Also accept floats supplied by callers of validate_view and selftest.
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return Decimal("NaN")


def composed_bbox_um(compose_report: dict):
    """(width, height) of the compose report's `bbox_um`, or None if unusable.

    The span, never a raw coordinate: the composed extent carries whatever
    offset the generator placed it at.
    """
    bbox = compose_report.get("bbox_um")
    if not isinstance(bbox, dict):
        return None
    try:
        vals = [bbox[k] for k in ("x0", "y0", "x1", "y1")]
    except KeyError:
        return None
    if any(isinstance(v, bool) or not isinstance(v, (int, float, Decimal)) for v in vals):
        return None
    coordinates = tuple(decimal_number(v) for v in vals)
    if not all(coordinate.is_finite() for coordinate in coordinates):
        return None
    x0, y0, x1, y1 = coordinates
    try:
        width, height = x1 - x0, y1 - y0
        if not all(math.isfinite(span) and span > 0 for span in (width, height)):
            return None
        if not math.isfinite(width * height):
            return None
    except DecimalException:
        return None
    return width, height


def within_tolerance(actual: Decimal, expected: Decimal, tolerance: Decimal) -> bool:
    return actual.is_finite() and expected - tolerance <= actual <= expected + tolerance


def check_path_in_tree(repo: Path, value, what: str) -> None:
    """A cited path must be null or exist in-tree; never dangling."""
    if value is None:
        return
    if not isinstance(value, str) or not value:
        fail(f"{what} must be null or a non-empty string, got {value!r}")
        return
    if not (repo / value).exists():
        fail(
            f"{what} cites '{value}' which does not exist in-tree -- a "
            "cited path must never dangle (fix the view, or restore the "
            "artifact)"
        )


def validate_view(
    view: dict, signoff_report: dict, repo: Path, what: str,
    compose_report_path: Path | None = None,
) -> None:
    """The gate proper. Records failures in FAILURES; returns nothing.

    The optional compose report path may be absolute or relative to repo.
    """
    # Rule 1: required keys present.
    for key in REQUIRED_KEYS:
        if key not in view:
            fail(f"{what} is missing required key '{key}'")

    # Rule 2: top cell names a source that exists in-tree.
    top = view.get("top_cell")
    if isinstance(top, dict):
        if not isinstance(top.get("name"), str) or not top["name"]:
            fail(f"{what} top_cell.name must be a non-empty string")
        check_path_in_tree(repo, top.get("source"), f"{what} top_cell.source")
    elif "top_cell" in view:
        fail(f"{what} top_cell must be a JSON object with 'name'/'source'")

    # Rule 3: port list is a non-empty list of named, directed, unique ports.
    ports = view.get("ports")
    if isinstance(ports, list):
        if not ports:
            fail(f"{what} ports list is empty -- the view exists to state the port set")
        seen = set()
        for p in ports:
            if not isinstance(p, dict):
                fail(f"{what} port entry is not an object: {p!r}")
                continue
            name = p.get("name")
            if not isinstance(name, str) or not name:
                fail(f"{what} port entry missing 'name': {p!r}")
            elif name in seen:
                fail(f"{what} duplicate port name {name!r}")
            else:
                seen.add(name)
            direction = p.get("direction")
            if direction not in PORT_DIRECTIONS:
                fail(
                    f"{what} port {name!r} direction must be one of "
                    f"{PORT_DIRECTIONS}, got {direction!r}"
                )
    elif "ports" in view:
        fail(f"{what} ports must be a JSON array")

    # Rule 4: netlist is mandatory today -- the committed artifact exists --
    # and everything cited must exist in-tree.
    netlist = view.get("netlist")
    if isinstance(netlist, dict):
        if not isinstance(netlist.get("path"), str) or not netlist["path"]:
            fail(
                f"{what} netlist.path must be a non-empty string (the "
                "committed netlist artifact exists -- an honest null here "
                "would hide it)"
            )
        else:
            check_path_in_tree(repo, netlist["path"], f"{what} netlist.path")
        if (
            not isinstance(netlist.get("regeneration_command"), str)
            or not netlist["regeneration_command"]
        ):
            fail(
                f"{what} netlist.regeneration_command must be a non-empty "
                "string (issue #36: publish the regeneration command)"
            )
    elif "netlist" in view:
        fail(f"{what} netlist must be a JSON object with 'path'")

    # Rule 5: honest nulls. gds and measured_area accept null (not yet
    # produced) ONLY with the note that says so; a non-null gds path must
    # exist in-tree; a non-null area must be a positive number.
    gds = view.get("gds")
    if isinstance(gds, dict):
        if gds.get("path") is None:
            if not (isinstance(gds.get("note"), str) and gds["note"]):
                fail(
                    f"{what} gds.path is null without a 'not yet produced' "
                    "note -- an integrator must read a deliberate absence, "
                    "not an accidentally-empty field"
                )
        else:
            check_path_in_tree(repo, gds.get("path"), f"{what} gds.path")
    elif "gds" in view:
        fail(f"{what} gds must be a JSON object with 'path'/'note'")

    area = view.get("measured_area")
    value = area.get("value_um2") if isinstance(area, dict) else None
    value_decimal = (
        decimal_number(value)
        if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)
        else None
    )
    area_ok = (
        value_decimal is not None and value_decimal.is_finite() and value_decimal > 0
    )
    if isinstance(area, dict):
        if value is None:
            if not (isinstance(area.get("note"), str) and area["note"]):
                fail(
                    f"{what} measured_area.value_um2 is null without a "
                    "'not yet produced' note"
                )
        elif not area_ok:
            fail(
                f"{what} measured_area.value_um2 must be null or a positive "
                f"number, got {value!r} -- never a placeholder"
            )
    elif "measured_area" in view:
        fail(f"{what} measured_area must be a JSON object with 'value_um2'/'note'")

    # Rule 5b (issue #571): a published GDS + area are held to the compose
    # report the note cites. Honest nulls, or an absent report, skip it.
    gds_path = gds.get("path") if isinstance(gds, dict) else None
    if (
        gds_path is not None
        and area_ok
        and compose_report_path is not None
        and (repo / compose_report_path).exists()
    ):
        report = load_json(repo / compose_report_path, "compose report",
                           parse_float=decimal_number)
        dims = composed_bbox_um(report)
        if dims is None:
            fail(
                f"{what} measured_area is held to the compose report "
                f"({compose_report_path}) but its bbox_um is missing or malformed -- "
                "regenerate the report"
            )
        else:
            width, height = dims
            bbox_area = width * height
            if not within_tolerance(value_decimal, bbox_area, AREA_TOL_UM2):
                fail(
                    f"{what} measured_area.value_um2 is {value} but "
                    f"the compose report ({compose_report_path}) bbox_um spans "
                    f"{width:.2f} x {height:.2f} um = {bbox_area:.4f} um^2 -- "
                    f"the published area must agree with the composed bbox "
                    f"within {AREA_TOL_UM2} um^2"
                )
            note = area.get("note")
            for m in BBOX_NOTE_RE.finditer(note if isinstance(note, str) else ""):
                note_w, note_h = (
                    decimal_number(number.replace("−", "-")) for number in m.groups()
                )
                if (
                    not within_tolerance(note_w, width, DIM_TOL_UM)
                    or not within_tolerance(note_h, height, DIM_TOL_UM)
                    or min(note_w, note_h) < 0
                ):
                    fail(
                        f"{what} measured_area.note states {m.group(0)!r} but "
                        f"the compose report ({compose_report_path}) bbox_um spans "
                        f"{width:.2f} x {height:.2f} um -- the published "
                        f"dimensions must agree with the composed bbox within "
                        f"{DIM_TOL_UM} um"
                    )

    # Rule 6: the rung agrees with the graded verdict of record.
    rung = view.get("maturity_rung")
    want = expected_rung(signoff_report)
    if rung != want:
        fail(
            f"{what} maturity_rung is {rung!r} but the signoff report "
            f"({REPO_DEFAULTS['signoff_report']}) grades {want!r} -- the "
            "view must agree with the graded verdict of record"
        )

    # Rule 8: the basis prose cannot contradict the report it names (#50).
    basis = view.get("maturity_rung_basis")
    if not isinstance(basis, str) or not basis:
        fail(f"{what} maturity_rung_basis must be a non-empty string")
    else:
        report_rel = REPO_DEFAULTS["signoff_report"]
        if report_rel not in basis:
            fail(
                f"{what} maturity_rung_basis must name '{report_rel}' -- "
                "the basis can never cite a report other than the one it "
                "is graded against"
            )
        else:
            check_path_in_tree(
                repo, report_rel, f"{what} maturity_rung_basis cited report"
            )
        m = re.search(r"(\d+)\s*/\s*(\d+)\s+T1 items met", basis)
        if m:
            got_met, got_count = int(m.group(1)), int(m.group(2))
            want_met = signoff_report.get("t1_met_count")
            want_count = signoff_report.get("t1_item_count")
            if (got_met, got_count) != (want_met, want_count):
                fail(
                    f"{what} maturity_rung_basis states "
                    f"{got_met}/{got_count} T1 items met but the signoff "
                    f"report ({report_rel}) carries "
                    f"t1_met_count={want_met!r}, t1_item_count={want_count!r} "
                    "-- the basis must not disagree with the record"
                )

    # Rule 7: provenance names its generated-from sources, in-tree.
    prov = view.get("provenance")
    if isinstance(prov, dict):
        sources = prov.get("generated_from")
        if not isinstance(sources, list) or not sources:
            fail(
                f"{what} provenance.generated_from must be a non-empty "
                "array of in-tree paths"
            )
        else:
            for src in sources:
                check_path_in_tree(repo, src, f"{what} provenance.generated_from entry")
    elif "provenance" in view:
        fail(f"{what} provenance must be a JSON object")


def run_gate(args: argparse.Namespace) -> int:
    repo = Path(args.repo_root).resolve()
    view_path = repo / args.view
    report_path = repo / args.signoff_report

    # Preserve the JSON decimals before computing spans or comparing limits.
    view = load_json(view_path, "view", parse_float=decimal_number)
    signoff_report = load_json(report_path, "signoff report")

    try:
        validate_view(
            view, signoff_report, repo, f"{view_path.name}",
            compose_report_path=Path(args.compose_report),
        )
    except ValueError as exc:
        fail(str(exc))
        return 1

    if FAILURES:
        print(f"gate: {len(FAILURES)} failure(s) -- see above")
        return 1
    ok(
        f"gate clean: {len(view.get('ports', []))} ports, rung "
        f"{view.get('maturity_rung')!r} agrees with the signoff report, "
        "all cited paths resolve"
    )
    return 0


def _fixture_view(
    block="fx-block",
    ports=None,
    netlist_path="fx.spice",
    gds_path=None,
    gds_note="not yet produced: fixture",
    area_value=None,
    area_note="not yet produced: fixture",
    rung="pre-T1",
    basis="manifests/t1-signoff-report.json: tier null, 0/11 T1 items met -- fixture",
    drop_key=None,
    provenance=None,
):
    view = {
        "schema_version": 1,
        "block": block,
        "kind": "analog",
        "top_cell": {"name": "fx", "source": "fx.sch"},
        "ports": ports
        if ports is not None
        else [
            {"name": "VDD", "direction": "power", "type": "supply"},
            {"name": "IN", "direction": "input", "type": "analog"},
            {"name": "OUT", "direction": "output", "type": "digital"},
        ],
        "netlist": {
            "path": netlist_path,
            "regeneration_command": "./fx/netlist.sh",
        },
        "gds": {"path": gds_path, "note": gds_note},
        "measured_area": {"value_um2": area_value, "note": area_note},
        "maturity_rung": rung,
        "maturity_rung_basis": basis,
        "provenance": provenance
        if provenance is not None
        else {
            "generated_from": ["fx.sch"],
            "refresh_rule": "fixture",
        },
    }
    if drop_key is not None:
        view.pop(drop_key, None)
    return view


def _fixture_report(tier=None):
    return {
        "tier": tier,
        "t1_item_count": 11,
        "t1_met_count": 11 if tier == "T1" else 0,
        "items": [],
    }


def _fixture_compose_report():
    """A compose report whose bbox sits at nonzero offsets: 10.00 x 13.00 um,
    130.00 um^2, so the cross-check must read the span, not a coordinate."""
    return {
        "schema_version": 1,
        "generator": "gen-compose",
        "bbox_um": {"x0": 3.5, "y0": 7.25, "x1": 13.5, "y1": 20.25},
        "ports": [],
        "blocks": [],
    }


def run_selftest(_args: argparse.Namespace) -> int:
    case_results = []

    with tempfile.TemporaryDirectory() as tmp:
        # A real tree holding the four files every fixture view cites, so
        # check_path_in_tree() runs against a real pathlib.Path: anything
        # else a view cites dangles, exactly as it would in the repo.
        tree_ok = Path(tmp)
        for rel in ("fx.sch", "fx.spice", "fx.gds",
                    "manifests/t1-signoff-report.json"):
            (tree_ok / rel).parent.mkdir(parents=True, exist_ok=True)
            (tree_ok / rel).touch()
        report_pre_t1 = _fixture_report(tier=None)
        compose_path = Path(REPO_DEFAULTS["compose_report"])
        (tree_ok / compose_path).parent.mkdir()

        def check(name, view, expect_fail=False, expect_substr=None, report=None,
                  compose_report=None, single_failure=False):
            # reset() clears the shared tally in place -- rebinding FAILURES
            # here would detach it from the list fail() appends to
            # (_gate_common). `report` defaults to the pre-T1 fixture;
            # `compose_report` defaults to None, an absent report.
            reset()
            if compose_report is None:
                (tree_ok / compose_path).unlink(missing_ok=True)
            else:
                (tree_ok / compose_path).write_text(
                    json.dumps(compose_report), encoding="utf-8"
                )
            validate_view(
                view, report_pre_t1 if report is None else report,
                tree_ok, "fx-view", compose_report_path=compose_path,
            )
            blob = "\n".join(FAILURES)
            passed = (len(FAILURES) > 0) == expect_fail
            if expect_substr is not None:
                passed = passed and expect_substr in blob
            if single_failure:
                # One drifted field must read as exactly one failure, so the
                # failure names the field that drifted (issue #571).
                passed = passed and len(FAILURES) == 1
            case_results.append((name, passed))

        # Positive: the honest pre-T1 shape -- nulls WITH notes, all paths real.
        check("clean pre-T1 view with honest nulls", _fixture_view())

        # Positive: post-layout shape -- real gds path + measured area accepted.
        # With no compose report in the fixture tree, this is also the
        # standing behavior when the report is absent: no cross-check.
        check("post-layout view with real gds and area",
              _fixture_view(gds_path="fx.gds", area_value=123.4))

        # Compose-report cross-check (issue #571). The fixture report sits at
        # nonzero offsets and spans 10.00 x 13.00 um = 130.00 um^2.
        compose_ok = _fixture_compose_report()
        bbox_note = ("composed bbox 10.00 x 13.00 um from the gen-compose "
                     "report (layout/compose-report.json), fixture")

        # Positive: published area and stated dimensions both agree.
        check("area and bbox note agree with compose report",
              _fixture_view(gds_path="fx.gds", area_value=130.0,
                            area_note=bbox_note),
              compose_report=compose_ok)

        # Positive: the 0.1 um^2 tolerance admits rounding, not drift.
        check("area within 0.1 um^2 of compose report passes",
              _fixture_view(gds_path="fx.gds", area_value=130.05,
                            area_note=bbox_note),
              compose_report=compose_ok)

        # Negative control: only the area drifts from the report.
        check("area drift against compose report fails",
              _fixture_view(gds_path="fx.gds", area_value=129.5,
                            area_note=bbox_note),
              expect_fail=True, single_failure=True,
              expect_substr=("measured_area.value_um2 is 129.5 but the compose "
                             "report (layout/compose-report.json) bbox_um spans "
                             "10.00 x 13.00 um = 130.0000 um^2"),
              compose_report=compose_ok)

        # Negative control: only the note dimensions drift from the report.
        check("bbox note dimension drift against compose report fails",
              _fixture_view(gds_path="fx.gds", area_value=130.0,
                            area_note=bbox_note.replace("10.00 x", "10.50 x")),
              expect_fail=True, single_failure=True,
              expect_substr=("measured_area.note states '10.50 x 13.00 um' but "
                             "the compose report (layout/compose-report.json) "
                             "bbox_um spans 10.00 x 13.00 um"),
              compose_report=compose_ok)

        # Negative control: a present report with no usable bbox_um vouches
        # for nothing -- the cross-check may not silently pass.
        check("malformed compose report bbox fails",
              _fixture_view(gds_path="fx.gds", area_value=130.0,
                            area_note=bbox_note),
              expect_fail=True, single_failure=True,
              expect_substr=("held to the compose report "
                             "(layout/compose-report.json) but its bbox_um is "
                             "missing or malformed"),
              compose_report={"schema_version": 1, "bbox_um": {"x0": 3.5}})

        # Positive: honest nulls keep their standing behavior with a report
        # present -- nothing is published, so nothing is cross-checked.
        check("honest nulls skip the compose-report cross-check",
              _fixture_view(), compose_report=compose_ok)

        # Positive: a note that states no `<W> x <H> um` leaves only the area
        # held to the report (the dimension check is conditional on the note).
        check("note stating no dimensions passes on area agreement",
              _fixture_view(gds_path="fx.gds", area_value=130.0,
                            area_note="from the gen-compose report, fixture"),
              compose_report=compose_ok)

        limit_bbox = {"x0": 3.5, "y0": 7.25, "x1": 4.5, "y1": 27.25}
        limit_report = {"bbox_um": limit_bbox}
        for area_value, expect_fail in (
            (20.1, False), (19.9, False), (20.100001, True), (19.899999, True),
        ):
            check(f"area tolerance at {area_value} um^2",
                  _fixture_view(gds_path="fx.gds", area_value=area_value,
                                area_note="1.00 x 20.00 um"),
                  expect_fail=expect_fail, single_failure=expect_fail,
                  expect_substr="measured_area.value_um2" if expect_fail else None,
                  compose_report=limit_report)

        for note, expect_fail in (
            ("1.01 x 20.01 um", False),
            ("0.99 x 19.99 um", False),
            ("1.010001 x 20.00 um", True),
            ("1.00 x 20.010001 um", True),
            ("-1.00 x 20.00 um", True),
            ("1.00 x -20.00 um", True),
            ("+1e0 × +2e1 µm", False),
            ("1.00 × −2e1 µm", True),
        ):
            diagnostic = f"measured_area.note states {note!r}"
            check(f"dimensions in {note!r}",
                  _fixture_view(gds_path="fx.gds", area_value=20.0, area_note=note),
                  expect_fail=expect_fail, single_failure=expect_fail,
                  expect_substr=diagnostic if expect_fail else None,
                  compose_report=limit_report)

        # These decimal offsets expose rounding in both the span and its area.
        offset_bbox = {**limit_bbox, "x0": 3.4, "x1": 4.6}
        for area_value, expect_fail in (
            (24.1, False), (23.9, False), (24.100001, True), (23.899999, True),
        ):
            check(f"area tolerance with decimal offsets at {area_value} um^2",
                  _fixture_view(gds_path="fx.gds", area_value=area_value,
                                area_note="1.20 x 20.00 um"),
                  expect_fail=expect_fail, single_failure=expect_fail,
                  expect_substr="measured_area.value_um2" if expect_fail else None,
                  compose_report={"bbox_um": offset_bbox})

        swapped_bbox = {"x0": 7.25, "y0": 3.4, "x1": 27.25, "y1": 4.6}
        for bbox, note, expect_fail in (
            (offset_bbox, "1.21 x 20.00 um", False),
            (offset_bbox, "1.19 x 20.00 um", False),
            (offset_bbox, "1.210001 x 20.00 um", True),
            (offset_bbox, "1.189999 x 20.00 um", True),
            (swapped_bbox, "20.00 x 1.21 um", False),
            (swapped_bbox, "20.00 x 1.210001 um", True),
        ):
            check(f"dimension tolerance with decimal offsets at {note!r}",
                  _fixture_view(gds_path="fx.gds", area_value=24.0, area_note=note),
                  expect_fail=expect_fail, single_failure=expect_fail,
                  expect_substr="measured_area.note" if expect_fail else None,
                  compose_report={"bbox_um": bbox})

        for name, bbox, area_value in (
            ("reversed", {"x0": 4.5, "y0": 27.25, "x1": 3.5, "y1": 7.25}, 20.0),
            ("zero-width", {**limit_bbox, "x1": 3.5}, 0.05),
            ("non-finite", {**limit_bbox, "x1": float("nan")}, 20.0),
        ):
            check(f"{name} compose bbox fails",
                  _fixture_view(gds_path="fx.gds", area_value=area_value,
                                area_note="from the gen-compose report, fixture"),
                  expect_fail=True, single_failure=True,
                  expect_substr="bbox_um is missing or malformed",
                  compose_report={"bbox_um": bbox})

        # Exercise loading through the CLI with an alternate report path.
        (tree_ok / REPO_DEFAULTS["signoff_report"]).write_text(
            json.dumps(report_pre_t1), encoding="utf-8"
        )
        (tree_ok / "alternate-compose.json").write_text("null", encoding="utf-8")
        (tree_ok / "alternate-bbox.json").write_text("{}", encoding="utf-8")
        for name, gds_path, area_value, report_file, expected_code, message in (
            ("both null", None, None, "alternate-compose.json", 0, "gate clean"),
            ("null GDS", None, 20.0, "alternate-compose.json", 0, "gate clean"),
            ("null area", "fx.gds", None, "alternate-compose.json", 0, "gate clean"),
            ("missing report", "fx.gds", 20.0, "missing.json", 0, "gate clean"),
            ("invalid report", "fx.gds", 20.0, "alternate-compose.json", 1,
             "compose report file is not a JSON object:"),
            ("invalid bbox", "fx.gds", 20.0, "alternate-bbox.json", 1,
             "compose report (alternate-bbox.json) but its bbox_um"),
        ):
            (tree_ok / "fx-view.json").write_text(
                json.dumps(_fixture_view(gds_path=gds_path, area_value=area_value)),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "gate",
                 "--repo-root", str(tree_ok), "--view", "fx-view.json",
                 "--compose-report", report_file],
                capture_output=True, text=True, check=False,
            )
            case_results.append((
                f"gate CLI with {name}",
                result.returncode == expected_code and message in result.stdout,
            ))

        # Positive: rung tracks a graded T1 report. Needs its own basis (trap 3,
        # issue #50): _fixture_report(tier="T1") carries t1_met_count=11, so the
        # default "0/11" basis text would now disagree with the report.
        check("rung agrees when report grades T1",
              _fixture_view(
                  rung="T1",
                  basis="manifests/t1-signoff-report.json: tier T1, 11/11 T1 "
                        "items met -- fixture",
              ),
              report=_fixture_report(tier="T1"))

        # Negative control 1 (issue #36): missing required key fails.
        check("missing required key fails",
              _fixture_view(drop_key="maturity_rung"), expect_fail=True,
              expect_substr="missing required key 'maturity_rung'")

        # Negative control 2 (issue #36): dangling cited path fails.
        check("dangling netlist path fails",
              _fixture_view(netlist_path="gone.spice"), expect_fail=True,
              expect_substr="netlist.path cites 'gone.spice' which does not exist")

        # Negative control 2b: a stale gds path fails the same way.
        check("stale gds path fails", _fixture_view(gds_path="gone.gds"),
              expect_fail=True,
              expect_substr="gds.path cites 'gone.gds' which does not exist")

        # Negative control 3 (issue #36): rung/report mismatch fails.
        check("rung disagrees with report fails", _fixture_view(rung="T1"),
              expect_fail=True,
              expect_substr="maturity_rung is 'T1' but the signoff report")

        # Negative control 4 (issue #50): a basis whose stated count disagrees
        # with the report's t1_met_count/t1_item_count fails.
        check("maturity_rung_basis count disagrees with report",
              _fixture_view(
                  basis="manifests/t1-signoff-report.json: 5/11 T1 items met "
                        "-- fixture"
              ),
              expect_fail=True,
              expect_substr=(
                  "maturity_rung_basis states 5/11 T1 items met but the signoff "
                  "report"
              ))

        # Negative control 5 (issue #50): an absent maturity_rung_basis fails on
        # the missing required key -- a check that no-ops when the field is
        # deleted is not a check.
        check("missing maturity_rung_basis fails",
              _fixture_view(drop_key="maturity_rung_basis"), expect_fail=True,
              expect_substr="missing required key 'maturity_rung_basis'")

        # Positive (issue #50): a count-free basis naming the report path
        # passes -- no duplicated fact, so nothing left to drift.
        check("count-free maturity_rung_basis naming the report passes",
              _fixture_view(
                  basis="manifests/t1-signoff-report.json: see the report for "
                        "per-item T1 status -- fixture"
              ))

        # Nulls are only honest WITH the note.
        check("null gds without note fails", _fixture_view(gds_note=""),
              expect_fail=True, expect_substr="gds.path is null without")

        check("null area without note fails", _fixture_view(area_note=""),
              expect_fail=True,
              expect_substr="measured_area.value_um2 is null without")

        # A placeholder area is never acceptable.
        check("placeholder area number fails",
              _fixture_view(area_value=-1.0, area_note="x"), expect_fail=True,
              expect_substr="measured_area.value_um2 must be null or a positive")

        # Port-list rot: duplicate and mis-directed entries fail.
        check("duplicate port name fails",
              _fixture_view(ports=[
                  {"name": "IN", "direction": "input"},
                  {"name": "IN", "direction": "output"},
              ]),
              expect_fail=True, expect_substr="duplicate port name 'IN'")

        check("invalid port direction fails",
              _fixture_view(ports=[{"name": "CLK", "direction": "clock"}]),
              expect_fail=True, expect_substr="direction must be one of")

        # Provenance rot: an empty generated_from fails.
        check("empty provenance sources fail",
              _fixture_view(provenance={"generated_from": []}), expect_fail=True,
              expect_substr="provenance.generated_from must be a non-empty")

        # An unrecognizable report tier is a hard error, not a silent pass.
        try:
            expected_rung({"tier": "T9"})
            case_results.append(("expected_rung rejects unknown tier", False))
        except ValueError:
            case_results.append(("expected_rung rejects unknown tier", True))

    return report_cases(case_results)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Rule-9 integrator-view CI gate for "
        "manifests/integrator-view.json (issue #36)"
    )
    sub = parser.add_subparsers(dest="mode", required=True)

    p_gate = sub.add_parser(
        "gate", help="validate the committed integrator view against this tree"
    )
    p_gate.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    p_gate.add_argument("--view", default=REPO_DEFAULTS["view"])
    p_gate.add_argument("--signoff-report", default=REPO_DEFAULTS["signoff_report"])
    p_gate.add_argument("--compose-report", default=REPO_DEFAULTS["compose_report"])

    return dispatch(parser, sub, argv, run_gate, run_selftest)


if __name__ == "__main__":
    raise SystemExit(main())
