# Work Log

Chronological record of merged pull requests and closed issues, maintained by the Loom Guide role. Newest entries appear first.

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)
- [2026-09](work_log/WORK_LOG_2026-09.md)

## Entries

### 2026-12-08

- **PR #561**: chore(loom): resync installed Loom to v0.20.112

### 2026-12-07

- **Issue #552** (closed): sim/harness: the generic PVT and Monte Carlo record writers still hash and snapshot the DUT from two separate reads
- **Issue #548** (closed): Reduce docs/ROADMAP.md to direction: drop the 2026-11-13 tracker snapshot that WORK_PLAN.md generates live
- **Issue #554** (closed): Remove the klt-pin literals from pex-batch.sh: derive them from gen_comparator.py like selftest.sh does (the pin gate cannot see them)
- **Issue #184** (closed): Simplify design/netlist.sh: replace raw xschem call with klt netlist
- **Issue #547** (closed): Hash and snapshot the comparator DUT from a single read
- **Issue #544** (closed): WORK_PLAN plan-body gate denies the stamp the installed Guide now writes: every Guide docs PR is red
- **Issue #534** (closed): Remove the standalone sim unit-suite step already covered by the item 10 check
- **Issue #432** (closed): Remove or correct the generic Monte Carlo runner (only mc-smoke uses it; docstring contradicts spec)
- **PR #560**: chore(loom): resync installed Loom to v0.20.108
- **PR #559**: chore(loom): resync installed Loom to v0.20.103
- **PR #553**: fix: hash and archive the same netlist read in the harness writers
- **PR #557**: docs: drop the dated tracker snapshot from docs/ROADMAP.md
- **PR #558**: refactor: derive the klt pin in pex-batch.sh from gen_comparator.py
- **PR #549**: fix: hash and archive the same comparator netlist text
- **PR #550**: chore(loom): resync installed Loom to v0.20.101

### 2026-12-06

- **PR #546**: fix: accept the Guide's line-1 stamp in the WORK_PLAN plan-body gate
- **PR #545**: ci: drop the standalone sim/tests unit-suite step covered by the item-10 check
- **PR #542**: docs(sim): say monte_carlo.py is not the comparator offset driver
- **PR #541**: refactor: netlist comparator.sch through klt netlist, not raw xschem
- **Issue #146** (closed): Auditor Capability Request: worker toolchain ngspice-46 / xschem 3.4.7 to match sim/toolchain.json
- **PR #540**: chore(loom): resync installed Loom to v0.20.95

### 2026-12-05

- **PR #538**: chore(loom): resync installed Loom to v0.20.92
- **PR #537**: Install Repo Skills 0.27.8
- **Issue #253** (closed): Condense README target-spec table Basis cells: ~35 KB of campaign history duplicated across DRs and records
- **PR #288**: docs: condense target-spec Basis cells to method + links; file DR-009

### 2026-12-04

- **PR #536**: chore(loom): resync installed Loom to v0.20.87
- **Issue #532** (closed): Remove the unconditional monotonic-growth claim from regeneration records
- **PR #535**: fix: drop the unconditional growth claim from regen records
- **Issue #531** (closed): Share the regeneration ladder’s baseline selection between request building and grading
- **PR #533**: fix: use the manifest baseline for regeneration sweeps
- **PR #529**: chore(loom): resync installed Loom to v0.20.86
- **Issue #521** (closed): Remove the blanket DR-005 coverage claim from single-point kickback records
- **PR #522**: fix: describe the measured point in kickback records
- **Issue #526** (closed): Use the regen outcome for CLI status and the +50 mV post-layout delta
- **PR #527**: fix(sim): grade regen exit status and +50 mV delta on the classified outcome
- **Issue #519** (closed): noise-tran post-layout paragraph restates stale leg resistances and an edit count; README's "both records say so" goes stale
- **PR #524**: fix(sim): drop restated resistance and edit count from post-layout noise-tran records

### 2026-12-03

