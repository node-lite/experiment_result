# P7：CTDP per-profile prefetch + view reuse

严格空状态：空 HOME/native cache/CAS/view；全局仅 metadata prep 25.2 s，per-profile prefetch 在任务期间后台执行。

- 主报告：[p7_report.md](analysis/p7_report.md)
- Full：P7 384.2 s；P2-R 246.9 s（P2 快 1.56×）；P0-R 358.8 s；P6 549.2 s；P3-R 580.5 s。
- P7 比 P6 快 1.43×，但仍未超过 P2-R/P0-R。
