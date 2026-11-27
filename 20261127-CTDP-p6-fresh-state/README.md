# CTDP P6：严格空状态 / 完整成本

每个 method 独立运行，起始无包缓存/CAS/view；P3-R/P6 从空 ctdp-out 跑完整 CTDP prep，P0-R/P2-R 从空 native cache 公网下载。

- 主报告：[fresh_report.md](analysis/fresh_report.md)
- 完整成本：P2-R 246.9 s，P0-R 358.8 s，P6 549.2 s，P3-R 580.5 s；P6 比 P2-R 慢 2.22×。
- P6 不是全面最优；完整成本 P2-R 最优。
- P5/Full 未运行；8 profiles/30 tasks/单 seed。