- **Issue #514** (closed): Remove stale resistance and token counts from extracted reset records
- **PR #520**: fix(sim): drop restated resistance and edit count from post-layout reset records
- **Issue #512** (closed): Fix the specification guide’s link to the README target table
- **PR #513**: docs: link the specification guide to the target table
- **Issue #505** (closed): Derive T1 offset request timing and calibration points from the offset driver
- **PR #506**: refactor: derive T1 offset request sweep and timing from the offset driver
- **PR #378**: docs: flip DR-011 to ratified via two-key PR ratification
- **Issue #380** (closed): DR-011 does not document the Status-token emphasis allowance the gate implements
- **PR #461**: docs: state the matching-emphasis Status allowance in DR-011, sim/README and the gate docstring
- **Issue #498** (closed): Group the comparator record-prose tests and scan driver literals once per sweep
- **PR #499**: test: consolidate comparator record prose checks
- **Issue #303** (closed): Pilot notes live in protected sim/*/records/ but have no Record ID, so documentary errors in them are uncorrectable
- **PR #325**: docs: move pilot notes to unprotected sim/pilots/ per DR-010
- **PR #470**: docs: record DR-010 ratification in the status field used by signoff
- **PR #495**: test: scope generic grading terms to subset-corner records
- **Issue #490** (closed): Scope the subset-corner stale-claim test to record wording
- **PR #487**: fix: drop stale power and sign-off claims from subset-corner record text
- **Issue #486** (closed): Remove stale power and signoff claims from corner-matrix record text
- **PR #492**: refactor: dedupe scanners/mutators and trim selftest boilerplate in five CI gates
- **Issue #489** (closed): Simplify five scripts/ CI gates: deduplicate scanners/mutators, single-source layout constants, and trim selftest boilerplate

### 2026-12-02

- **PR #483**: refactor: share simulation harness test fixtures and toolchain mocks
- **Issue #481** (closed): Simplify sim/tests/test_harness.py: replace 12 inline fake classes, manual global patching, and duplicated fixture boilerplate
- **PR #477**: docs(sim): move noise-tran, offset, power docs under Sub-commands
- **Issue #455** (closed): Condense sim/comparator-decision/README.md: ~1,000 lines (~65 KB) of superseded campaign diary and buried CLI docs
- **PR #472**: fix(t1): point the layout --check step's PDK_ROOT at ~/.ciel; re-attest item 10
- **Issue #177** (closed): Re-pin open_pdks to f6eeac7 (ciel) — fleet retires volare c6d73a3

### 2026-12-01

- **PR #464**: refactor: pure record-text check + shared git fixture in append-only selftest
- **Issue #463** (closed): Simplify scripts/check-sim-append-only.py selftest: extract pure record-text check, reuse base git fixture, drop selftest boilerplate

### 2026-11-30

- **PR #386**: docs: submit DR-010 pilot-note removals for two-key ratification
- **PR #377**: fix: match waived paths as whole tokens and ratified statuses exactly
- **PR #299**: ci: gate klt sim requests' models.lib against sim/pdk.json's ngspice_lib
- **Issue #458** (closed): docs(sim): update DELIBERATE_MISMATCHES count in sim/comparator-decision/README.md from five to six
- **Issue #385** (closed): Ratify DR-010 independently before the pilot-note migration
- **Issue #373** (closed): Tighten the append-only waiver matches and ratify DR-011
- **Issue #282** (closed): No gate compares a klt sim request's models.lib against sim/pdk.json's ngspice_lib
- **PR #453**: fix: fail closed when check-requalify-plan --pdk-json is unreadable
- **PR #446**: refactor: drop dead LVS resistor-rewrite probe plumbing and dedupe layout pin checks
- **PR #443**: chore: resync installed Loom surfaces
- **Issue #452** (closed): check-requalify-plan.py: an unreadable --pdk-json silently discharges against the committed pin in check mode
- **Issue #445** (closed): Remove dead LVS probe rewrite plumbing and deduplicate layout pin/config checks

### 2026-11-29

- **PR #451**: refactor(sim): dedupe comparator test harnesses and lazy-load RecordIndex
- **Issue #454** (closed): create-pr.sh exits 126 on this worker: config-resolver.sh passes the 208 KB defaults.json as one jq argv string
- **Issue #450** (closed): Deduplicate comparator test doubles/CLI harnesses and lazy-load RecordIndex in check-requalify-plan.py

### 2026-11-28

- **PR #449**: refactor: stage a minimal selftest tree in t1-items56-envelope
- **Issue #447** (closed): Simplify scripts/t1-items56-envelope.py: stage minimal selftest tree and drop global/request boilerplate

