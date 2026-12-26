# Block manifests — the graded T1 verdict of record

Issue #31 replaced this repo's hand-maintained gap-to-T1 checkbox list
(tracker issue #3) with a `klt signoff` block manifest: the block's T1
state is **graded** by the `klt` grader on demand, not hand-read from
prose that goes stale the moment the checklist, the evidence, or both
move.

## Files

| File | What it is |
| --- | --- |
| `sky130-comparator.json` | The block manifest — `block` (the fleet roll-up's identity for this repo), `kind`, and per-T1-item evidence citations. Grader contract: `klayout-tools` `docs/cli/signoff.md` → "Tier-verdict report". |
| `design-evidence-tiers.md` | **Vendored copy** of `2AMLogic/klayout-tools`'s checklist doc, pinned at klayout-tools commit `31a3e3c` (byte-for-byte: SHA-256 `c7a1e7e10627fae396007e0ff951734f37d95028b8f49f2e21e802e9f552f318`, MIT-licensed). It was introduced because klt 0.5.0 shipped a pre-item-11 checklist (10 items) while the doc had already grown an eleventh item — "Power delivery (structural)" — on 2026-09-17 (klayout-tools #2025), refined through #31a3e3c (2026-09-21). **The pinned klt now ships all 11 itself** (0.6.0 reports `build_t1_item_count: 11`), so the vendored copy's job is no longer "restore a missing row" but "pin the checklist revision": `--tiers-doc` keeps the record graded against one fixed, hash-recorded doc (`source_doc_content_hash`) rather than whatever revision the installed klt happens to carry. |
| `t1-signoff-report.json` | The committed **evidence record**: byte-for-byte `klt signoff --manifest` JSON output as of the pinned klt version below. This is the single row-per-item verdict (`met`/`unmet` plus per-item `reason`) the tracker (issue #3) points at. |
| `integrator-view.json` | The **rule-9 integrator view** (issue #36): what a full-chip integrator takes, as structured data at a fixed path — top cell, port list, netlist path (with its regeneration command), GDS path, measured area, maturity rung, provenance. Honest nulls: where an artifact does not exist yet, its field carries a `"not yet produced"` note instead of a fabricated value — the gate accepts a null `gds` or `measured_area` only with that note, and holds a non-null one to the same existence check (`scripts/check-integrator-view.py` rule 5); the file itself is the record of which fields are null today. The maturity rung always agrees with `t1-signoff-report.json`'s graded verdict. Consumers and their requirement rows live in [`spec/consumers.md`](../spec/consumers.md); this file is the data half of that record. |
| `append-only-waivers.json` | The **append-only waiver manifest** (issue #326, [DR-011](../spec/decision-records/DR-011-append-only-waiver-manifest.md)): the standing, reviewable list of every exception to the rule that committed `sim/` evidence is append-only ([`sim/README.md`](../sim/README.md) → "Append-only rule"). Each entry is `{"decision_record", "paths", "base_sha"}` naming exact protected paths (no globs), and it waives a *removal* only if the cited record, **as read at the comparison base**, has a `Status` beginning `ratified`, contains the path as a literal string, and the path's blob at the base equals its blob at `base_sha`; a modification or type change is never waivable. `scripts/check-sim-append-only.py` validates the manifest on every run, so a malformed one fails the gate even when no protected path changed (issue #349); an absent or empty manifest waives nothing. |

## The current verdict, honestly

**T1 is not awarded and no catalog tier is claimed. One row is open:
item 6 "Statistical claims carry Monte Carlo evidence", `unmet` with
`reason: partial_coverage` over declared gaps. Every other T1 item is
`met`: item 1 "Design sources", item 2 "Layout", item 3 "DRC clean", item
4 "LVS clean", item 5 "Full corner verification vs a ratified spec" (since
DR-015; see below), item 7 "Post-layout verification" (cited from
`layout/pex-report.json`, a
`klt pex --measure-command` envelope over the current `layout/comparator.gds`
— #187; see the item 7 section below), item
8 "Characterization report", item 9 "Testbenches shipped", item 10
"Repo hygiene" and item 11 "Power delivery (structural)".**

Items 5 and 6 moved off `no_evidence` in #188: both carry real `klt`
envelopes over the ratified rows — four `klt sim` reports across the seven
graded PVT corners for item 5, four `klt yield` reports over N=200
offset campaigns (schematic and extracted DUT) for item 6 — with the manifest's `spec_rows` declaring each
item's row set, every row either covered by a **derived** citation (the
envelope's own `spec_row`-tagged, limits-bearing measurements) or a declared
gap naming the issue that would close it. Item 5 stayed `unmet` over its
`power` gap until DR-015 (2026-12-13) ratified the row; its `klt sim` power
report now covers the row and the item grades `met`. Item 6 stays `unmet`
because a declared gap blocks the tier by design (operator ruling on
klayout-tools #5858: a gap is pending work, never coverage). See
[`sim/comparator-decision/klt-t1/README.md`](../sim/comparator-decision/klt-t1/README.md)
for the row map, the extracted `tt_mm` and `ff_mm` results, and every stated
convention difference
(the item-5 decision-time measurement's 50 ps trigger convention; the
interpolated pick-off behind item 6's 64.052698 V/V gain; the item-5 power
card's retained-period window), and the gap
rationale under its `gaps/` directory. Item 6's **`offset_sigma_extracted`**
row needs the new extracted body measured on the shared fleet
([#594](https://github.com/2AMLogic/sky130-comparator/issues/594)).
The **`noise_ir_tran`** gap is waiting on
[klayout-tools#7762](https://github.com/2AMLogic/klayout-tools/issues/7762).
The transient-noise MC has no `klt sim` expression and its per-draw values
are not committed, so no `klt yield` report can be derived without inventing
numbers.

The count of record is the report's own `t1_met_count`/`t1_item_count`; this
file states the per-item verdicts but deliberately does not restate the tally
as a figure, for the same reason `manifests/integrator-view.json`'s
`maturity_rung_basis` carries none (issue #50) — a hard-coded count here has no
gate behind it, and the one that used to be here drifted (issue #222).

**Item 2, "Layout"** (issue #186) is cited from `evidence/item2.json`, a
`"kind": "generic"` envelope with `"t1_item": 2` that pins
`layout/comparator.gds` by path and content hash, so the row is `met` only
while the GDS still re-hashes to the manifest's pinned value (verified: it is
`stale_evidence` after a one-byte edit). It also carries a
`provenance.regeneration` claim that `python3 layout/gen_comparator.py`
reproduces those bytes; klt does not run the generator, so CI does
(`gen_comparator.py --check`, `layout-device-count` job). Regenerate the
envelope with `python3 scripts/layout-envelope.py --write`. **What it does not
bind:** the generator and request documents. The docs describe a
`provenance.input.paths` set binding (klayout-tools#3044), but the pinned
klt renders it `unanchored_evidence` — the committed envelope, produced at the
current pin, still carries a single `provenance.input.path` — so it binds the
GDS alone
and edits to `gen_comparator.py` surface through the CI regeneration check,
not through the grade. Like item 8's, the `pass` is a claimant assertion; the
tool-checked layout evidence is items 3, 4 and 11.

**Item 10, "Repo hygiene"** (issue #189) is cited from `evidence/item10.json`,
the envelope `klt signoff --attest 10 --inventory attest/item10.json -o
evidence/item10.json` produces (klt 0.10.10). The manifest cites it
with the inventory's hash (`sha256:0a3c842f…`), and CI re-runs the same command
with `--check evidence/item10.json`, which exits 3 (`drifted`) when an
inventoried file or gate changes. The envelope hashes `README.md`, `LICENSE`,
`spec/README.md` and `.github/workflows/t1-signoff.yml`, so **re-attest in the
same change that edits any of them**. Negative control (scratch copy, one
byte appended to `LICENSE`): `--check` went `match` (exit 0) to `drifted`
(exit 3).

**Items 1 and 9 — attested** (issues #186, #189). Item 1, "Design sources",
is cited from `evidence/item1.json`, the envelope `klt signoff --attest 1
--inventory attest/item1.json -o evidence/item1.json` produces (4/4 checks,
klt 0.10.10); item 9, "Testbenches shipped", from `evidence/item9.json`, produced
the same way with `--attest 9 --inventory attest/item9.json` (33/33 checks,
klt 0.10.10). The manifest cites each with its inventory's hash
(`sha256:5802a001…` and `sha256:c1ded433…`), and CI re-runs both commands with
`--check`, which exits 3 (`drifted`) when an inventoried file changes. Item 1's
envelope hashes `design/comparator.sch`, `design/netlist.sh` and
`sim/comparator-decision/testbench/comparator_core.spice`; item 9's hashes 30
`sim/**` paths — so **re-attest in the same change that edits any of them**.

Unlike item 10's, these two envelopes are not pure file hashing: item 1 carries
a `command` freshness check (`bash design/netlist.sh --check`, which re-netlists
through xschem), and item 9 a `cold_start` command check (`bash
sim/selftest.sh --quick`) plus `pin` checks over `sim/pdk.json` /
`sim/toolchain.json`. Both were produced on a matching host and every such
check **passed** — item 9's two `pin` checks record `pins.pdk` (sky130A) and
`pins.tools` (ngspice 46, xschem 3.4.7, klayout 0.30.14, with the klt version
at `pins.tools.klt` = `0.10.10`; there is no top-level `tools` key), and both
command checks exited 0. That is why CI re-checks them in the jobs carrying
those tools (item 9 inside `harness-selftest`'s `sim/selftest.sh
--require-pdk` run, item 1 in `item1-netlist-check`, which needs xschem) while item 10's PDK-free re-check runs in the signoff job. The worker-toolchain gap
(#146, open) therefore constrains **where** these two can be re-checked, not
whether the rows are `met`; the toolchain pin is not relaxed to make a check
pass. A re-pin of `attest/item9.json`'s `pins.tools` shows up as `--check`
drift.

**Item 3, "DRC clean"** (issue #46), cited from
`layout/drc-report.json` — a committed `klt drc` envelope over
`layout/comparator.gds`, `status: "clean"`, 0 violations, deck identified by
content hash, with the cited input hash pinned in the manifest so a
regenerated GDS renders the row `unmet` (stale) rather than grading a
superseded run. Item 3's coverage disclosure is **claimant-enforced, not
graded** (`design-evidence-tiers.md` item 3): the
`layers_in_stream_without_rules` / `rules_skipped` / `deck_scope` fields that
qualify that "clean" are quoted in full in
[`layout/README.md`](../layout/README.md) → "DRC signoff, and the coverage
gaps behind 'clean'". A `met` row here is **not** evidence that they were
disclosed — read them against the claim.

**Item 8, "Characterization report"** (issue #86), is cited from
[`sim/characterization-report.md`](../sim/characterization-report.md) through a
`"kind": "generic"` evidence envelope. **What that `met` row does and does not
establish has its own section below** — read it before citing the row; this is
the one T1 item whose verdict is a claimant assertion rather than a tool's.

**Item 4 ("LVS clean")** (issue #49 withheld it; issue #123 cites it). `klt lvs`
is run over `layout/comparator.gds` against the item-1 netlist
(`sim/comparator-decision/testbench/comparator_core.spice`, what
`design/netlist.sh` writes out of `design/comparator.sch`, hand-edited
nowhere); the envelope is committed at
[`layout/lvs-report.json`](../layout/lvs-report.json) and reports
`engine: "klayout"` (0.30.14), `status: "match"`, 0 errors, 16/16 devices and
12/12 nets paired, `power_connectivity.status: "unchecked"`. The citation was
withheld while the three poly resistors were drawn at 0.42 µm against the
schematic's `res_high_po_0p35` (0.35 µm) and the match held only at klt's
default parameter scope, which compares no resistor geometry. The published
klt 0.7.0 carries the upstream width-floor fix (klayout-tools#2436), the
resistors are now drawn at 0.35 µm, and the request forces resistor `L`/`W`
into the compare. `layout/lvs-coverage-probe.json` shows a width or length
disagreement is reported as a `device.property` mismatch under the committed
request while the default scope misses even a 10× width error — so a
default-scope match alone is not what is cited. Standing disclosures: resistor
`R` (value) is excluded, so only drawn L/W are verified; the verdict is one
engine's (KLayout), not a cross-check. Full reasoning in
[`layout/README.md`](../layout/README.md) → "Why item 4 is cited".

**Item 7 ("Post-layout verification") spent this repo's first year as the row
whose blocker was the grader's own input contract, not a defect in the
evidence** (issue #57). Post-layout re-simulation has run throughout:
`layout/extract-parasitics.json` and
`layout/comparator.extract.spice` are a committed `klt extract --parasitics`
envelope and netlist over `layout/comparator.gds`, and the append-only
records under `sim/comparator-decision/records/` re-measure the spec rows
against it with the schematic-vs-extracted delta stated per row
(`sim/comparator-decision/README.md` → "Post-layout records").

Item 7 is *kind-restricted*: for an `analog` partition `klt signoff` accepts
**only** a `klt pex` envelope, and a `klt extract` citation renders `unmet`
with `reason: "wrong_kind"` no matter how much post-layout work stands behind
it. `klt pex` in turn can only be driven by `klt sim` **request JSON**
testbenches, whose `measurements[]` entries are verbatim `.meas` cards — and
none of this bench's five measurements was expressible as a `.meas` card (see
`sim/comparator-decision/README.md` → "Why not `klt pex`?"), so the envelope
item 7 wants could not be produced here at all. That gap was filed generically
per `CLAUDE.md`'s friction protocol as
[2AMLogic/klayout-tools#2478](https://github.com/2AMLogic/klayout-tools/issues/2478),
and upstream **has since closed it as completed**: `klt pex` grew a
`--measure-command`, so caller-side post-processing no longer puts the envelope
out of reach.

What blocked the row was this repo's own work, in order: **#125**
re-measured the post-layout campaigns at the 0.35 µm geometry (records
`20261122-*-a22c816`, PR #371), and then **#187** re-cited item 7 through
`klt pex --measure-command` against those fresh numbers. Both have landed.

**Item 7 is cited** from [`layout/pex-report.json`](../layout/pex-report.json):
one `klt pex` envelope over the current `layout/comparator.gds` (input
content-hash `sha256:d626061f…`, the same GDS pin items 3/4/11 cite), produced
with `--measure-command scripts/pex-measure-command.py --corners all` and
`--reference-netlist sim/comparator-decision/testbench/comparator_core.spice`,
at the repo's toolchain pin (klt 0.10.10 / klayout 0.30.14, open_pdks `f6eeac7`).
It was run on the batch route (`sim/comparator-decision/pex-batch.sh`, one
repo-script job on the `sim` image profile with the pin pip-installed by the
submitter — the #127 operator ruling; a dispatch worker is not a supported
execution host). `status: "pass"` with 14 `delta[]` rows over the seven graded
corners: `decision_time_50mV_ns` and `kickback_loaded_peak_mV` per corner,
schematic vs extracted, every row `pass` (the honest post-layout degradation is
carried in the deltas themselves — decision time +38 % to +48 % and kickback
+5 % to +35 % corner-dependent, the lumped-RC loading the extracted leg adds).
The extraction inside the run re-hashes byte-identical to the committed
`layout/comparator.extract.spice` (`extraction.netlist_sha256`), which is also
the adapter's own gate: it refuses (exit 3) any extracted netlist that differs,
and a schematic netlist that differs from the committed
`sim/comparator-decision/testbench/comparator_core.spice`. The adapter
(`scripts/pex-measure-command.py`, #409) wraps `sim/comparator-decision`'s
existing `regen` and `kickback` runners per graded corner — it measures nothing
of its own — and is covered by hermetic tests
(`sim/tests/test_pex_measure_command.py`).

**Both legs reproduce #125's committed records exactly** — the tolerance
statement the re-citation owes: worst absolute deviation across all 28
leg·corner·row values is 5e-16 ns (decision time; floating-point equality on
the runners' 25 ps waveform grid) and 5e-5 mV (kickback; the records' own
4-decimal print precision) against the extracted records
`20261122-1236{11,12,13,14,15,16,17}-a22c816` (regen) and
`20261122-123{556,559,600,601,602,603,604}-a22c816` (kickback), and the
schematic records `20261121-033724`/`-033832`/`-033850`/`-033907`/`-033940`/
`-033955`/`-034048` (regen) and `20261120-224448-059ee87` (kickback tt/27) +
`20261121-033648`/`-034028`/`-034032`/`-034044`/`-034103`/`-034500`
(kickback, the other six corners). The comparison uses this record set
(`a22c816` extracted, `4d73da9`/`059ee87` schematic) as committed at the
pinned open_pdks `f6eeac7` state — the same state
`layout/pex-report.json`'s own provenance records, and the state #179's
re-qualification is regenerating; no re-derived record set was substituted.

**`body_bias` disclosure (checklist-enforced, claimant-stated).** The
envelope's `body_bias` block reads `status: "biased"`,
`unbiased_device_count: 0`, `unbiased_nets: []` — no device body sits on an
anonymous deck-synthesized net, so the post-layout numbers this row is claimed
from were measured on a **properly biased** extracted netlist. `klt signoff`
surfaces the block verbatim on the citation (`citation.body_bias`) and does
not grade on it; this paragraph is the claimant's read of the field.

Two disclosures the envelope itself carries, both status-neutral by contract
(`docs/cli/pex.md`): `model_mismatch` names the reference-vs-extracted device
naming divergence (`res_high_po_0p35` schematic wrapper vs the extractor's
parametrised base device, plus the split-finger nfet count — the #123/#125
re-draw representation, 16 drawn vs 18 extracted device cards), and
`measurement.mode: "command"` records that both legs were measured by the
caller-supplied adapter, not by `klt sim` testbenches. Offset sigma and
`noise-tran` are **not** rows of this envelope (Monte Carlo / chunked
campaigns that cannot fit one `--measure-timeout-s` invocation). Item 6
has gaps for the current extraction's offset sigma (#594) and `noise_ir_tran`.

**Item 11 ("Power delivery (structural)")** is cited as the compound entry
`layout/erc-report.json` + `layout/lvs-report.json`. The ERC half is clean:
`layout/erc-spec.json` declares `VDD`/`GND` as `"kind": "supply"` over the
four conductor roles they route on plus a `ties[]` entry for each of the
p-substrate and n-well taps, and `layout/erc-report.json` reports
`erc_status: "clean"`, 0 findings, `erc_coverage.skipped: []` (both ties
actually checked); `layout/erc-coverage-probe.json` is the negative-control
matrix behind it. The LVS half is `layout/lvs-report.json`, which `klt signoff`
requires to pass and to pair each declared supply to a reference-side net.
That half carries **no information beyond "item 4's envelope reports `match`"**
(`net_correspondence` lists only matched nets; measured per probe row in
`layout/lvs-coverage-probe.json` → `supply_pairing`;
[klayout-tools#2495](https://github.com/2AMLogic/klayout-tools/issues/2495)),
which is why the citation was withheld while item 4 was. With item 4 now
supported by explicit resistor geometry, inheriting it is no longer
over-claiming; the limit is stated, not removed. Item 11 is the structural
supply question only (IR drop/EM are `klt power`, outside it). See
[`layout/README.md`](../layout/README.md) → "Why item 11 is cited".

**Items 5 and 6 — the #188 evidence model.** Both items are cited through
the `spec_rows` multi-citation form (klayout-tools #2959/#2908, carried by
the pinned klt 0.10.10): the manifest declares each item's row set, each
citation names the rows it covers and pins its artifact by content hash, and
the grader derives coverage from the envelope's own `spec_row`-tagged,
`limits`-bearing measurements (`row_sources: "derived"`, not the manifest's
say-so). The envelopes live in
[`sim/comparator-decision/klt-t1/`](../sim/comparator-decision/klt-t1/README.md):
`report-regen.json` / `report-kickback.json` / `report-noise.json` /
`report-power-klt-0.10.10.json` are
`klt sim` runs over the seven graded PVT corners with the ratified target
bounds as graded limits, and `yield/report-{tt_mm,ss_mm}.json` are `klt
yield` reports over a fresh N=200 offset Monte Carlo run as `klt sim`
`monte_carlo` requests (seed 1, sequential per-draw seeds — the committed
campaigns' own convention — plus a 4×-sigma known-bad leg that grades
`detected`, and a same-seed mismatch-off leg whose stdev is exactly 0). The
old premise — "the `sim/` harness records evidence as append-only Markdown
records, not `klt` JSON envelopes, so nothing gradeable can be cited" — is
what #188 retired, by making the envelope-producing runs themselves klt-native.
Item 5's `power` gap closed when DR-015 ratified the row. `report-power-klt-0.10.10.json`
is `run.py power`'s own deck over the extracted DUT at the top of the
ratified supply range, one card averaging the delivered power over the
retained periods, and `scripts/t1-items56-envelope.py --check` holds its
figures to the committed `run.py power` records; with every row derived the
item grades `met`. Item 6 grades `unmet`/`partial_coverage` while
`offset_sigma_extracted` (#594) and `noise_ir_tran` (klayout-tools#7762)
remain open.

Item 7 renders `met` from the `pex`-kind envelope above (#187); item 6 is
the open row. Item 8 is the one exception to the "no hand-assembled
records" clause, and
only because the checklist makes it one: it is the sole T1 item whose grading
table accepts a hand-assembled record through the opt-in `generic` envelope
(see its section below). The open row is the correct result per issue
#31's own "An all-`unmet` manifest is a correct result" section: it is the
machine-readable statement of the gap, and it must not be decorated with
citations that do not actually support it (items 1, 2, 9 and 10 were
graded on "some passing envelope was cited" when this was first written;
they are now graded on artifact-anchored envelopes — see the item 2 and
items 1/9/10 paragraphs above).

Rows are `klt`-graded verdicts, not repo-content claims: the grade is about a
*check behind a citation*, never about whether the repo contains the artifact.
Items 1 (schematic `design/comparator.sch` + `design/netlist.sh`) and 9
(`sim/comparator-decision` testbenches) are the worked example — their content
was committed long before either row graded `met`, and both stayed
`unmet`/`no_evidence` until the `klt signoff --attest` envelopes described above
actually backed them. Items 5 and 6 were the same story until #188: the
campaigns and records existed all along, and the rows stayed
`unmet`/`no_evidence` until gradeable `klt sim`/`klt yield` envelopes actually
cited them.
The historical per-item prose context lives in tracker issue #3's edit history
and `## Verified corrections`.

Item 11's row is present and graded, as issue #31 requires, and the
grading-build disclosure agrees with the doc: as of the pinned klt,
`build_t1_item_count` (11) **equals** the vendored
doc's item count (11) — klt 0.6.0 carries item 11's grading rules, so the
compound ERC/LVS citation described above is gradeable today (verified: it
renders `met` against a scratch manifest), and no klt upgrade was a
prerequisite for it. What had held the row back was the citation decision
described above, never the grader — and that citation now stands, so the row
grades `met`. (Under the previous 0.5.0
pin the build knew only 10 of the 11, and `scripts/check-t1-signoff.py`
carried a warning for that case; the check remains, it simply no longer
fires.) The report also records the grading build itself — `build.version`,
`git_commit`, `git_tag`, `is_release`, and a `grading_ruleset_id` hash —
so "which grader produced this verdict" is in the record, not inferred
from the CI pin.

## Item 8 — the characterization report, and what its `met` row does not establish

Item 8 is the second `met` row (issue #86), and it is unlike item 3 in a way
that matters more than the verdict: **`klt` does not check it.** The other ten
T1 items are graded on a `klt` verb's own output — a run the tool performed and
whose result it classified. Item 8 names no verb (`design-evidence-tiers.md`
says so explicitly: "there is no dedicated aggregation command, and its
evidence may be a hand-assembled record"), and the only kind it accepts is the
opt-in `"kind": "generic"` envelope, whose pass predicate is literally
`status == "pass"`. Nothing in `klt` reads
[`sim/characterization-report.md`](../sim/characterization-report.md), checks
that it covers five rows, or checks that anything in it is true.

So the `met` row is a **claimant assertion**, and this file states its exact
scope. It asserts two things:

1. **Aggregation** — one artifact exists that covers all five target-spec rows
   (Offset sigma, Input-referred noise, Decision time vs. overdrive, Kickback,
   Supply/power), each with its ratification status, its bounds, the measured
   figure at every condition that has one — schematic and post-layout, across
   the seven graded PVT corners with the schematic→post-layout ratio per row —
   and the `sim/comparator-decision/records/*.md` record each figure rests on.
2. **Currency** — that report and every artifact its "Evidence index" names are
   byte-for-byte the ones the citation was generated against. This half is
   mechanically enforced; see "How freshness is enforced" below.

It asserts **nothing whatsoever about whether any bound is met**, and the rows
below are live counter-examples that a reader must not smooth over:

- **Input-referred noise.** The bound is RATIFIED, every measured figure clears
  it, and for a while the row was still **not** compliant-as-read:
  [DR-006](../spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md)
  moved its *compliance basis* from RATIFIED-and-clear to **RATIFIED, basis
  OPEN**, because the post-layout worst corner (`fs`/125 °C, 0.9423 mV rms
  against a ≤ 1.0 mV target, on a figure the methodology states is a **lower**
  bound) leaves only 0.335 mV rms of quadrature headroom for the excluded
  regeneration-phase term, where DR-002 ratified the row on an argument that
  ~0.90 mV would be needed. **DR-006's closure condition has since run**
  ([#83](https://github.com/2AMLogic/sky130-comparator/issues/83)): post-layout
  `noise-tran` at `fs`/125 °C measures 0.2540 mV rms differential
  regeneration-inclusive (3.94× under the target; 3.32× at its 95% CI's upper
  bound), and **DR-006 Amendment 1 closes the target-bound basis**. What
  remains recorded rather than closed: the ≤ 0.6 mV **stretch** figure is still
  breached at four of seven corners on the AC basis, and five graded corners are
  still unmeasured post-layout for `noise-tran`. The point for *this* document
  is unchanged either way — a `met` item 8 never closed that basis, weakened
  it, or implied it away; the measurement did.
- **Supply / power.** Ratified by DR-015 at ≤ 750 µW average (stretch
  ≤ 500 µW), and the design meets the target on both netlists — but the
  stretch holds only on the extracted netlist, which clears it only because
  the extractor's lumped wire resistance limits the latch current; the
  schematic netlist breaches it at five of seven corners. A `met` item 8
  says a report covers this row honestly, not that every figure of the row
  is met or that its basis is settled.

This is the same register as the item-4, item-7 and item-11 paragraphs above,
reached from the other direction. There, real passing evidence is **not** cited
because citing it would tell a fleet integrator something untrue. Here the
citation *is* made, because the thing it asserts — "an aggregated, current
characterization artifact exists" — is exactly what item 8 asks for and is
exactly true. What must not happen is the two being conflated: a `met` item 8
next to an open item 6 does not mean the characterization is signed off, it
means the aggregation exists.

### How freshness is enforced

Item 8's manifest entry is **command-backed**, not file-backed:

```json
"8": { "command": ["python3", "scripts/characterization-envelope.py"] }
```

`klt signoff` runs that script and grades the item against *that run's own*
stdout. The script re-hashes the report and every artifact its Evidence index
names against the pins committed in
[`sim/characterization-envelope.json`](../sim/characterization-envelope.json),
and emits `status: "pass"` only when everything matches — so an edited report,
a regenerated evidence record, a vanished record, or an index that has drifted
out of step with the pins each render item 8 `unmet`/`check_failed` rather than
grading a stale document. Regenerate with
`python3 scripts/characterization-envelope.py --update`, then regenerate the
signoff record below. `python3 scripts/characterization-envelope.py --selftest`
is the hermetic negative-control suite proving each of those cases bites, and
runs in CI alongside the other gates' selftests.

Two properties of that design are load-bearing and easy to get wrong:

- **The drift signal is the envelope's `status`, not the exit code.**
  `_grade_evidence` parses a command-backed entry's stdout *before* it inspects
  `exit_status`, and grades whatever parses regardless of it. A guard that
  exited 1 while still printing `status: "pass"` would grade `met` anyway. The
  script derives its exit code *from* the status, and the selftest asserts that
  no failing path ever prints `status: "pass"`.
- **The emitted envelope deliberately carries no `provenance` block.** That
  was a `klt` 0.6.0 fact: 0.6.0 listed no input-artifact field for the
  `generic` kind (`_INPUT_ARTIFACT_FIELDS`), so a generic citation's
  `input_verified` was always `null` and the grader never re-hashed anything;
  had the envelope carried a `provenance.input.content_hash`, the citation
  would have paired a non-null `content_hash` with `input_verified: null` —
  the exact shape rule 3 of the gate below warns on. The gap was filed
  generically, per `CLAUDE.md`'s friction protocol, as
  [2AMLogic/klayout-tools#2403](https://github.com/2AMLogic/klayout-tools/issues/2403)
  and is closed at the pin: under the currently pinned `klt` 0.8.0 a
  command-backed `generic` envelope with `provenance.input` is re-hashed and
  `input_verified` is populated (observed 2026-11-23 by the probe recorded in
  issue #234). The no-`provenance` shape and the live re-hash stay anyway,
  by operator ruling (2026-11-23, option b, #234) rather than because `klt`
  cannot anchor the citation: with no provenance block the citation's
  `content_hash` is `null`, rule 3 stays silent, and the freshness claim
  stays anchored by the command's live re-hash instead of moving the
  attested T1 citation onto a different anchor.

The report is cross-linked from
[`sim/comparator-decision/README.md`](../sim/comparator-decision/README.md),
whose per-record prose it aggregates. It adds no measurement: every figure in
it is copied from a committed record, and the report says so on its face.

## Regenerating the evidence record

```sh
klt signoff --manifest manifests/sky130-comparator.json \
    --tiers-doc manifests/design-evidence-tiers.md \
    --format json > manifests/t1-signoff-report.json
```

Exit code 3 (`tier: null`, some item `unmet`) is a **successful
grader run** — it is not an error; only exit 1 (manifest/doc/flag
parse failure) is. Gate on the payload, never the exit code
(`klayout-tools` `docs/cli/signoff.md` → "Exit codes and errors").

Regenerate whenever:

- a citation is added, removed, or its pinned artifact changes (the
  committed record and the manifest must tell the same story),
- an item-5/6 campaign is re-run: the new report moves its citation's pin —
  refresh the manifest with `python3 scripts/t1-items56-envelope.py --pins`
  (and `--check`, which the item-10 inventory runs in CI, verifies the pins
  against the artifacts) in the same change,
- the klt pin is bumped, or
- the vendored checklist doc is re-pinned to a newer upstream revision.

## The gate

`scripts/check-t1-signoff.py` re-runs the signoff and compares the fresh
report against the committed record:

(Rule 5, issue #186: a met citation for item 1, 2, 9 or 10 must carry the
grader's `artifact_binding` with `input_verified: true` — an unbound passing
envelope is refused.)

- **fails** on any cited item that is not `met` fresh (a pinned artifact
  that changed, vanished, or was replaced — CI goes red instead of
  grading yesterday's evidence); on any regression vs the committed
  record; on a met citation whose re-hashed input disagreed
  (`input_verified: false`). One scoped exception (#188): a cited item
  whose fresh verdict is the *recorded* `spec_rows` `partial_coverage`
  state — every citation inside it `met`, no uncovered or failing row, and
  the committed report already showing the same verdict — passes, because
  a declared gap keeps such an item unmet by design. Every deviation from
  that exact state (a rotting citation, an uncovered row, a drift away
  from a previously-`met` record) still fails;
- **warns** (loudly, never passes silently) on a null `input_verified`
  with a recorded hash, a checklist-count move, or a new pass not yet
  reflected in the committed record;
- **passes** on the honest pre-T1 state — `unmet` uncited rows are the
  gap, visibly, which is the point.

**The gate runs warning-free today** (issue #47). Under the previous klt
0.5.0 pin it did not: 0.5.0 predates klayout-tools #2196, so item 3's
citation carried a `content_hash` the grading build never re-hashed
(`input_verified: null`) and the gate said so, loudly, on every run. klt
0.6.0 re-hashes `layout/comparator.gds` on disk against the envelope's own
`provenance.input.content_hash` and records `input_verified: true`, so
rule 3 now gets an affirmative verification instead of a standing warning.
The `input_verified: null` branch stays in the gate and stays covered by
the selftest — it is the correct behavior for any future citation graded by
a build that cannot re-hash.

**Item 8's citation keeps it warning-free by construction, not by luck.** Its
`input_verified` *is* `null` — under `klt` 0.6.0 no build could re-hash a
`generic` envelope, and although the pinned 0.8.0 now can (observed
2026-11-23 by the probe recorded in issue #234), the no-`provenance` shape
was kept by operator ruling (2026-11-23, option b) — but rule 3 warns only
on a null `input_verified` paired with a **non-empty** `content_hash`, and
item 8's envelope carries no `provenance` block, so its `content_hash` is
`null` too and the rule does not fire. That is a deliberate choice, not an
omission: the freshness the pin would have claimed is instead re-checked
live by the command the entry runs. See "Item 8 — the characterization
report" above.

Item 3's citation also now carries a `coverage` block (klayout-tools
#2002) echoing the cited envelope's `layers_in_stream_without_rules` /
`rules_skipped` / `deck_scope` verbatim, so the claimant-enforced
disclosure is readable next to the verdict. Reported is still not graded —
see "The current verdict, honestly" above, and read them against
[`layout/README.md`](../layout/README.md)'s claim.

CI (`.github/workflows/t1-signoff.yml`) installs klt **pinned to
`klayout-tools==0.10.10`** on the **`klayout==0.30.14`** engine — the build
that graded the committed record — then runs the gate's hermetic selftest
and the live gate. Bump the pin deliberately, regenerate the record in the
same change (see above), and note that a klt whose own checklist differs
from the vendored doc reports `build_t1_item_count`/`graded_by_build`
disclosures rather than failing. **A klt bump can move the evidence as well
as the report**: 0.6.0's curated sky130 deck added 10 rules over 0.5.0's,
so `layout/drc-report.json` had to be re-run in the same change — diff the
verdicts and the coverage, don't rubber-stamp the version string. The 0.7.0 →
0.8.0 bump (issue #189) changed no verdict: the regenerated record differs only
in the klt version/ruleset id and a new `regeneration` block on item 2's row
(`executed_by_klt: false`, regenerated hash equal to the cited one). The
`layout-device-count` job, the signoff job's `klt lvs --check
layout/lvs-report.json` and the ERC byte-diff against `layout/erc-report.json`
were held on `0.7.0` through that bump (the latter two in a side venv)
because moving them is a re-measurement, not a pin edit. Issue #204 did that
re-measurement and moved all of them to 0.8.0: LVS is still `match` and ERC
still `clean` with `erc_coverage.skipped: []`; the envelopes differ in schema
(`schema_version` 2), `klt_version`, the bundled LVS deck hash, and the
extracted poly-resistor R values (2003.8 / 20797.4 Ω became 2692.1 / 21485.7 Ω
in `layout/extract-parasitics.json` and the LVS placeholder note). The
side venv is gone.

## The merge queue on `main` (issue #280)

The committed evidence envelopes (`evidence/item*.json`) pin the files they
attest by content hash, so a PR whose CI ran before a sibling moved an
attested file can land an envelope that was stale the moment it merged —
measured twice on item 9 (the #254 → #264 ordering), with 4 of the 5
envelope-touching merges in recent history landing on a moved base. No
PR-time check can see a base that moves after the check finishes, so the
chosen mechanism is a **merge queue on `main`** (operator ruling, rjwalters,
2026-11-17): the queue re-runs the required checks against the queued merge
result, so an envelope can no longer land on a base it was not checked
against. Enabling it took two steps:

1. This repo's CI reports on merge-group commits:
   `.github/workflows/t1-signoff.yml` carries the `merge_group:` trigger,
   and its sim/ append-only gate accepts `--event merge_group` with the
   trial-merge base/head from the event payload
   (`scripts/check-sim-append-only.py`). The fleet's ruleset tooling refuses
   to enable a queue whose required check cannot report there.
2. Applying the queue ruleset (`repo-ruleset-policy.py --merge-queue-repo`)
   is a repo-settings change owned by the operator, not by a branch in this
   repo.

Declined alternatives, for the record: GitHub's `strict` up-to-date-branch
flag (measured stalling every BEHIND PR fleet-wide on 2026-11-15 and rolled
back, 2AMLogic/2am#7309); a post-merge auto-repair job (needs
`permissions: contents: write` on this currently read-only workflow — CI
pushing evidence to `main`); and accepting the recurrence. Until the queue is
live, the response to a stale envelope on `main` stays the one-command item-9
re-mint: `SELFTEST_ITEM9_REENTRY=1 uvx --from klayout-tools==0.8.0 klt signoff
--attest 9 --inventory attest/item9.json -o evidence/item9.json`. The
`SELFTEST_ITEM9_REENTRY=1` prefix is required because item 9's inventory
declares `cold_start = "bash sim/selftest.sh --quick"`, and the nested `--quick`
cold_start would otherwise gate on the very stale envelope being re-minted —
see `sim/selftest.sh:95-104`.

## The integrator-view gate (issue #36)

`scripts/check-integrator-view.py` validates `integrator-view.json`.
The `signoff` job runs it through the item 10 attestation. In
`attest/item10.json`, `integrator-view-selftest` exercises the validator
on fixtures, then `integrator-view-gate` checks the committed view.
The gate fails on a missing required key, on any non-null
cited path that does not exist in-tree (a stale netlist/GDS/schematic
reference — the view must never point an integrator at a vanished file),
and on a `maturity_rung` that disagrees with `t1-signoff-report.json`'s
graded `tier`. It also holds `maturity_rung_basis` to that same report
(issue #50): the field is required, must name the report's path (checked
for existence like any other cited path), and if it states an
`N/M T1 items met` figure, that figure must agree with the report's
`t1_met_count`/`t1_item_count` or the gate fails — a hand-maintained
sentence about a machine-graded verdict can no longer drift from the
record unnoticed. A null `gds` or `measured_area` is accepted only with a
"not yet produced" note; once a field carries a real value, the same
existence check applies. The gate is stdlib-only Python and needs no klt
install.

## Fleet context

The fleet roll-up that consumes this manifest is
`2AMLogic/2am#956` (`klt signoff --fleet`). This repo's `block` value
(`sky130-comparator`) is that roll-up's identity for this row.
