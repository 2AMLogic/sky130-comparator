"""Freshness and calibration of the comparator's extracted T1 offset campaign."""

import json
import math
import sys
from pathlib import Path

from _gate_common import analog_citations, load_json, sha256_file

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim/comparator-decision"))
import offset  # noqa: E402

ROW_OFFSET_EXTRACTED = "offset_sigma_extracted"
MC_CORNERS = ["tt_mm", "ss_mm"]
MC_TEMP_C = 27
#: The extracted-DUT legs (issue #412): tt_mm plus the largest measured
#: post-layout cell of the N=16 evidence (ff_mm), not the schematic pair.
EXTRACTED_MC_CORNERS = ["tt_mm", "ff_mm"]
EXTRACTED_BODY = "offset-pickoff-extracted-body.spice"
EXTRACTED_CALIB_REPORT = "report-offset-extracted-calib.json"
# Divisor in the archived ff_mm nominal and 4x-control measurement cards.
# Those fleet reports are immutable. Recover their output mV before applying
# the interpolated ff calibration in --yield-step.
FF_ARCHIVED_GAIN = 32.367273
FF_CALIB_REPORT = "report-offset-extracted-calib-ff.json"
EXTRACTED_OFFSET_REPORTS = (
    EXTRACTED_CALIB_REPORT, FF_CALIB_REPORT,
    *(f"report-offset-extracted-{leg}-{corner}.json"
      for corner in EXTRACTED_MC_CORNERS for leg in ("mc", "ctl", "det")),
)
_ITEM6_LEGS = [*MC_CORNERS, *(f"extracted-{c}" for c in EXTRACTED_MC_CORNERS)]
ITEM6_REPORTS = {leg: f"yield/report-{leg}.json" for leg in _ITEM6_LEGS}
ITEM6_SAMPLES = {leg: f"yield/samples-{leg}.json" for leg in _ITEM6_LEGS}
# Keep the first ff_mm yield artifacts alongside their source reports.
ITEM6_REPORTS["extracted-ff_mm"] = "yield/report-extracted-ff_mm-calibrated.json"
ITEM6_SAMPLES["extracted-ff_mm"] = "yield/samples-extracted-ff_mm-calibrated.json"


def calib_points(report: dict) -> tuple[list[float], list[float]]:
    """(vindiff_mv, pkdiff_mv) pairs of a calibration report, refused unless
    they are exactly the configured sweep."""
    xs: list[float] = []
    ys: list[float] = []
    for corner in report.get("corners", []):
        params = (corner.get("params") or {})
        if "vind_diff_mv" not in params:
            continue
        for m in corner.get("measurements", []):
            if m.get("name") == "pkdiff_mv" and isinstance(m.get("value"), (int, float)):
                xs.append(float(params["vind_diff_mv"]))
                ys.append(float(m["value"]))
    expected = sorted(offset.VINDIFF_GAIN_CAL_MV)
    measured = sorted(xs)
    if measured != expected:
        raise SystemExit(
            "pkdiff_mv measurements do not match the configured sweep: "
            f"expected vind_diff_mv {expected}, found {measured}"
        )
    return xs, ys


def fit_slope_from_calib_report(report: dict, process: str = "tt") -> float:
    """Least-squares slope with a free intercept. The extracted DUT has a
    systematic offset, so a fit forced through zero overstates its gain and
    understates every input-referred sigma derived from it."""
    if Path(report["netlist"]["path"]).name != EXTRACTED_BODY:
        raise ValueError("calibration must use the extracted pick-off body")
    if report.get("status") != "pass" or any(
        c.get("process") != process or c.get("temperature_c") != MC_TEMP_C
        or c.get("status") != "pass" for c in report["corners"]
    ):
        raise ValueError(f"expected a passing extracted {process}/{MC_TEMP_C} C calibration")
    xs, ys = calib_points(report)
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = (sum((x - mx) * (y - my) for x, y in zip(xs, ys))
             / sum((x - mx) ** 2 for x in xs))
    if not math.isfinite(slope) or slope <= 0:
        raise ValueError(f"invalid extracted {process} pick-off gain: {slope}")
    return slope