### 2026-11-24

- **PR #439**: feat(t1): cite item 7 from a klt pex --measure-command envelope over the graded corners
- **Issue #187** (closed): Re-cite T1 item 7 with klt pex --measure-command after the post-layout re-measure
- **PR #437**: docs(t1): fix relative issue link and out-*/ note in klt-t1 README
- **Issue #435** (closed): Fix broken issue link and out-*/ provenance note in sim/comparator-decision/klt-t1/README.md
- **PR #434**: feat(t1): grade items 5 and 6 from klt sim/yield envelopes over the ratified rows
- **PR #433**: fix: power record derives conv_tol and settling from the run; tstop margin keeps the last window in span
- **PR #431**: refactor: extract shared ResumableCampaign base from offset/noise-tran stores
- **PR #430**: feat: batch-route power records, supply-endpoint option and report aggregation
- **PR #426**: fix: correct pex-measure deck counts and name non-finite decision times
- **Issue #429** (closed): Consolidate OffsetCampaign and NoiseTranCampaign: duplicated resumable-deck store
- **Issue #427** (closed): power mode: supply voltage and convergence tolerance in the record are still writer-side constants, and the last integration window has zero margin
- **Issue #424** (closed): pex-measure adapter follow-ups: stale --corners deck arithmetic, unnamed non-finite decision message, untested variants validation
- **Issue #188** (closed): Make T1 items 5 and 6 gradeable: klt sim and klt yield envelopes over the ratified rows
- **Issue #134** (closed): Measure comparator supply energy and average power at stated clock conditions
- **PR #422**: ci: verify WORK_LOG.md entries against this repo's forge
- **PR #414**: feat: add supply-energy power mode to comparator-decision runner
- **Issue #423** (closed): power mode: evidence record states default conditions, not the ones actually simulated
- **Issue #418** (closed): No gate verifies WORK_LOG.md entries against this repo's own forge (cross-repo contamination reached review in PR #415)

### 2026-11-23

