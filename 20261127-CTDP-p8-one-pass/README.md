# P8：下载到 CAS + 安装 view 一遍完成

严格空状态；本地 caching registry proxy，install 时首次拉公网并写 CAS，同一次 install 生成 view。

- 主报告：[p8_report.md](analysis/p8_report.md)
- Full：P8 251.6 s；P2-R 246.9 s（P2 快 1.9%）；P0-R 358.8 s；P7 384.2 s；P6 549.2 s。
- P8 是当前最好的 CTDP 变体，但仍未超过 P2-R。
