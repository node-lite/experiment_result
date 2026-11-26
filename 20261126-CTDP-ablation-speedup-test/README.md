# 20261126-CTDP-ablation-speedup-test

CTDP 单模块实验目录，包含串行版（v1）与流水线版（v2）两轮交付。

- [v1-notpipelined/](v1-notpipelined/)：CTDP standalone Pilot（B0/B1/B2/M，10 profiles × 2 轮，1 次独立运行）的全部报告、原始记录、代码与图。
- [v2/](v2/)：CTDP Pipelined Pilot（P0/P1/P2/P3/P4，8 profiles、30 个真实 SWE-smith 任务、单 seed；P5 与 Full 未运行，状态 PARTIAL）。主报告见 [v2/final_report.md](v2/final_report.md)。

相关目录：

- [../20261126-components-speedup-test/](../20261126-components-speedup-test/)：Resource Graph + CostDB Pilot