- **PR #425**: docs: DR-006 header pointer names Amendment 2 and covers §4
- **PR #421**: test: cover schematic_comparison differing-environment branch
- **PR #420**: fix: harden pex measure adapter (required --corners, loaded-only kickback, NaN-safe output)
- **PR #419**: fix: run selftest --quick attestation gates under the pinned klt
- **PR #413**: docs: replace self-contradicted ordering claim in corner-scaling summary
- **PR #411**: feat: resumable chunked offset campaigns with bound checkpoints
- **PR #409**: feat: add klt pex measure-command adapter for decision-time and kickback rows
- **PR #408**: fix: grade exits 2 naming the file on unreadable or malformed response
- **PR #405**: fix: stop calling ff/125C a skew corner; record the skew-naming convention
- **PR #382**: docs: date the ERC spec-pinning rationale to klt 0.6.0
- **Issue #417** (closed): sim/selftest.sh --quick fails on item-10 drift when the host klt is newer than the 0.8.0 pin
- **Issue #416** (closed): Harden scripts/pex-measure-command.py: host-rule-safe --corners default, wasted ideal kickback deck, NaN-safe stdout
- **Issue #407** (closed): prose: comparator-decision README's "ordering is not simply 'cold is low, hot is high'" is contradicted by the seven figures it cites
- **Issue #406** (closed): spec: DR-006's "Amended by" header pointer names only Amendment 1, and tells a §4 citer §4 is unchanged
- **Issue #404** (closed): ladder.py grade: an unreadable or undecodable response file raises an uncaught traceback instead of the exit-2 input error
- **Issue #402** (closed): prose: "skew corner" names three different corner sets across the noise write-ups
- **Issue #390** (closed): Restore test coverage for schematic_comparison()'s differing-environment branch
- **Issue #241** (closed): Retire the stale ERC-spec pinning rationale: the pinned klt 0.8.0 verifies provenance.spec.content_hash and ships klt erc --check
- **Issue #179** (closed): Re-qualify reference records and regenerate evidence under open_pdks f6eeac7 (177 part 2)
- **Issue #398** (closed): characterization-report: "the two hot skew corners fell" contradicts the sf/125 °C rise named in the same sentence
- **PR #403**: fix: relabel two noise-tran figures that fell past their old CIs
- **Issue #396** (closed): ladder.py grade: a response JSON missing the `corners` key raises an uncaught KeyError instead of the exit-2 input error
- **PR #401**: fix: reject a grade response with no corners key (exit 2, naming the file)
- **Issue #399** (closed): check-main-clean.sh exit 3: daemon-written .loom/account-ranking.<runtime> is not on the Loom-owned list
- **PR #400**: fix: ignore daemon-written .loom/account-ranking.* in gitignore
- **PR #383**: docs: Guide document maintenance update
- **Issue #384** (closed): Reject zero-corner responses before selecting a regeneration ladder grade
- **PR #387**: fix: reject zero-corner grade input as an error in all ladder modes
- **Issue #395** (closed): Correct three derived-summary figures in the f6eeac7 re-qualification write-up (DR-012 + characterization report)
- **PR #397**: fix: correct three derived-summary figures in re-qualification write-up
- **Issue #361** (closed): Re-qualification campaign, final step: rebuild the characterization report, envelope and integrator view from the new-pin records; write the old/new decision record
- **PR #394**: feat: rebuild the characterization evidence from the f6eeac7 records; record the old/new movement in DR-012
- **Issue #389** (closed): Share stored-manifest validation so the evidence writer rejects duplicate names before CI
- **PR #393**: fix(sim): share the stored-manifest schema with the evidence writer
- **Issue #391** (closed): Documented item-9 re-mint command omits SELFTEST_ITEM9_REENTRY=1, so it always fails on a drifted envelope
- **PR #392**: docs: prefix item-9 re-mint command with SELFTEST_ITEM9_REENTRY=1
- **Issue #360** (closed): Re-qualification campaign, step 3: schematic-DUT offset (N=16 and N=200), offset-bisect and noise-tran records; re-point the schematic baselines
- **PR #388**: fix(sim): re-point schematic baselines at the f6eeac7 re-qualification records
- **PR #369**: sim: requalify schematic offset, offset-bisect and noise-tran records under f6eeac7
- **PR #379**: docs: Guide document maintenance update
- **PR #381**: docs: date-stamp item 8's no-provenance rationale to the klt 0.6.0 era
- **PR #366**: sim: requalify schematic kickback/noise/reset/regen records under open_pdks f6eeac7
- **PR #376**: fix: validate the append-only waiver manifest on every gate run
- **PR #347**: feat: add operator-gated removal waiver manifest to sim append-only gate
- **Issue #234** (closed): characterization-envelope.py's 'no provenance block' design rests on a klt 0.6.0 gap the pinned klt 0.8.0 no longer has
- **Issue #359** (closed): Re-qualification campaign, step 2: schematic-DUT kickback, noise, reset and regen records under open_pdks f6eeac7
- **Issue #349** (closed): Waiver manifest follow-ups: lazy manifest validation, weak bytes-differ selftest, missing manifests/README row
- **Issue #348** (closed): Waiver manifest: the cited decision record is not bound to the path it waives (DR-011 / PR #347)
- **Issue #326** (closed): Sanctioned removal of protected pilot notes cannot pass the required signoff gate (DR-010 / #303 / PR #325)

### 2026-11-22

- **PR #374**: docs: Guide document maintenance update
- **PR #372**: docs: Guide document maintenance update
- **PR #370**: docs: Guide document maintenance update
- **PR #371**: sim: requalify all extracted-DUT campaign records at the 0.35um re-draw (klt 0.8.0, open_pdks f6eeac7)
- **PR #368**: fix: require RS_SOURCE_COMMIT to be a full 40-hex commit ID before stamping provenance
- **Issue #365** (closed): git_info() accepts any RS_SOURCE_COMMIT shape; validate it before stamping provenance

### 2026-11-21

- **PR #367**: docs: Guide document maintenance update
- **PR #364**: docs: Guide document maintenance update
- **PR #363**: feat: batch-route provenance fix, 64-entry requalify plan, and batch-route proof record
- **Issue #358** (closed): Re-qualification campaign, step 1: commit the invocation plan, make evidence.git_info() correct in batch job trees, land one proof record

### 2026-11-20

- **PR #362**: docs: Guide document maintenance update
- **PR #357**: docs: Guide document maintenance update
- **PR #354**: docs: Guide document maintenance update
- **PR #356**: docs: point README campaign status at the verified fleet batch route
- **Issue #355** (closed): Update README campaign status now that the batch execution route is verified

