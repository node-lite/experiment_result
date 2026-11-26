# CTDP Pipelined Pilot（v2）

按 `CTDP_Pipelined_Experiment_Plan_CN.md` 执行的流水线版 Pilot（P0–P4）。

- 状态：**PARTIAL（Pilot only）**。8 profiles、30 个真实 SWE-smith 任务、单 seed；P5（Shared Registry Proxy Pipelined）与 Full 未运行。
- 主报告：[final_report.md](final_report.md)
- 范围声明：CTDP CAS 为预置公共 artifact store；本轮验证 cache materialization / install 层的流水线重叠，不是公网 artifact 下载流水线。
- 原始事件：`task_runs.jsonl`、`stage_events.jsonl`、`artifact_events.jsonl`、`prefetch_decisions.jsonl`、`run_summary.jsonl`
- 表：`analysis/pilot_main_results.csv`、`analysis/speedup.csv`、`analysis/overlap_summary.csv`
- 图：`figures/timeline.png`、`figures/cumulative_tasks.png`
- 代码：`code/run_pip.py`、`code/pip_lib.py`、`code/analyze_pip.py`

## 关键结果

| Method | TTFE | Makespan | Valid |
|---|---:|---:|---:|
| P0 Native Demand | 15.6 s | 580.0 s | 30/30 |
| P1 Native Eager | 111.9 s | 651.7 s | 30/30 |
| P2 Native Pipelined | 13.9 s | 624.2 s | 30/30 |
| P3 CTDP Eager | 95.0 s | 639.3 s | 30/30 |
| P4 CTDP Pipelined | 12.0 s | 582.4 s | 30/30 |
| P5 Shared Proxy | NOT RUN | — | — |

P4 vs P3：TTFE `7.92×`、makespan `1.10×`；P4 vs P0：makespan `1.00×`（未超过按需缓存）。
