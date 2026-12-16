# sim/ — harness and evidence-record format

This directory holds the simulation harness (`sim/harness/`, driven by
`sim/run_corners.py` and `sim/monte_carlo.py`), the testbenches it runs, and
the results those runs produce.

Results are **append-only evidence**: once a record is written it is never
edited or deleted. A re-run — even one that corrects a mistake — mints a new
record with a new ID; a correction references the record it supersedes rather
than overwriting it in place.

This convention exists because `CLAUDE.md` commits this repo to two rules that
need a concrete schema to be enforceable:

- **Verification is the product.** No claim without a testbench. PVT corners
  on every recorded result (see "Corner matrix run" below).
- **`sim/` results are append-only evidence.** Re-runs get new records;
  records are never edited or deleted.

## Provenance

Per `spec/porting-plan.md`'s "Next steps" item 2, this harness is **ported
from `2AMLogic/sky130-sar-adc` rather than designed from scratch** (issue
#8) — that repo targets the identical PDK (sky130), so the port needed no
adaptation beyond docstrings/comments (no CDAC/sequencer-specific code
existed to strip; every module was already PDK/ADC-generic).

| Piece | Ported from | Commit |
| --- | --- | --- |
| `sim/harness/*.py` (all 11 modules), `sim/run_corners.py`, `sim/monte_carlo.py`, `sim/toolchain.json`, `sim/env.sh`, `sim/spiceinit`, `sim/pdk.json`, `sim/selftest.sh`, `sim/tests/test_harness.py`, `sim/harness-corner-smoke/`, `sim/mc-smoke/` | `2AMLogic/sky130-sar-adc` `sim/` | `b80c144efbf467a586f728726cabb25c1eb5a1f2` |

That repo's own harness is itself ported/adapted from two further sources,
credited there and carried forward here for the complete citation trail:

| Piece | Ultimate origin | Commit |
| --- | --- | --- |
| Record format, `<record-id>` / `<corner-id>` schemes, append-only + `Supersedes` semantics, `sim/harness/` module split, `sim/toolchain.json` pin-check convention, `sim/env.sh` | `2AMLogic/gf180-sar-adc` `sim/` | `f613571aee5b80eff1eea37bdce9dfc88c5cf396` |
| sky130 PDK plumbing: `sim/pdk.json` schema, `sim/spiceinit` (byte-identical), `sim/xschemrc` template | `2AMLogic/sky130-bandgap` `sim/` | `1f04e8524cc2d8c2c7154773749b1b2d3be2ce64` |

Every ported `sim/harness/*.py` module carries its own per-file provenance
docstring citing the exact sky130-sar-adc commit above (issue #8's own
requirement), in addition to this table.

Divergences from `sky130-sar-adc`'s harness, each deliberate:

1. **`run_klt_yield()` (in `sim/harness/evidence.py`) has no caller yet.**
   It ported ahead of a caller existing so a future statistical-row
   experiment driver here does not need a second port pass; it is inert
   until one exists.
2. **`sim/harness/record.py` (issue #240) has no upstream counterpart.**
   The two runners' `write_evidence()` bodies and the two CLIs' fail-closed
   preflight/stored-error handlers were byte-for-byte copies of each other
   (porting residue); they are extracted into shared `begin_record()` /
   `finalize_record()` / `record_preflight()` / `store_record_fail_closed()`
   helpers so a record header, environment block, footer attribution or
   refusal message can only change in one place. Emitted record text is
   byte-identical to the pre-extraction copies (goldens pinned in
   `sim/tests/test_harness.py`), and the `free_record_id()` + `store_run()`
   reservation strategy is kept verbatim — it is a documented alternative
   to `evidence.reserve_record()` + `publish_record()` for the
   artifact-store path, not a stale copy of it.

## Quick start

```sh
python3 sim/run_corners.py --check-env        # toolchain + PDK pin check
python3 sim/run_corners.py --list             # available experiments
source sim/env.sh                             # export PDK_ROOT / PDK

python3 sim/run_corners.py <experiment> --record     # raw outputs -> artifact store (see "Stored evidence")
python3 sim/monte_carlo.py  <experiment> --seed 1 --n 100 --record

sim/selftest.sh                               # the harness acceptance test (one command)
```

`--check-env` distinguishes its failure modes on purpose: exit **3** means a
tool or the PDK is simply *missing* (skippable on an unbootstrapped machine),
exit **1** means everything is installed but a pinned version *drifted* — a
real problem, because results from a drifted toolchain are not comparable with
the records already in this directory.

**Verified in this repo's own bootstrap run (issue #8):** `sim/selftest.sh`
passes end to end (unit tests, environment check, the PVT corner run, the
Monte Carlo run and its negative control, and the `--sabotage-corners`
negative control) against `ngspice-46`, `xschem 3.4.7`, and the pinned
`open_pdks` commit below — see `sim/harness-corner-smoke/records/` and
`sim/mc-smoke/records/` for the resulting evidence records.

## Harness self-test experiments

Two of the experiment directories here are **harness proofs, not design
claims**, and neither will ever substantiate a spec row:

- **`harness-corner-smoke/`** — an ideal resistive divider (PVT-invariant
  control) plus a diode-connected `nfet_01v8` at a fixed 10 µA bias
  (process/temperature-sensitive probe). Its per-axis sensitivity checks prove
  the corner runner actually switches the `.lib` process-corner section, the
  `.temp` card, and `vdd_val` — independently, so a bug on one axis cannot
  hide behind a pass on another.
- **`mc-smoke/`** — one small diode-connected `nfet_01v8`, drawn N times at
  the `tt_mm` local-mismatch corner, with N deterministic draws at the plain
  `tt` corner as the negative control.

They exist because issue #8 stands the harness up *before* any comparator
schematic exists. `sim/comparator-decision/` (issue #9) has since landed
alongside them, and **since issue #24 it exercises this repo's own
`design/comparator.sch`** — its `testbench/comparator_core.spice` is a
generated artifact of that schematic, produced by `./design/netlist.sh`,
not the ported placeholder the plumbing was first stood up against. Each
record's `Netlist provenance` field is what tells the two generations apart
— `schematic, placeholder (...)` for the issue-#9 placeholder versus
`schematic-derived (design/comparator.sch -> ./design/netlist.sh -> ...)`
for this repo's own design (see `sim/comparator-decision/README.md`, which
also documents the post-layout `--dut extracted` provenance added in issue
#57). What is still true of it is that it is a bespoke driver, reusing
`sim/harness/{pdk,toolchain,evidence,corners}.py` directly rather than
`sim/run_corners.py` / `sim/monte_carlo.py` (a dynamic latched comparator
has no static `.op` operating point during regeneration — see that
experiment's `run.py` module docstring for the full argument).
`harness-corner-smoke/` and `mc-smoke/` stay as the regression that proves
the *harness's own* PVT/MC plumbing still works, independent of whichever
DUT `sim/comparator-decision/` currently exercises.

## Directory / naming convention

```
sim/
  <experiment-slug>/                 # e.g. harness-corner-smoke, mc-smoke,
                                     # comparator-decision (issue #9 --
                                     # design/comparator.sch DUT since #24,
                                     # own bespoke run.py)
    testbench/
      tb.json                        # manifest: netlist fragment, PVT axes,
                                     # measurements, checks
      <fragment>.spice               # SPICE fragment (devices/sources only)
    netlist-snapshots/
      <record-id>.spice              # frozen DUT netlist used for this record
    corners/
      <record-id>/
        <corner-id>.log              # raw ngspice output per PVT point
    mc-draws/
      <record-id>/
        draw_<i>_seed<n>.log         # raw ngspice output per Monte Carlo draw
        negctrl_<i>_seed<n>.log      # ... and per negative-control draw
    pilots/
      klt-pilot-<slug>-<date>.md     # unratified pilot notes (prose commentary)
    records/
      <record-id>.md                 # append-only summary record
```

- **`<experiment-slug>`** — short kebab-case name for *what is being
  verified*, one directory per distinct claim, not per run.
- **`<record-id>`** — `<YYYYMMDD>-<HHMMSS>-<short-git-sha>`, e.g.
  `20260909-054846-0b160a2`. Minted by `sim/harness/evidence.py`. The same
  `<record-id>` ties together the netlist snapshot, the raw logs, and the
  summary record for one run.
- **`<corner-id>`** — `<process>_<temp>c_<supply>v`, e.g. `ss_-40c_1.62v`,
  `tt_27c_1.80v`.
- **`pilots/`** — prose pilot notes (e.g. the `klt-pilot-*.md` route
  investigations): commentary that declares itself *not* a ratified record,
  carrying no `Record ID` and no graded corner set. They sit outside the
  append-only protected scope and may be corrected in place (DR-010). New
  pilot notes are written here, not under `records/`.
- **`testbench/`** is *not* versioned per record; it holds the current
  testbench. If it changes in a way that affects comparability across records,
  say so in the new record's note. (The per-record `netlist-snapshots/` copy
  and the netlist SHA-256 stamped into every record are what make a stale
  comparison detectable.)

### `tb.json` manifest

```jsonc
{
  "name": "<experiment-slug>",
  "description": "...",
  "claim": "top-level README's target-spec table — <row> (or: None — harness self-test)",
  "netlist_fragment": "<fragment>.spice",
  "nominal_supply_v": 1.8,          // stated per testbench, never in harness code
  "supply_tolerance": 0.10,
  "temperatures_c": [-40, 27, 125],
  "process_corners": ["tt", "ss", "ff", "sf", "fs"],
  "measure": { "<name>": "<ngspice expression>" },
  "checks": {
    "<name>": {
      "min": 0.3, "max": 1.2,
      "min_spread_pct_by_axis": { "process": 1.0, "temperature": 3.0 },
      "max_spread_pct_by_axis": { "supply": 0.001 },
      "description": "why this check exists"
    }
  }
}
```

The fragment is a plain SPICE deck fragment (devices and sources only) that
refers to `{vdd_val}` for its supply. The harness prepends the `.lib` corner
include, `.temp`, `.param vdd_val`, and (for Monte Carlo) `.option rndseed`,
and appends the `.control`/`let`/`print` block built from `measure`.

`min_spread_pct_by_axis` is this harness's sharpest tool and deserves a note:
it asserts a measurement *must* move by at least some amount along a given PVT
axis. That is what catches the failure mode a corner runner is most prone to —
silently simulating typical everywhere while printing a plausible-looking
table. `sim/selftest.sh` stage 4 exercises exactly this (see below).

### Corner-grid shape (one-at-a-time, not full factorial)

`sim/run_corners.py` runs a baseline point plus, for each axis in turn, every
other value on that axis with the remaining two axes held at baseline. This is
precisely the set the per-axis sensitivity computation consumes, and a single
ngspice invocation against sky130's combined model library costs ~15–20 s on
the reference toolchain (library load dominates, not the simulation). A record
therefore states 9 points where a full grid would state 45, at no loss of
per-axis signal (verified empirically in this repo's own bootstrap run —
`sim/harness-corner-smoke/records/`). A record whose claim genuinely needs
corner *interactions* (e.g. worst-case ss/−40 °C/low-supply simultaneously)
must say so and run those points explicitly — the OAT default is a cost
choice, not a statement that interactions do not exist.

## Summary record format

Each run writes one `records/<record-id>.md`. All records carry the base
fields.

### Base fields

- **Record ID** — matches the filename and the `netlist-snapshots/` /
  `corners/` / `mc-draws/` subdirectory names.
- **Claim** — which spec parameter/line this record substantiates (a row in
  the top-level README's target-spec table), or an explicit "None — harness
  self-test". A claim naming a row states that row's ratification status (see
  `spec/README.md`); a value that is not ratified is never quoted as if settled.
- **Netlist provenance** — `schematic` (`design/...`) or `extracted`
  (post-layout, `layout/...`).
- **Corner matrix run** — the explicit (process, temperature, supply) points
  actually executed, with a count.
- **Statistical convention** — for Monte Carlo records; see below.
- **Result** — per-corner pass/fail plus an overall verdict.
- **Environment** — PDK variant + resolved open_pdks commit, ngspice version,
  harness version, git commit + branch + **dirty flag**, and the DUT netlist's
  **SHA-256**. Written by `sim/harness/evidence.py`; a record produced from a
  dirty tree says so rather than pretending otherwise.
- **Supersedes** — the prior `<record-id>` this record replaces, or `(none)`.

#### Subset-corner justification

A record may legitimately run fewer than the full matrix (a mismatch
distribution at nominal PVT only, a bounded sweep to keep runtime tractable).
That is allowed, but the record must **state which corners ran and why the
rest were omitted**. An unexplained subset is not a valid record.

#### Correction-supersession vs distinct-claim

`Supersedes` is only for a record that **replaces** a prior result for the
*same claim* (a correction, or a schematic → extracted re-run). A record
testing a *different* claim about the same DUT leaves `Supersedes` empty, even
when the two are closely related.

## Monte Carlo records

`sim/monte_carlo.py` writes a record that additionally states:

- **Statistical convention** — the mismatch corner used (`<corner>_mm`), the
  **sample count N**, the **base seed** (draws use `seed, seed+1, …,
  seed+N−1`, so the exact draw set is reconstructible), and the fixed PVT
  point the draws were taken at.
- **Distributions** — per measurement: N, mean, stdev, min, max. A
  distribution, not a corner point.
- **Negative control** — N draws at the *plain* (non-`_mm`) corner with the
  same seed sequence, which must reproduce every measurement **exactly**
  (stdev == 0).

The negative control is the load-bearing part. sky130's per-instance mismatch
is gated by `MC_MM_SWITCH`, entered through the `_mm` `.lib` sections; at a
plain corner the `AGAUSS()` terms inside the device subcircuits are disabled,
so `rndseed` has no effect at all. A nonzero negative-control stdev therefore
means either mismatch leaked into the disabled corner or the measurement is
seed-sensitive for some unrelated reason — either way the accompanying
distribution is not trustworthy and the record is marked FAIL. Conversely a
zero-stdev control alongside a nonzero-stdev `_mm` distribution is direct
evidence that the spread reported is device mismatch and not harness noise
(exactly what `sim/mc-smoke/records/` shows).

## Extracted vs schematic semantics

**Netlist provenance** states `schematic` or `extracted`. A post-layout
extracted re-run of an existing claim lives in the *same* experiment directory
with its own `<record-id>`, `Netlist provenance: extracted`, and a
`Supersedes` field, carrying the schematic-vs-extracted delta in its Result
section. The extracted record **appends alongside** the schematic one; it
never replaces or edits it.

## Stored evidence (artifact store)

Since issue #198, **new** runs do not commit raw outputs. `--record` (corner
and Monte Carlo runners) and `sim/run_store_evidence.py` (any other campaign)
stage the raw bytes -- per-corner / per-draw ngspice logs and the netlist
snapshot -- in the git-ignored `sim/.work/<bench>/<record-id>/` tree, put them
in the fleet artifact store with `klt artifact put`, and commit exactly two
things: `manifests/artifacts/<bench>-<record-id>.manifest.json` (every `uri`
is `artifact:<key>`; see `manifests/artifacts/README.md`) and the Markdown
record `sim/<bench>/records/<record-id>.md`, which gains a "Stored evidence"
table (name, size, sha256 per object). Evidence bytes are private, manifests
are public. History is not rewritten: evidence committed before this change
stays where it is, and the append-only rule above is unchanged.

- **Fail closed.** `$KLT_ARTIFACT_BROKER` unset, no `klt artifact put`, a `klt`
  older than klayout-tools `7e3561f`, or an unreachable/refusing broker exits
  **10** *before* any simulation runs; a failure while storing exits 10 with
  nothing written under `manifests/` or `sim/<bench>/`. There is no fallback
  that commits the bytes. Staged bytes stay in `sim/.work/` so the run is not
  lost.
- **Verify.** `klt artifact verify <manifest>` fetches every object through
  the broker and re-hashes it. Needs `$KLT_ARTIFACT_BROKER`.
- **CI.** `python3 scripts/check-artifact-manifests.py check --tree <sha>`
  (schema, `artifact:` uris only, fails if a stored object's bytes are also
  tracked; `selftest` carries the negative controls). CI cannot reach the
  broker, so it does **not** hash-verify the bytes.
- **Characterization report.** `scripts/characterization-envelope.py` pins
  committed paths by byte hash. New records are still committed Markdown under
  `records/`, so they are indexed and pinned as before; the raw logs they
  summarize are cited through the record's manifest, never as an Evidence index
  row.
- **Grids.** Multi-corner and Monte Carlo grids go through `klt sim` (batch
  fleet) rather than a hand-launched loop; stage its outputs and store them with
  `sim/run_store_evidence.py`.

## Append-only rule

`records/*.md` are never edited or deleted after creation, and neither are the
raw logs under `corners/` / `mc-draws/` or the snapshots under
`netlist-snapshots/`. This applies even to typo fixes: the append-only
guarantee is what makes `sim/` usable as an evidence trail, and "just fixing"
a record in place defeats it. Note that `.gitignore` carves `*.log` exceptions
for `sim/*/corners/**` and `sim/*/mc-draws/**` precisely so this raw evidence
is committed rather than swept up by the generic log-ignore rule.

Pilot notes are not records. Prose route investigations live under
`pilots/` (see the directory convention above), outside the protected scope,
and may be corrected in place — `records/` holds graded evidence only
(DR-010).

**Enforced at creation time (issue #144).** Writers never pick a record-id
and then write over it. `harness/evidence.py:reserve_record()` claims
`records/<record-id>.md` with an exclusive create (a stub marked
`evidence-reservation`), then requires the netlist snapshot and every
`corners/` / `mc-draws/<record-id>/` directory to be unused (log directories
use a non-idempotent `mkdir`). On a collision (same second and commit, a
concurrent process, or a partially populated namespace) it advances the
timestamp one second -- same `<YYYYMMDD>-<HHMMSS>-<sha>` format -- up to a
bounded number of attempts, then fails with `RecordCollisionError`. Snapshots
and logs are written exclusive-create, and the final record replaces only its
own stub. A leftover stub means an incomplete run: its id stays reserved.
Noise-tran scratch checkpoints (issue #100) are working state and keep their
resume semantics; only final published evidence is covered.

**Enforced in CI (issue #138).** `scripts/check-sim-append-only.py` compares
Git history, not file contents on disk, so re-pinning the envelope cannot hide
an edit. Protected scope: `sim/<slug>/{records,corners,mc-draws,netlist-snapshots}/**`.
A protected path present at the base that is modified, removed, renamed
(rename detection is off, so the old path counts as removed) or changed in
file type/mode fails and is named; new paths pass. Baselines: pull request =
head vs merge-base with the target branch; push to `main` = the event's
`before` vs `after`; manual dispatch has no base and fails unless the
`base_sha` input is given; branch creation (all-zero `before`) or an
unavailable base also fails explicitly. To correct a result, mint a new record
and cite the old one in `Supersedes`. Self-test:
`python3 scripts/check-sim-append-only.py selftest`.

**Waivers (issue #326, DR-011).** A *removal* (never a modification or type
change) of a protected path may be waived by an exact-path entry in
`manifests/append-only-waivers.json` (`decision_record`, `paths`, `base_sha`).
It passes only if the cited record, **as read at the comparison base**, has a
`Status` of `ratified` followed by a space, `(` or end of line AND contains
the waived path as a literal whole token -- not preceded or followed by a
path character, so a longer path such as `.../a.md.bak` does not count
(condition 4, issue #348 -- so a PR can neither ratify its own waiver nor add
the path to the record in the same diff, and a waiver can only cite a record
that names the path as a whole token), and the path's bytes at the base equal those at
`base_sha`; applied waivers are printed on the gate's `ok:` line.
Anything else fails as above. Within that `Status`, the `ratified` token may
be wrapped in matching `*`, `**` or `***` emphasis, as in `**ratified**`, with
the space, `(` or end of line following the closing emphasis, so
`**ratified (round N)**` -- emphasis spanning the token plus its continuation
-- is not accepted (issue #380).

### The one derived artifact, and why the rule does not apply to it

`sim/characterization-report.md` (issue #86) is the aggregated,
per-target-spec-row view of the records above -- the artifact T1 item 8 names,
cited through `manifests/sky130-comparator.json`. It is **not** a record and
the append-only rule does not apply to it: it is *derived*, it holds no
measurement of its own, and it is expected to be rewritten every time a record
it draws on is added or superseded. Its companion
`sim/characterization-envelope.json` holds the SHA-256 pins for the report and
for every artifact its "Evidence index" names;
`scripts/characterization-envelope.py` re-checks them live on every `klt
signoff` run. What that catches is **drift in what the report already leans
on**: an edited report, a modified or deleted record it cites, an index that
has drifted out of step with the pins in either direction, or a record cited
in the report body -- or any artifact cited from a table row inside the
numbered measurement sections, record or not -- but absent from its index.
Any of those renders T1 item 8
`unmet` rather than leaving a stale summary in place. Regenerate with
`python3 scripts/characterization-envelope.py --update`.

What the guard does **not** catch is a record simply being *added*. A new
record under `records/` that the report neither cites nor indexes changes no
pinned hash and trips no check, so the envelope still reports `pass` while
the aggregation quietly stops being current. Since appending records is the
normal activity in `sim/`, that is the common case: **keeping the report
current as new evidence lands is a human obligation, not an enforced one.**
After appending a record that bears on a target-spec row, rewrite
`sim/characterization-report.md` to take it into account and re-run
`--update` -- nothing will fail if you don't.

## The harness acceptance test (`sim/selftest.sh`)

`sim/selftest.sh` is the harness's own gate — the one-command runner this
issue's acceptance criteria ask for:

| Stage | What it proves | Needs PDK? |
| --- | --- | --- |
| 1/4 | `sim/harness/*` unit tests (`sim/tests/`) **plus the pin-freshness gates**: the characterization-envelope selftest + live re-hash and the item-10 attestation-envelope re-check (run under the pinned klt — bare `klt` if it matches `KLT_VERSION`, else a throwaway `uvx --from klayout-tools==<pin> klt`; if neither is available, a loud `SKIP` naming both versions, or a failure under `--require-pdk`) — the same commands t1-signoff.yml runs, so pin drift fails locally instead of only in CI (issue #292) | no |
| 2/4 | toolchain + PDK pin match `sim/toolchain.json` | — |
| 3/4 | `harness-corner-smoke` PVT run and `mc-smoke` Monte Carlo run (incl. its negative control) both pass end to end | yes |
| 4/4 | **negative control**: re-running `harness-corner-smoke` with `--sabotage-corners` (the process-corner `.lib` section forced to `tt`, everything else untouched) must **FAIL** its process-axis sensitivity floor | yes |

CI runs this same unfiltered stage 1/4 discovery, PDK-free, as the
`harness-unit-tests` entry of the item-10 attestation inventory
(`attest/item10.json`), which t1-signoff.yml's "Re-check the item-10
attestation envelope" step re-runs on every signoff event — so the acceptance
test and the gate cannot drift apart, and a failing test stops the signoff job
there (issue #534 retired the standalone step that repeated the discovery
later in the same job). The freshness gates in
stage 1/4 mirror t1-signoff.yml's own envelope steps with the same command
strings; each gate runs to completion even when an earlier one failed, so
drift in several envelopes is reported in one run.

Stage 4 is the one that matters most. Stages 1–3 can all pass while the corner
runner silently simulates typical everywhere — every number would look
plausible and every downstream record would be worthless. Stage 4 is the check
that a pass means something.

On a machine without ngspice or the pinned PDK, stages 3–4 **skip** (exit 0
with a loud SKIP) so headless CI stays useful; `--require-pdk` turns that skip
into a failure, and `--quick` stops after stage 2. A *drifted* toolchain never
skips — it fails.

Stage 2 distinguishes drift from a warning by asking which tool the evidence
depends on. ngspice below the pinned floor, or a different open_pdks commit,
is **fatal**: every number under `sim/` comes out of ngspice reading the PDK
model library, so those make records incomparable. A differing **xschem**
version is a **warning**: xschem only turns a schematic into a netlist, and
each record already pins the exact netlist it ran by SHA-256, so the drift is
reported and recorded without blocking a PVT run.

Runtime: the default run is 17 ngspice invocations, ~5 minutes measured on
this repo's own bootstrap toolchain (`ngspice-46`) and dominated by sky130
model-library load (~15–20 s per invocation, largely independent of the
circuit). `--full` runs the complete corner grid and a larger Monte Carlo N
and is meant as a deliberate periodic deeper pass. On a runner without
ngspice or the PDK it costs seconds.

## PDK / toolchain pins

`sim/pdk.json` pins the sky130 PDK family/variant and the exact `open_pdks`
commit every record is expected to run against; `sim/toolchain.json` pins
the ngspice/xschem/python floors `sim/harness/toolchain.py`'s `check_env()`
checks before any simulation runs. Both are kept identical to
`2AMLogic/sky130-sar-adc`'s and `2AMLogic/sky130-bandgap`'s pins across this
workspace's sky130 canaries, for PVT/model provenance consistency — see each
file's own `notes` / `_comment` field for the full rationale and citation
chain.

## Environment setup

See [`docs/environment-setup.md`](../docs/environment-setup.md) for the
step-by-step ciel/xschem/ngspice bootstrap against the pins above (a dated
toolchain-versions table, the `sim/pdk.json` `install_command`, `sim/env.sh`
usage, and a final `sim/run_corners.py --check-env` verification step).
`sim/pdk.json`'s `install_command` and `sim/toolchain.json`'s pinned versions
remain the authoritative install target; `sim/run_corners.py --check-env`
tells you whether the current machine matches them.
