# Work Plan

Live roadmap generated from GitHub label state by the Loom Guide role.

<!-- guide:plan-body:start -->
_Generated: 2026-12-02T20:17:57Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#288**: docs: condense target-spec Basis cells to method + links; file DR-009 *(held: champion ratification hold)*
- **#378**: docs: flip DR-011 to ratified via two-key PR ratification *(held: champion ratification hold)*
- **#461**: docs: state the matching-emphasis Status allowance in DR-011, sim/README and the gate docstring *(held: champion ratification hold)*
- **#470**: docs: record DR-010 ratification in the status field used by signoff *(held: champion ratification hold)*
- **#471**: chore(loom): resync installed Loom to v0.20.70 *(held: champion merge-risk hold)*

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

- **#253**: Condense README target-spec table Basis cells: ~35 KB of campaign history duplicated across DRs and records
- **#303**: Pilot notes live in protected sim/*/records/ but have no Record ID, so documentary errors in them are uncorrectable
- **#380**: DR-011 does not document the Status-token emphasis allowance the gate implements
- **#455**: Condense sim/comparator-decision/README.md: ~1,000 lines (~65 KB) of superseded campaign diary and buried CLI docs

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#477**: docs(sim): move noise-tran, offset, power docs under Sub-commands

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#288**: docs: condense target-spec Basis cells to method + links; file DR-009 — closes #253 *(held: champion ratification hold)*
- **#378**: docs: flip DR-011 to ratified via two-key PR ratification *(held: champion ratification hold)*
- **#461**: docs: state the matching-emphasis Status allowance in DR-011, sim/README and the gate docstring — closes #380 *(held: champion ratification hold)*
- **#470**: docs: record DR-010 ratification in the status field used by signoff — closes #303 *(held: champion ratification hold)*
- **#471**: chore(loom): resync installed Loom to v0.20.70 *(held: champion merge-risk hold)*

## Proposed

Issues carrying `loom:curated`.

- **#3**: Track the gap to T1 sim-validated / bronze (klayout-tools design-evidence ladder) *(curated)* *(held)*
- **#146**: Auditor Capability Request: worker toolchain ngspice-46 / xschem 3.4.7 to match sim/toolchain.json *(curated)* *(held)*
- **#154**: Measure larger-sample post-layout offset with resumable serial campaigns *(curated)* *(held)*
- **#229**: klt-pilot: the two regen bdiff dry-run artifacts name the wrong netlist *(curated)* *(held)*
- **#280**: Attestation envelopes still go stale via merge-order races: nothing requires a PR's base to be current before merge *(curated)* *(held)*
- **#303**: Pilot notes live in protected sim/*/records/ but have no Record ID, so documentary errors in them are uncorrectable *(curated)*
- **#380**: DR-011 does not document the Status-token emphasis allowance the gate implements *(curated)*
- **#412**: Run N=200 extracted-DUT offset campaigns on the #127 route (tt_mm/27C + second anchor) *(curated)* *(held)*
- **#455**: Condense sim/comparator-decision/README.md: ~1,000 lines (~65 KB) of superseded campaign diary and buried CLI docs *(curated)*

## Proposed (Architect / Hermit)

- **#253**: Condense README target-spec table Basis cells: ~35 KB of campaign history duplicated across DRs and records *(hermit)*
- **#375**: Remove run.py compatibility re-exports in comparator-decision (test-only shim from #224) *(hermit)* *(held)*
- **#432**: Remove or correct the generic Monte Carlo runner (only mc-smoke uses it; docstring contradicts spec) *(hermit)* *(held)*
- **#475**: Remove dead run_klt_yield() in sim/harness/evidence.py (#188 shipped T1 item 6 via klt-t1/yield/ without it) *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 5 |
| Very important | 0 |
| Important | 0 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 4 |
| Held, no other bucket | 4 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 5 |
| Curated | 9 |
| Architect / Hermit proposals | 4 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