### 2026-11-19

- **PR #353**: docs: Guide document maintenance update
- **PR #352**: docs: Guide document maintenance update

### 2026-11-18

- **PR #351**: docs: Guide document maintenance update
- **PR #350**: docs: Guide document maintenance update
- **PR #346**: docs: Guide document maintenance update
- **PR #343**: docs: Guide document maintenance update
- **PR #342**: docs: Guide document maintenance update
- **PR #341**: docs: Guide document maintenance update
- **PR #340**: docs: Guide document maintenance update
- **PR #338**: docs: Guide document maintenance update
- **PR #335**: docs: Guide document maintenance update
- **PR #345**: gate: fail CI when WORK_PLAN.md's plan-body region carries a _Generated stamp
- **Issue #344** (closed): Guide docs ticks keep re-adding a _Generated: stamp inside the guide:plan-body region, defeating the WORK_PLAN debounce
- **PR #339**: docs: make the campaign spend quote unconditional, gate only the wait on ~$50
- **Issue #337** (closed): README route section understates the campaign spend-quote condition (quote is unconditional, only the wait is $50-gated)
- **PR #336**: sim: add the repo-script batch route for the strict env check
- **Issue #127** (closed): Establish a verified execution route for comparator campaign #125

### 2026-11-17

- **PR #333**: docs: Guide document maintenance update
- **PR #331**: docs: Guide document maintenance update
- **PR #330**: docs: Guide document maintenance update
- **PR #327**: docs: Guide document maintenance update
- **PR #324**: docs: Guide document maintenance update
- **PR #323**: docs: Guide document maintenance update
- **PR #300**: docs: Guide document maintenance update
- **PR #332**: ci: report the sim/ append-only gate on merge_group commits (merge queue step 1)
- **Issue #329** (closed): WORK_PLAN 'PRs Awaiting Review' presents operator-gated PRs as Judge work (no hold filter, no *(held)* annotation)
- **PR #319**: feat: re-derive and byte-compare the five ungated layout evidence artifacts in --check
- **PR #262**: ci: reword layout-envelope comment to match actual step behavior
- **Issue #311** (closed): Five committed layout/ evidence artifacts are re-derived by no gate: --check byte-compares only the GDS
- **Issue #232** (closed): Stale CI comment at t1-signoff.yml:111 names the retired 'member'/'digest' mechanism
- **PR #321**: chore(loom): resync installed Loom to v0.19.1306
- **PR #291**: feat: gate the sky130 PDK pin restatements against sim/pdk.json
- **PR #322**: fix: reject spread keys in report-only reverse_ladder.checks at manifest load
- **PR #305**: test: parametrise TestCliFailsClosed over both --record CLIs
- **PR #320**: fix: install pinned klt before the harness selftest step in t1-signoff.yml
- **PR #301**: sim: make the schematic kickback library A/B single-variable (ngspice47 leg)
- **PR #302**: docs: correct regen/kickback-pex clause in noise pilot record
- **PR #318**: test: add item-9 attestation freshness gate with cold-start re-entry guard
- **Issue #275** (closed): Extend the toolchain-pin gate to the sky130 PDK pin
- **Issue #295** (closed): A correctly-spelled spread floor in ladder.json's reverse_ladder block is graded by nothing
- **Issue #276** (closed): sim/tests: mc_cli's --record fail-closed gate has no end-to-end test
- **Issue #266** (closed): check-t1-signoff gate red on main: T1 item 9 grades stale_evidence
- **Issue #315** (closed): harness-selftest is red on every push: item-10 freshness gate needs klt before it is installed
- **Issue #283** (closed): Schematic kickback library A/B is not single-variable (ngspice-46 vs ngspice-47)
- **Issue #286** (closed): Noise pilot record mischaracterizes the regen pilot's caveat status
- **Issue #309** (closed): sim/selftest.sh freshness gates skip the item-9 attestation envelope

### 2026-11-16

