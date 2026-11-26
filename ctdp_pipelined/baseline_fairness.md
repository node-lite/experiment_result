# Baseline fairness

- P0/P1/P2 使用原生 PM + 每 run 空原生 cache，走网络。
- P3/P4 使用已有 CTDP CAS 作为公共不可变 artifact store + 本地 registry，准备阶段物化 per-run native cache；不从公网重新下载全部 artifact。
- 因此 P4 相对 P0/P2 的差异同时包含 provider 与 pipeline 两个因素；P3 vs P4 是同一 provider 下的 pipeline 对照。
- P5（Verdaccio/共享 registry proxy）未运行，NOT RUN。
- 无 cgroup/带宽上限；前后台共享同一主机资源。
