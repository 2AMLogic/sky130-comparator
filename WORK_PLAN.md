# Work Plan

Live roadmap generated from GitHub label state by the Loom Guide role.

<!-- guide:plan-body:start -->
_Generated: 2026-12-16T07:36:09Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

_None._

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#503**: Reconcile AC noise normalization and the clocked noise evidence used by DR-006
- **#504**: Establish the extracted offset gain calibration used to assess the 8 mV stretch
- **#571**: manifests: reconcile stale measured_area in integrator-view.json and layout/README.md against compose-report.json and gate bbox drift

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

_None._

## Proposed

Issues carrying `loom:curated`.

- **#3**: Track the gap to T1 sim-validated / bronze (klayout-tools design-evidence ladder) *(curated)* *(held)*
- **#154**: Measure larger-sample post-layout offset with resumable serial campaigns *(curated)* *(held)*
- **#229**: klt-pilot: the two regen bdiff dry-run artifacts name the wrong netlist *(curated)* *(held)*
- **#280**: Attestation envelopes still go stale via merge-order races: nothing requires a PR's base to be current before merge *(curated)* *(held)*
- **#503**: Reconcile AC noise normalization and the clocked noise evidence used by DR-006 *(curated)*
- **#504**: Establish the extracted offset gain calibration used to assess the 8 mV stretch *(curated)*
- **#509**: Decide DR-013 target basis and disposition of the three AC noise stretch failures *(curated)* *(held)*
- **#510**: Quantify input-referred reset and regenerative PMOS noise at the seven graded corners *(curated)* *(held)*
- **#571**: manifests: reconcile stale measured_area in integrator-view.json and layout/README.md against compose-report.json and gate bbox drift *(curated)*

## Proposed (Architect / Hermit)

- **#375**: Remove run.py compatibility re-exports in comparator-decision (test-only shim from #224) *(hermit)* *(held)*
- **#475**: Remove dead run_klt_yield() in sim/harness/evidence.py (#188 shipped T1 item 6 via klt-t1/yield/ without it) *(hermit)* *(held)*
- **#551**: Remove the three stale 'target-spec … (top-level README, DRAFT)' clauses #246 missed: both harness tb.json claims and the sim/pdk.json note *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 0 |
| Important | 0 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 7 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 0 |
| Curated | 9 |
| Architect / Hermit proposals | 3 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
