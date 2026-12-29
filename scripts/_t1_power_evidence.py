"""Check the DR-015 power evidence cited by the comparator's T1 manifest."""

import hashlib
import math
import re
import sys
from itertools import groupby
from pathlib import Path

from _gate_common import analog_citations, load_json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim/comparator-decision"))
import _shared  # noqa: E402
import power  # noqa: E402

ROW_POWER = "power"
POWER_BODY = "power-body-extracted.spice"
POWER_RECORDS_REL = "sim/comparator-decision/records"
# Extracted, 1.98 V references from DR-015's evidence table. Subsequent
# experiments can use the same corner and supply with a different stimulus.
POWER_RECORD_IDS = {
    ("tt", 27): "20261226-051454-9ed3d26",
    ("ss", -40): "20261226-051458-9ed3d26",
    ("ff", 125): "20261226-051502-9ed3d26",
    ("sf", -40): "20261226-051506-9ed3d26",
    ("sf", 125): "20261226-051510-9ed3d26",
    ("fs", -40): "20261226-051514-9ed3d26",
    ("fs", 125): "20261226-051518-9ed3d26",
}


def _power_measurement_row(lines: list[str]) -> dict[str, str]:
    """Select the single-point power table among the record's Markdown tables."""
    required = {"Corner", "Temp", "Supply", "P_avg (uW)", "Result"}
    points = []
    for is_table, block in groupby(lines, key=lambda line: line.startswith("|")):
        if not is_table:
            continue
        rows = ([cell.strip() for cell in line.strip("|").split("|")] for line in block)
        header = next(rows)
        if not required.issubset(header):
            continue
        body = list(rows)
        if len(body) != 2:
            raise ValueError("expected one power measurement row")
        divider, values = body
        columns = len(header)
        if len(set(header)) != columns or len(divider) != columns or len(values) != columns:
            raise ValueError("malformed power measurement table")
        if not all(re.fullmatch(r":?-+:?", cell) for cell in divider):
            raise ValueError("malformed power measurement table")
        points.append(dict(zip(header, values)))
    if len(points) != 1:
        raise ValueError("expected one power measurement row")
    return points[0]


def power_record_uw(path: Path, corner: str, temp_c: float, dut_hash: str) -> float:
    """Read the passing point from a single-point DR-015 campaign record."""
    lines = path.read_text().splitlines()
    if f"- DUT netlist sha256: `{dut_hash}`" not in lines:
        raise ValueError("record measured a different DUT netlist")
    if "- **Overall**: PASS (1/1 corners pass all self-checks)" not in lines:
        raise ValueError("record self-checks did not pass")
    row = _power_measurement_row(lines)
    if (row.get("Corner"), row.get("Temp"), row.get("Supply")) != (
        corner, f"{temp_c:.1f}C", f"{power.POWER_VDD_MAX:g}V",
    ):
        raise ValueError("measurement row has the wrong corner, temperature or supply")
    if row.get("Result") != "OK":
        raise ValueError(f"point self-checks did not pass ({row.get('Result')})")
    uw = float(row.get("P_avg (uW)", "nan"))
    if not math.isfinite(uw) or uw <= 0:
        raise ValueError("average power must be finite and positive")
    return uw


def _check_power_corners(root: Path, rel: str, report: dict, dut_hash: str) -> list[str]:
    problems: list[str] = []
    seen = {(c["process"], float(c["temperature_c"])) for c in report["corners"]}
    if seen != set(_shared.GRADED_CORNERS) or len(report["corners"]) != len(seen):
        problems.append(f"{rel} covers {sorted(seen)}, not the seven graded corners")
    for corner in report["corners"]:
        point = (corner["process"], float(corner["temperature_c"]))
        where = f"{rel} {corner['corner_id']}"
        value = next((m["value"] for m in corner["measurements"]
                      if m["name"] == ROW_POWER), None)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            problems.append(f"{where}: no finite {ROW_POWER} value")
            continue
        record_id = POWER_RECORD_IDS.get(point)
        record = root / POWER_RECORDS_REL / f"{record_id}.md"
        if record_id is None or not record.is_file():
            problems.append(f"{where}: no extracted power record at {point[0]}/{point[1]:.1f}C")
            continue
        try:
            recorded = power_record_uw(record, *point, dut_hash)
        except ValueError as exc:
            problems.append(f"{where}: record {record_id}: {exc}")
            continue
        if abs(value / recorded - 1) > power.POWER_CONV_TOL:
            problems.append(
                f"{where}: {value:g} uW disagrees with record {record.stem} ({recorded} uW)")
    return problems


def check_power_citations(root: Path, manifest: dict) -> list[str]:
    """Bind each graded power report to the staged body and the seven campaign records."""
    citations = [entry for entry in analog_citations(manifest, "5")
                 if ROW_POWER in (entry.get("rows") or [])]
    if not citations:
        spec_rows = manifest.get("spec_rows", {})
        rows = spec_rows.get("5.analog", spec_rows.get("5", []))
        required = any(row.get("id") == ROW_POWER and not row.get("gap") for row in rows)
        return ["missing item-5 power citation"] if required else []

    body = root / "sim/comparator-decision/klt-t1/bodies" / POWER_BODY
    dut = root / "layout/comparator.pex.spice"
    for artifact in (body, dut):
        if not artifact.is_file():
            return [f"missing: {artifact.relative_to(root)}"]
    body_hash = hashlib.sha256(body.read_bytes()).hexdigest()
    dut_hash = hashlib.sha256(dut.read_bytes()).hexdigest()
    problems = []
    for entry in citations:
        rel = entry.get("file")
        if not rel:
            problems.append("item-5 power citation must name its measured report")
            continue
        try:
            report = load_json(root / rel, "power report")
            measured = report.get("environment", {}).get("netlist_sha256")
            provenance = report.get("provenance", {}).get("input", {}).get("content_hash")
            if measured != body_hash or provenance != f"sha256:{body_hash}":
                problems.append(f"stale power report: {rel} measured {measured!r} "
                                f"(provenance {provenance!r}), {POWER_BODY} hashes to {body_hash}")
            if entry.get("content_hash") != provenance or not provenance:
                problems.append(f"citation pin mismatch: {rel} must pin its measured power input")
            problems.extend(_check_power_corners(root, rel, report, dut_hash))
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
            problems.append(f"invalid power report {rel}: {error}")
    return problems
