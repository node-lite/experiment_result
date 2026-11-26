# Reproduction

## 0. Prerequisites
- Host: `hydu8x5090gpu`, 384 vCPU, Linux x86_64, Python 3.12, Node 18.20.8 / 20.19.5 / 22.23.2.
- CTDP working tree at `/mnt/Data/xingkun/node-lite/CTDP` (commit f735745) and this pilot's `ctdp_only/` workspace.
- PM binaries pinned under `ctdp_only/tools/pm/`: pnpm 9.15.0, yarn 1.22.22, @yarnpkg/cli-dist 3.2.3 / 4.10.3, bun 1.3.7 / 1.2.18.

## 1. CTDP offline preparation (M)
```bash
cd /mnt/Data/xingkun/node-lite/CTDP
OUT=/mnt/Data/xingkun/node-lite/ctdp_only/ctdp-out
./nodelite-deps discover --ids experiments/ctdp_only/pilot_profiles.txt --out $OUT
./nodelite-deps resolve --out $OUT
./nodelite-deps normalize --out $OUT
./nodelite-deps aggregate --out $OUT
./nodelite-deps prefetch --out $OUT --jobs 8
./nodelite-deps warm-cache --out $OUT
./nodelite-deps validate --out $OUT
```
Stage wall/network: `logs/ctdp_prep/stages.jsonl` (copied as `logs/stages.jsonl`).

## 2. Pilot installs
```bash
cd /mnt/Data/xingkun/node-lite/ctdp_only/code
python3 run_pilot.py --run-id pilot-run1 --methods B0,B1,B2,M --rounds 2
```
Outputs: `ctdp_only/install_runs.jsonl`, `preparation_runs.jsonl`, `batches.jsonl`.

## 3. Tables and figures
```bash
cd /mnt/Data/xingkun/node-lite/ctdp_only
python3 code/analyze.py
.venv/bin/python code/figures.py
python3 code/report.py
python3 code/export_deliverable.py
```

## 4. Notes
- Resume is not supported: a new `run_id` resets caches; do not reuse a partially warmed cache as a fresh run.
- `B0` caches are created per task and deleted after; `B1`/`B2`/`M` caches are method-scoped.
- External bytes are HTTP-proxy wire bytes (TLS overhead included); CTDP offline prep bytes are prefetch payload bytes.
