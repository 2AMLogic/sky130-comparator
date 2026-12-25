# Roadmap

A dynamic latched comparator (static preamplifier ahead of a StrongARM latch)
on SkyWater sky130, 1.8 V core devices, characterized standalone with open tools.

[`WORK_PLAN.md`](../WORK_PLAN.md) is the generated label-state view of the
tracker; the verdict of record is
[`manifests/t1-signoff-report.json`](../manifests/t1-signoff-report.json);
figures live in [`sim/characterization-report.md`](../sim/characterization-report.md).

## Where it stands

**Spec.** All five target-spec rows are ratified (Offset sigma,
Input-referred noise, Kickback: DR-002; Decision time: DR-005; Supply / power:
DR-015, at 100 MHz and 50 % evaluate duty, graded on the extracted netlist).
DR-007 (systematic decision offset row) and DR-008 (forward ladder bench) are
`proposed`.

## Later

- **Re-grade Supply / power if a distributed-resistance extraction is run.**
  First: does `klt extract --distributed-rc` on the supply nets raise the
  extracted figure? The stretch holds only on the extracted netlist, whose
  lower figure is the modelled wire resistance (DR-015 Consequences).
- **Larger-sample post-layout offset** [#154](https://github.com/2AMLogic/sky130-comparator/issues/154). First: which second
  corner, chosen from the refreshed #125 evidence, is worth N=200?
- **Dispose DR-007 and DR-008** (both `proposed`). First: does the systematic
  layout offset survive re-measurement on the 0.35 um layout?
- **Retire the direct-ngspice campaign path** if the pilots carry every mode.
  First: can `offset` (mismatch draws plus a negative control) and resumable
  `noise-tran` be requests without losing the append-only record contract?

## Not planned

- Relaxing a ratified bound to make a result pass (`CLAUDE.md`); a breach is
  recorded and, where it matters, re-opened by decision record, as DR-006 did.
- A 3.3 V variant: sky130 ships no complementary 3.3 V enhancement pair (see
  the Supply / power row basis in the README).
- Hand-launched campaigns on a shared dispatch host
  (`sim/comparator-decision/README.md`, "Dispatch decision").
