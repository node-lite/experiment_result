# Reproduction

```bash
cd /mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined_reuse
python3 run_reuse.py --methods P3-R,P6 --tasks 3
python3 run_reuse.py --methods P0-R,P2-R,P3-R,P6
python3 analyze_reuse.py
/mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python figures_reuse.py
python3 report_reuse.py
python3 export_reuse.py
```

P5-R/Full not run. All methods use prepared-view reuse; see final_report.md.
