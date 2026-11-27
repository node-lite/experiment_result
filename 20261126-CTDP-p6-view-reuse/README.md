# CTDP P6：Pipelined + Prepared-View Reuse

Status: **PILOT ONLY / PARTIAL**（8 profiles、30 tasks、单 seed、view capacity 8）。

- 主报告：[final_report.md](final_report.md)
- P6：CTDP Pipelined + view reuse；对照 P0-R（Native Demand + Reuse）、P2-R（Native Pipeline + Reuse）、P3-R（CTDP Eager + Reuse）。
- 关键：旧 P4 582.4 s → P6 223.0 s（2.61×）；P6 vs P3-R makespan 1.08×、TTFE 7.68×；P6 vs P2-R 0.98×（未跑赢原生）。
- P5-R（shared proxy）与 Full 未运行；CAS 预置，见 `final_report.md` 的限制。

## 完整成本（口径 B）

CTDP 8-profile prep = 497.3 s（空 out/CAS 实测）；P6 full = 497.3 + 223.0 = **720.4 s**。Native P2-R = 219.0 s（下载已含），P0-R = 316.0 s。详见 [analysis/full_cost.md](analysis/full_cost.md)。
