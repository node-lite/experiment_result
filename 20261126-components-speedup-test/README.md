# 20261126-components-speedup-test

Resource Graph 与 CostDB 两个组件的单模块加速实验（2026-11-26）。

- 状态：**PILOT ONLY / PARTIAL**。8 profiles × 30 个真实 SWE-smith 任务 × 1 seed，dependency-view 容量 2；Full（64 profiles / 500 tasks / 3 seeds / 100 pairs × 3 repeats）未执行。
- 完整回答：[ANSWER.md](ANSWER.md)
- 主报告：[final_report.md](final_report.md)
- 简表：[pilot_summary.md](pilot_summary.md)
- 表：[analysis/](analysis/)（rg_results / scheduler_results / ablation_main_results / module_speedups / predicted_vs_actual）
- 原始记录：`task_runs.jsonl`、`transition_runs.jsonl`、`scheduler_decisions.jsonl`、`batch_runs.jsonl`、`action_spans.jsonl`、`raw/`
- 图：`figures/`；代码：`code/`；日志归档：`logs/runner_logs.tar.gz`
- 复现：[reproduction.md](reproduction.md)

> CTDP 单模块结果在同级目录 [../20261126-CTDP-ablation-speedup-test](../20261126-CTDP-ablation-speedup-test/)，CTDP Pipelined 结果在 [../ctdp_pipelined](../ctdp_pipelined/)；本目录只承载 Resource Graph 与 CostDB。
