# Work Plan

Live roadmap generated from GitHub label state by the Loom Guide role.

<!-- guide:plan-body:start -->
_Generated: 2026-12-28T21:04:32Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#507**: fix: reconcile AC noise drive, TRNOISE pair scaling, and DR-013 proposal *(held: champion merge-risk hold)*
- **#517**: feat(sim): read the extracted offset records at the zero-overdrive gain; propose DR-014 *(held: champion ratification hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#508**: Bound reset and regenerative noise and verify clocked decision variance across PVT *(held)*
- **#510**: Quantify input-referred reset and regenerative PMOS noise at the seven graded corners *(held)*
- **#511**: Repeat the extracted fs/125 °C decision-transition cross-check with ≥64 seeds per sign and overdrive *(held)*
- **#596**: Commit per-draw transient-noise samples and correct the item 6 gap that waits on a closed upstream issue *(held)*
- **#603**: Run the extracted-offset and characterization campaigns on shared Spot for the 0.10.10 layout *(held)*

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
- **#594**: Bump the klt pin from 0.8.0 to a 0.10.x release and regenerate the layout and signoff evidence

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#602**: Bump klt to 0.10.10 / klayout 0.30.14, refit the floorplan and re-qualify the post-layout power and PEX evidence (#594) *(held)*

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

- **#507**: fix: reconcile AC noise drive, TRNOISE pair scaling, and DR-013 proposal *(held: champion merge-risk hold)*
- **#517**: feat(sim): read the extracted offset records at the zero-overdrive gain; propose DR-014 — closes #504 *(held: champion ratification hold)*

## Proposed

Issues carrying `loom:curated`.

- **#3**: Track the gap to T1 sim-validated / bronze (klayout-tools design-evidence ladder) *(curated)* *(held)*
- **#280**: Attestation envelopes still go stale via merge-order races: nothing requires a PR's base to be current before merge *(curated)* *(held)*
- **#503**: Reconcile AC noise normalization and the clocked noise evidence used by DR-006 *(curated)*
- **#504**: Establish the extracted offset gain calibration used to assess the 8 mV stretch *(curated)*
- **#509**: Decide DR-013 target basis and disposition of the three AC noise stretch failures *(curated)* *(held)*
- **#510**: Quantify input-referred reset and regenerative PMOS noise at the seven graded corners *(curated)* *(held)*
- **#594**: Bump the klt pin from 0.8.0 to a 0.10.x release and regenerate the layout and signoff evidence *(curated)*
- **#595**: Re-extract the supply nets with a resistance network and re-measure post-layout power *(curated)* *(held)*
- **#596**: Commit per-draw transient-noise samples and correct the item 6 gap that waits on a closed upstream issue *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#375**: Remove run.py compatibility re-exports in comparator-decision (test-only shim from #224) *(hermit)* *(held)*
- **#475**: Remove dead run_klt_yield() in sim/harness/evidence.py (#188 shipped T1 item 6 via klt-t1/yield/ without it) *(hermit)* *(held)*
- **#551**: Remove the three stale 'target-spec … (top-level README, DRAFT)' clauses #246 missed: both harness tb.json claims and the sim/pdk.json note *(hermit)* *(held)*
- **#609**: Share the four TRNOISE source lines across pick-off and decision decks *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 2 |
| Very important | 0 |
| Important | 5 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 3 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 2 |
| Curated | 9 |
| Architect / Hermit proposals | 4 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
