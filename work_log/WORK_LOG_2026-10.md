# Work Log Archive — 2026-10

Sections moved byte-for-byte from [WORK_LOG.md](../WORK_LOG.md) by `loom-daemon work-docs archive`.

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

### 2026-10-04

- **PR #121**: docs: add erratum for kickback records' hardcoded tt/27C corner prose
- **Issue #75** (closed): Kickback evidence writer hardcodes 'tt/27C' corner prose into every non-tt record it writes

### 2026-10-03

- **PR #120**: chore(sim): remove dead ratified_oat_grid and unused measure.py surface
- **Issue #70** (closed): Remove port-ahead dead harness code: run_klt_yield(), ratified_oat_grid(), PROCESS_CORNERS

### 2026-10-02

- **PR #119**: feat: classify decision polarity and bisect decision-referred offset
- **PR #118**: docs: correct stale no-schematic claims in sim/harness docstrings
- **Issue #99** (closed): Two sim/harness docstrings still claim 'there is no comparator schematic yet' — design/comparator.sch landed in #25
- **Issue #66** (closed): sim: quantify the layout-induced systematic offset and the sub-20 mV decision-polarity asymmetry post-layout surfaced
