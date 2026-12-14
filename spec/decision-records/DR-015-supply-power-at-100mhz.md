# DR-015: Supply power bound at 100 MHz

- **Status**: ratified
- **Date**: 2026-12-13
- **Decided by**: the operator (2026-12-13), who chose the 100 MHz clock rate and then approved both bounds and the 50 % duty condition.

## Context

DR-002 left the Supply / power row DRAFT at ≤ 50 µW average, because nothing
had been measured and no clock rate was stated. DR-004 then added a static
preamplifier, which draws about 95 µW at 1.8 V in reset alone. The draft bound
therefore cannot be met by the ratified topology at any clock rate. DR-004 left
re-anchoring the row as an operator decision.

The bounds here were chosen **after** measuring the design. They describe what
this topology costs and guard against regressions. They are not an independent
requirement that the design was built to meet.

## Decision

Replace the Supply / power row with:

| | Bound |
|---|---|
| Target | ≤ 750 µW average (7.5 pJ per decision) |
| Stretch | ≤ 500 µW average (5.0 pJ per decision) |

Conditions, all part of the bound:

- 100 MHz clock, 50 % evaluate duty, one decision per period.
- +10 mV differential input about a 0.9 V common mode, 10 fF on each output.
- 1.62 V to 1.98 V supply, over the seven graded PVT corners.
- Average over complete settled periods, as `run.py power` computes it.
- Graded on the extracted netlist. The schematic figure is reported beside it.

## Evidence

Average power in µW, ngspice 47, 10 ns period, 50 % duty, +10 mV, 10 fF. Each
figure links to its record. All 16 points pass their self-checks.

| Corner | Supply | Extracted | Schematic |
|---|---|---:|---:|
| `ss`/-40 °C | 1.98 V | [463.3](../../sim/comparator-decision/records/20261214-071749-df5881a.md) | [671.6](../../sim/comparator-decision/records/20261214-071815-df5881a.md) |
| `fs`/-40 °C | 1.98 V | [452.2](../../sim/comparator-decision/records/20261214-071804-df5881a.md) | [651.8](../../sim/comparator-decision/records/20261214-071829-df5881a.md) |
| `tt`/27 °C | 1.98 V | [414.2](../../sim/comparator-decision/records/20261214-071745-df5881a.md) | [550.7](../../sim/comparator-decision/records/20261214-071812-df5881a.md) |
| `sf`/-40 °C | 1.98 V | [400.5](../../sim/comparator-decision/records/20261214-071757-df5881a.md) | [512.1](../../sim/comparator-decision/records/20261214-071822-df5881a.md) |
| `fs`/125 °C | 1.98 V | [396.3](../../sim/comparator-decision/records/20261214-071808-df5881a.md) | [511.1](../../sim/comparator-decision/records/20261214-071833-df5881a.md) |
| `sf`/125 °C | 1.98 V | [388.1](../../sim/comparator-decision/records/20261214-071801-df5881a.md) | [487.2](../../sim/comparator-decision/records/20261214-071826-df5881a.md) |
| `ff`/125 °C | 1.98 V | [372.8](../../sim/comparator-decision/records/20261214-071753-df5881a.md) | [462.8](../../sim/comparator-decision/records/20261214-071819-df5881a.md) |
| `tt`/27 °C | 1.8 V | [297.1](../../sim/comparator-decision/records/20261214-071836-df5881a.md) | [377.3](../../sim/comparator-decision/records/20261124-014428-353e129.md) |
| `tt`/27 °C | 1.62 V | [204.9](../../sim/comparator-decision/records/20261214-071840-df5881a.md) | [247.7](../../sim/comparator-decision/records/20261124-014632-353e129.md) |

The worst case at both stages is `ss`/−40 °C at 1.98 V. A local 45-point grid per
netlist (five process corners, −40/27/125 °C, three supplies) found no higher
point. It is exploratory and not committed.

## Sensitivity

Exploratory runs on ngspice 46 at the worst corner (`ss`/−40 °C, 1.98 V). They
are not committed records.

| Condition changed | Extracted (µW) | Schematic (µW) |
|---|---:|---:|
| None | 463 | 672 |
| Input 1 mV | 510 | 733 |
| Input 50 mV | 349 | 439 |
| Input 200 mV | 173 | 177 |
| Load 50 fF | 472 | 681 |
| Duty 30 % | 321 | 440 |
| Duty 70 % | 610 | 914 |
| Supply-net series R removed | 473 | n/a |
| All interconnect series R removed | 663 | n/a |

Output load barely matters. Duty matters most: at 70 % the schematic exceeds
the target. The latch keeps drawing current for as long as the clock is high.

The last two rows explain why the extracted circuit draws less than the
schematic. The modelled wire resistance limits the latch current, mostly on
signal nets. `klt extract` lumps it per device terminal, so the extracted
figure is only as good as that model.

## Alternatives considered

- **Keep ≤ 50 µW.** The preamplifier's reset current alone exceeds it. Meeting
  it needs a different topology, which would reopen kickback (DR-004).
- **State energy per decision only.** The static current makes energy depend on
  the period, so the figure would still need a clock rate.
- **Set the target near the extracted worst case (about 500 µW).** The schematic
  exceeds it, and the extracted figure is lower only because of the modelled
  wire resistance. If that model overstates the resistance, the true figure
  moves towards the schematic one. The target clears both, and 500 µW becomes
  the stretch.

## Spec lines affected

`README.md` target-spec table, Supply / power row: status DRAFT / OPEN to
RATIFIED, with the bounds and conditions above. No other row changes.

## Consequences

- T1 item 5 can close its declared `power` gap once a `klt sim` power report
  carries this bound. The README row, the manifest and the characterization
  report change in that follow-up, not here.
- The target is 15 times the draft figure. An integrator comparing this
  block with a dynamic comparator should expect that cost, which pays for the
  low kickback.
- Use at a higher duty cycle is outside the bound. Returning the clock low soon
  after the decision lowers power.
- No distributed-resistance extraction has been run. If one is run and the
  extracted power rises, this row must be graded again. The stretch could fail;
  the schematic worst case suggests the target would hold.