def calibrate_ff_samples(doc: dict, calibration: Path) -> None:
    """Recover the archived output differences, then refer them to the ff input."""
    if not calibration.is_file():
        raise SystemExit(f"missing {calibration.name}: run the interpolated ff sweep first")
    gain = fit_slope_from_calib_report(json.loads(calibration.read_text()), "ff")
    measurement, = doc["measurements"]
    if measurement["name"] != "vos_ir_mv" or measurement["unit"] != "mV":
        raise ValueError("expected archived input-referred offset in mV")
    for population in (measurement, measurement["negative_control"]):
        population["samples"] = [v * FF_ARCHIVED_GAIN / gain for v in population["samples"]]
    doc["derivation"]["input_referral"] = {
        "formula": "sample_mV * archived_gain / ff_gain",
        "archived_gain": FF_ARCHIVED_GAIN,
        "ff_gain": gain,
        "fit": "least-squares slope with free intercept",
        "calibration": calibration.name,
        "calibration_sha256": sha256_file(calibration),
    }


def _check_extracted_offset_reports(t1_dir: Path) -> list[str]:
    """Bind each cited campaign's measured reports to the current staged body."""
    body = t1_dir / "bodies" / EXTRACTED_BODY
    if not body.is_file():
        return [f"missing: bodies/{EXTRACTED_BODY}"]
    expected = sha256_file(body).removeprefix("sha256:")
    problems = []
    for name in EXTRACTED_OFFSET_REPORTS:
        report = t1_dir / name
        if not report.is_file():
            problems.append(f"missing: {name}")
            continue
        try:
            environment = json.loads(report.read_text()).get("environment", {})
            measured = environment.get("netlist_sha256")
        except (json.JSONDecodeError, AttributeError) as error:
            problems.append(f"invalid {name}: {error}")
            continue
        if measured != expected:
            problems.append(
                f"stale extracted offset report: {name} measured {measured!r}, "
                f"bodies/{EXTRACTED_BODY} hashes to {expected}"
            )
    return problems


def _check_yield(root: Path, t1_dir: Path, entry: dict, corner: str) -> list[str]:
    rel = entry["file"]
    report = load_json(root / rel, "extracted offset yield")
    samples = t1_dir / ITEM6_SAMPLES[f"extracted-{corner}"]
    if report.get("samples") != str(samples.relative_to(root)):
        return [f"{rel} must cite the campaign samples for {corner}"]

    problems = []
    if entry.get("content_hash") != sha256_file(samples):
        problems.append(f"citation pin mismatch: {rel} must pin its campaign samples")
    doc = load_json(samples, "offset samples")
    for key, leg in (("nominal", "mc"), ("negative_control", "ctl")):
        measured = t1_dir / f"report-offset-extracted-{leg}-{corner}.json"
        source = doc.get("derivation", {}).get(key, {})
        if (not measured.is_file()
                or source.get("path") != str(measured.relative_to(root))
                or source.get("content_hash") != sha256_file(measured)):
            problems.append(f"stale {key} source for {samples.name}: expected {measured.name}")

    if corner == "ff_mm":
        expected = load_json(t1_dir / "yield/samples-extracted-ff_mm.json", "original ff_mm samples")
        calibrate_ff_samples(expected, t1_dir / FF_CALIB_REPORT)
        if doc != expected:
            problems.append("drifted: calibrated ff_mm samples or derivation")
    return problems


def check_offset_citations(root: Path, manifest: dict) -> list[str]:
    """Verify the measured body and sample derivation behind each extracted yield."""
    t1_dir = root / "sim/comparator-decision/klt-t1"
    yields = {t1_dir / ITEM6_REPORTS[f"extracted-{corner}"]: corner
              for corner in EXTRACTED_MC_CORNERS}
    problems = []
    cited_campaign = False
    for entry in analog_citations(manifest, "6"):
        rel = entry.get("file")
        path = root / rel if isinstance(rel, str) else None
        if path == t1_dir / "yield/report-extracted-ff_mm.json":
            problems.append("uncalibrated ff_mm yield citation (archived tt gain)")
        corner = yields.get(path)
        if corner is None and ROW_OFFSET_EXTRACTED not in (entry.get("rows") or []):
            continue
        cited_campaign = True
        if corner is None:
            problems.append(f"unexpected extracted offset yield citation: {rel}")
            continue
        try:
            problems.extend(_check_yield(root, t1_dir, entry, corner))
        except (AttributeError, KeyError, OSError, TypeError, ValueError, SystemExit) as error:
            problems.append(f"invalid extracted offset citation {rel}: {error}")
    if cited_campaign:
        problems.extend(_check_extracted_offset_reports(t1_dir))
    return problems
