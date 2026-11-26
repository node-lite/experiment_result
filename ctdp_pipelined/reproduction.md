# Reproduction

```bash
cd /mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined
# smoke
python3 run_pip.py --methods P3,P4 --tasks 3
# pilot
python3 run_pip.py --methods P0,P1,P2,P3,P4
# analysis
python3 analyze_pip.py
/mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python figures_pip.py
python3 report_pip.py
python3 export_pip.py
```

P5（Verdaccio）与 Full 未运行，见 run_config.json。