- **PR #297**: docs: Guide document maintenance update
- **PR #261**: docs: Guide document maintenance update
- **PR #294**: chore(loom): resync installed Loom to v0.19.1302
- **PR #316**: feat: extend toolchain-pin gate to the workflow's xschem literals
- **PR #314**: test: hoist mutated-table parse out of assertRaises in the #290 guard negative tests
- **PR #312**: fix: correct stale item-1 CI comment in t1-signoff.yml and re-mint the item-10 envelope
- **PR #296**: fix: drop stale ungated T1 met-count from ERC coverage probe
- **PR #306**: test: cross-check ratification-status prose against README's target-spec table
- **PR #307**: test: run CI's pin-freshness gates in sim/selftest.sh stage 1
- **PR #308**: fix: re-mint item-9 attestation envelope against current main (main-red fix)
- **PR #268**: docs: restate target-spec ratification status per-row in comparator-decision and design READMEs
- **PR #289**: fix(scripts): add the _gate_common sys.path preamble to layout-envelope.py
- **PR #298**: gate(scripts): fail the toolchain-pin gate on off-pin evidence envelope producers
- **Issue #313** (closed): check-toolchain-pin gate covers klt/klayout but not xschem_tag
- **Issue #310** (closed): Negative tests for the #290 ratification guard parse the mutated table inside assertRaises
- **Issue #248** (closed): t1-signoff workflow comment says item 1 has no CI step
- **Issue #285** (closed): layout/erc-coverage-probe.json records a stale t1_met_count_if_cited
- **Issue #290** (closed): Tie the hardcoded target-spec ratification-status prose to README.md's table
- **Issue #292** (closed): sim/selftest.sh does not cover the content-hash freshness gates CI enforces
- **Issue #304** (closed): main red: item-9 attestation envelope drifted
- **Issue #259** (closed): comparator-decision/README.md still asserts the target-spec table is DRAFT/unratified
- **Issue #239** (closed): scripts/layout-envelope.py lacks the sys.path.insert preamble
- **Issue #271** (closed): Nothing gates committed evidence envelopes' provenance.klt_version against the repo pin
- **PR #293**: fix(harness): reject ungradeable spread checks at manifest load
- **PR #279**: ci: re-check the item-9 attestation envelope PDK-free in the signoff job
- **PR #278**: sim: quantify the sky130 model-library effect on the kickback/PEX pilots
- **PR #273**: refactor(layout): split signoff evidence emitters into layout/evidence_emit.py
- **PR #218**: docs: roadmap as of 2026-11-13
- **Issue #274** (closed): Validate spread-axis names at manifest load: a typo'd axis is now silently ungraded in both benches
- **Issue #270** (closed): Item-9 envelope drift is only detectable after merge: harness-selftest never runs on pull_request
- **Issue #244** (closed): klt-pilot kickback/PEX requests name libs.tech/ngspice, but run.py grades on libs.tech/combined
- **Issue #226** (closed): Split layout/gen_comparator.py (2225 lines): the evidence emitters are half the file and a one-way seam
- **Issue #125** (closed): Re-measure post-layout (extracted-DUT) campaigns at the 0.35 um geometry and klt 0.7.0 pin
- **PR #287**: fix(sim): restate the PVT campaign open-work reason without the retired ratification claim
- **PR #277**: fix: dispatch noise_tran's parallel MC batch through the _shared._run seam
- **PR #256**: Drop untested verify twin of klt artifact verify from check-artifact-manifests
- **PR #255**: refactor(sim): extract shared record head/tail + fail-closed gates from the harness runners and CLIs
- **Issue #284** (closed): sim/comparator-decision: offset.py / regen.py / reset.py still write 'blocked on target-spec ratification' into every record preamble
- **Issue #269** (closed): Fix NameError in noise_tran._run_many_ts_retry parallel path (bare _run left over from the run.py split)
- **Issue #243** (closed): Drop check-artifact-manifests.py's 'verify' subcommand: an untested, never-run stdlib twin of the pinned klt 0.8.0's 'klt artifact verify'
- **Issue #240** (closed): sim/harness: write_evidence boilerplate is copied in runner.py and mc_runner.py, and the fail-closed preflight in both CLIs

### 2026-11-15

