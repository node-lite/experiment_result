#!/bin/bash
set -u
cd /mnt/Data/xingkun/node-lite/CTDP
OUT=/mnt/Data/xingkun/node-lite/ctdp_only/ctdp-out
LOG=/mnt/Data/xingkun/node-lite/ctdp_only/logs/ctdp_prep
mkdir -p "$LOG"
net() { awk 'NR>2 && $1 !~ /^lo:/ {rx+=$2; tx+=$10} END {printf "%d %d", rx, tx}' /proc/net/dev; }
run_stage() {
  local stage=$1
  read -r rx0 tx0 < <(net)
  local t0=$(date +%s%N)
  ./nodelite-deps "$stage" --out "$OUT" ${2:-} > "$LOG/$stage.stdout.log" 2> "$LOG/$stage.stderr.log"
  local rc=$?
  local t1=$(date +%s%N)
  read -r rx1 tx1 < <(net)
  echo "{\"stage\":\"$stage\",\"rc\":$rc,\"wall_ms\":$(( (t1-t0)/1000000 )),\"rx_bytes\":$((rx1-rx0)),\"tx_bytes\":$((tx1-tx0))}" >> "$LOG/stages.jsonl"
  echo "$stage rc=$rc wall=$(( (t1-t0)/1000000 ))ms"
  return $rc
}
run_stage discover "--ids /mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_only/pilot_profiles.txt"
run_stage resolve
run_stage normalize
run_stage aggregate
run_stage prefetch "--jobs 8"
run_stage warm-cache
run_stage validate
echo DONE
