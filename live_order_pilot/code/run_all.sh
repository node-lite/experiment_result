#!/bin/bash
set -u
export PATH="$PWD/toolchain/node-v18.20.8-linux-x64/bin:$PATH"
mkdir -p logs
for spec in "1 A" "1 B" "1 C" "2 B" "2 C" "2 A" "3 C" "3 A" "3 B"; do
  set -- $spec
  echo "=== round $1 policy $2 $(date -Iseconds)"
  python3 run_batch.py --round "$1" --policy "$2" --out results > "logs/round$1_$2.log" 2>&1
  echo "exit=$? $(tail -1 "logs/round$1_$2.log")"
done
echo "ALL DONE $(date -Iseconds)"