- **PR #272**: docs(layout): repoint three dead README citation pointers to real headings
- **PR #267**: docs(manifests): state the honest-null convention by reference, dropping the stale null-field enumeration
- **PR #265**: fix: drop two klt-pilot dry-run artifacts with wrong netlist provenance
- **PR #264**: refactor: share the deck preamble, stimulus, seam and record-header templates
- **PR #263**: pilot(sim): input-referred noise (.noise) as a klt sim request on the batch fleet
- **PR #258**: docs(sim): retire the stale 'target-spec DRAFT' status claims from five live modules
- **PR #257**: docs(layout): drop retired klt-0.6.0 LVS rationale its own probe refutes
- **PR #254**: refactor: single-source the axis-spread grading metric in harness/corners.py
- **PR #252**: Single-source the klt/klayout toolchain pin in gen_comparator.py
- **PR #250**: docs(manifests): align README per-item prose with the graded T1 report
- **PR #247**: docs: rescope selftest.sh header to stages 3-4, dropping the stale 'no comparator schematic yet' claim
- **Issue #281** (closed): main is red: T1 item-9 attestation envelope stale after harness/corners/runner edits (t1-signoff failing on main)
- **Issue #260** (closed): Two gen_comparator.py README pointers name headings layout/README.md does not have (:181 "LVS signoff", :234 "still not claimed")
- **Issue #249** (closed): manifests/README.md calls integrator-view's GDS and area 'not yet produced'; both now carry real values
- **Issue #246** (closed): Retire the stale 'target-spec table is DRAFT' claim from five live modules — four rows are ratified and the same files grade against them
- **Issue #245** (closed): Consolidate the klt/klayout toolchain pin: one fact, five Python constants and four CI copies
- **Issue #242** (closed): Retire sim/selftest.sh's stale 'no comparator schematic yet' header: the sim/README.md section it cites already refutes it
- **Issue #237** (closed): Collapse the duplicated deck preambles and record headers in sim/comparator-decision/
- **Issue #236** (closed): Delete gen_comparator.py's retired length_param/width_param LVS rationale — the repo's own negative control refutes it
- **Issue #235** (closed): Consolidate the duplicated axis-spread metric: ladder.py's copy already ignores max_spread_pct_by_axis and hardcodes the baseline
- **Issue #222** (closed): manifests/README.md contradicts the graded report: items 1 and 9 are met, and the item-7 gap is closed upstream
- **Issue #221** (closed): Pilot: input-referred noise (.noise analysis) as a klt sim request

### 2026-11-14

- **PR #251**: docs: Guide document maintenance update
- **PR #223**: docs: Guide document maintenance update
- **PR #238**: refactor(sim): split the comparator-decision driver into sibling experiment modules
- **PR #233**: refactor: bind layout envelope to a scalar GDS path, not a one-element list
- **PR #230**: refactor: route check-artifact-manifests selftest through _gate_common.report_cases
- **PR #228**: sim: express regen decision time as a klt sim crossings request
- **PR #227**: sim: run the kickback klt-sim pilot against the extracted DUT
- **Issue #231** (closed): Simplify scripts/layout-envelope.py: drop the multi-member plumbing for a binding the repo already ratified as single-path
- **Issue #225** (closed): Finish the _gate_common extraction: check-artifact-manifests.py still hand-rolls the selftest tally
- **Issue #224** (closed): Split sim/comparator-decision/run.py (4331 lines) into sibling experiment modules
- **Issue #220** (closed): Pilot: regen (decision time at 50 mV overdrive) as a klt sim request
- **Issue #219** (closed): Pilot: kickback on the extracted netlist as a klt sim request (tt/27 C)

### 2026-11-07

- **PR #215**: ci: build xschem 3.4.7 and re-check the item-1 attestation envelope
- **PR #210**: feat(evidence): attest and cite T1 items 1 and 9
- **Issue #189** (closed): Attest T1 items 1, 9 and 10 once a klt release contains signoff --attest

### 2026-11-06

- **PR #212**: sim: pilot kickback as a klt sim request on the batch fleet
- **Issue #211** (closed): Pilot: express the kickback measurement as a klt sim request and run tt/27 C on the batch fleet

### 2026-11-05

- **PR #208**: fix(layout): widen router metal for klt 0.8.0 via enclosure; retire 0.7.0 side venv
- **Issue #207** (closed): Bump klayout-tools pin 0.7.0 → 0.8.0

### 2026-10-27

- **PR #205**: build: re-measure LVS/ERC/extraction envelopes under klt 0.8.0
- **Issue #204** (closed): Bump klayout-tools pin 0.7.0 → 0.8.0
- **PR #201**: feat: attest T1 item 10 with klt 0.8.0 and gate it in CI

