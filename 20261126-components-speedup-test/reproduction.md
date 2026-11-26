# Reproduction

## 1. View/context
`views/` 由 `code/prep_views2.py` 生成（真实 CTDP M 安装）；`ctdp-only` 与 `ctdp-async-out` 提供本地 CAS registry。

## 2. Run
```bash
cd /mnt/Data/xingkun/node-lite/rg_cdb/code
python3 precheck_tasks.py
python3 run_experiments.py --seed 20261126 --capacity 2
```

## 3. Analyze
```bash
python3 analyze_rg.py
.venv/bin/python figures_rg.py  # 或 /mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python
python3 report_rg.py
python3 export_rg.py
```

## 4. Limits
Pilot only: 8 profiles, 30 tasks, 1 seed, capacity 2; no 100-pair repeats, 500-task, 3-seed Full.
