#!/usr/bin/env bash
#
# power-batch.sh — the DR-015 supply-power points, all in ONE batch job.
#
# run-batch.sh is one run.py invocation per shard, and one shard is one Spot
# machine. `run.py power` takes seconds per point, so this loops the points in
# a single job instead. Each point still writes its own record.
#
# Points: the seven graded PVT corners at 1.98 V (the top of the supply range,
# where power peaks) on both DUTs, plus the extracted DUT at tt/27C over the
# supply range.
#
# Submit, from a clean checkout at the commit to attribute:
#
#   <2am-checkout>/infra/aws/repo-script-submit.py \
#       --source-dir <this checkout> \
#       --script sim/comparator-decision/power-batch.sh \
#       --output sim/comparator-decision/records \
#       --output sim/comparator-decision/corners \
#       --output sim/comparator-decision/netlist-snapshots \
#       --image-profile sim --wait-for-capacity 600 --out <scratch>/collected
#
# Exit status: 0 if every point passed its self-checks, 1 otherwise.

set -uo pipefail

[ -f sim/comparator-decision/run.py ] || {
    echo "power-batch.sh: not run from the source root (cwd=$(pwd))" >&2
    exit 2
}
export SIM_NGSPICE_TIMEOUT_S="${SIM_NGSPICE_TIMEOUT_S:-900}"

rc=0
point() {
    echo "== $1 $2 $3C $4V"
    python3 sim/comparator-decision/run.py power --record \
        --dut "$1" --corner "$2" --temp "$3" --vdd "$4" || rc=1
}
for dut in extracted schematic; do
    for pvt in "tt 27" "ss -40" "ff 125" "sf -40" "sf 125" "fs -40" "fs 125"; do
        read -r corner temp <<<"$pvt"
        point "$dut" "$corner" "$temp" 1.98
    done
done
point extracted tt 27 1.8
point extracted tt 27 1.62
exit "$rc"