### 2026-10-23

- **PR #199**: feat(sim): store new run evidence in the artifact store, commit only manifest + record
- **Issue #198** (closed): Adopt the common artifact store for sim evidence (manifests in git, bytes via klt artifact)

### 2026-10-20

- **PR #180**: feat: re-pin open_pdks to f6eeac7 via ciel, verify PDK revision from SOURCES
- **Issue #178** (closed): Re-pin open_pdks to f6eeac7 with ciel; verify PDK revision in search (177 part 1)

### 2026-10-17

- **PR #193**: docs: align layout-envelope docstring with single-path GDS binding
- **Issue #191** (closed): layout-envelope.py module docstring still describes a provenance.input.paths set
- **PR #190**: feat: cite T1 item 2 with an artifact-anchored envelope; add item 1/9/10 inventories
- **Issue #186** (closed): Cite T1 items 1, 2, 9 and 10 with artifact-anchored evidence

### 2026-10-14

- **PR #174**: feat(sim): supplemental reverse-polarity regeneration ladder (#170)
- **Issue #170** (closed): Mirror gf180's supplemental reverse-polarity ladder fragment (bench-structure parity, gf180-comparator#158/#166)
- **PR #172**: feat(sim): forward regeneration ladder with gf180 measure names (#171)
- **Issue #171** (closed): Port gf180's forward regeneration ladder bench structure (prerequisite for #170)

### 2026-10-13

- **PR #169**: chore(loom): disable buildGate for now (pre-PR preflight off)

### 2026-10-12

- **PR #166**: fix: drop empty split-artifact tokens in guard heredoc opener scan; close scratch-symlink bypass
- **Issue #164** (closed): Guard telemetry: scratch report write triggers worktree confinement

### 2026-10-11

- **Issue #161** (closed): Auditor guard telemetry: destructive cleanup protection
- **Issue #159** (closed): Simulation cleanup denial: investigate resolved target and preserve worktree confinement
- **Issue #158** (closed): Unresolved scratch deletion: preserve fail-closed guard pending resolver review
- **Issue #157** (closed): Guard telemetry: retain raw-field literal body protection

### 2026-10-10

- **PR #155**: docs: refresh consumer compatibility record after DR-004/DR-005 (#153)
- **Issue #153** (closed): Refresh consumer compatibility record after preamp topology and spec ratification
- **PR #152**: docs: fix stale DR-002-era ratification prose in README
- **Issue #148** (closed): README ratification-status prose is stale (frozen at DR-002); contradicts the spec table
- **PR #151**: ci: run sim/selftest.sh in CI with a cached ngspice 46 build
- **Issue #149** (closed): CI never runs sim/selftest.sh: the harness's corner-sabotage guard is unexercised
- **Issue #145** (closed): Guard telemetry: review unresolved worktree write target
- **Issue #144** (closed): Prevent evidence record collisions from overwriting unpublished simulation runs
- **PR #147**: feat(sim): atomic exclusive-create evidence record reservation (#144)

### 2026-10-09

- **Issue #137** (closed): Guard telemetry: retain scoped stash creation protection
- **Issue #133** (closed): Guard telemetry: PR prose triggers installed-file-write denial
- **Issue #132** (closed): Guard telemetry: retain destructive clean protection
- **PR #139**: ci: enforce append-only sim/ evidence against Git base
- **Issue #138** (closed): Enforce append-only simulation evidence against Git history in CI
- **PR #136**: fix: validate nested pins structure in characterization-envelope (#135)
- **Issue #135** (closed): Validate malformed characterization pin structures before dereferencing fields
- **PR #131**: docs: refresh stale README status (#130)
- **Issue #130** (closed): README status line is stale: says 'just opened, nothing designed yet'
- **PR #129**: feat: install ratification reviewer trees; correct DR-002/003/004 status (#124)
- **Issue #124** (closed): Install ratification/ee-key and ratification/market-key reviewer trees (product#151)
- **PR #126**: feat: pin klt 0.7.0 and restore strict LVS evidence for T1 items 4/11
- **Issue #123** (closed): Upgrade klt to 0.7.0 and restore strict LVS evidence for T1 item 4

