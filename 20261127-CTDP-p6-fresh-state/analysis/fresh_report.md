# CTDP P6：严格空状态 / 完整成本 Pilot

Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。每个 method 独立运行，开始时 **无任何包缓存 / 无 CAS / 无 view**；需要的包全部从公网下载。

> 本报告修正上一轮的口径错误：上一轮 P6/P3-R 使用了预置 CTDP CAS，没有重新下载；本轮 P3-R/P6 都从空 `ctdp-out` 开始跑完整 discover/resolve/normalize/aggregate/prefetch/warm-cache/validate，P0-R/P2-R 从空 native cache + 空 HOME 开始走公网。

## 1. 严格空状态

| Method | 起始状态 | 下载 | CTDP prep |
|---|---|---|---|
| P0-R | 空 HOME / 空 native cache / 空 view | 公网 npm/yarn/bun | 无 |
| P2-R | 空 HOME / 空 native cache / 空 view | 公网 | 无 |
| P3-R | 空 HOME / 空 native cache / 空 view / **空 ctdp-out** | 公网 + CTDP prefetch | discover..validate |
| P6 | 空 HOME / 空 native cache / 空 view / **空 ctdp-out** | 公网 + CTDP prefetch | discover..validate |

每个 method 使用独立目录，互不共享 cache/CAS/view。

## 2. 完整成本主表

| Method | Prep (s) | Online (s) | **Full (s)** | TTFE | View prep | Attach | Wait | Test | Valid | Hits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P0-R | 0.0 | 358.8 | **358.8** | 20.4 | 236.0 | 32.0 | 0.0 | 69.7 | 30/30 | 22/30 |
| P2-R | 0.0 | 246.9 | **246.9** | 22.8 | 264.1 | 39.8 | 92.2 | 69.6 | 30/30 | 29/30 |
| P3-R | 326.7 | 253.8 | **580.5** | 136.4 | 253.4 | 30.4 | 0.0 | 67.4 | 30/30 | 30/30 |
| P6 | 309.7 | 239.5 | **549.2** | 19.7 | 241.0 | 35.7 | 94.4 | 68.0 | 30/30 | 29/30 |

## 3. 加速

| Comparison | Full speedup | Online speedup | Full Δ |
|---|---:|---:|---:|
| P6 vs P3-R | 1.06× | 1.06× | 31.2 s |
| P6 vs P2-R | 0.45× | 1.03× | -302.3 s |
| P6 vs P0-R | 0.65× | 1.50× | -190.4 s |
| P2-R vs P0-R | 1.45× | 1.45× | 111.8 s |

> 注意方向：`P6 vs P2-R` 的 full_speedup = 246.9/549.2 = 0.45，表示 P2-R 的完整成本是 P6 的 0.45 倍，即 **P2-R 快 2.22×**。

## 4. CTDP 完整准备拆解

| Run | discover | resolve | normalize | aggregate | prefetch | warm-cache | validate | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P3-R | 8.0 | 11.8 | 0.6 | 0.5 | 216.6 | 31.5 | 57.6 | **326.7** |
| P6 | 10.7 | 11.8 | 0.5 | 0.5 | 197.4 | 30.4 | 58.4 | **309.7** |

## 5. 结论

- **完整成本最优是 P2-R：246.9 s**；P0-R 358.8 s；P6 549.2 s；P3-R 580.5 s。
- **P6 完整成本比 P2-R 慢 2.22×，比 P0-R 慢 1.53×**；P6 只在“在线 view + 任务”这一段比 P2-R 快约 3.1%（239.5 vs 246.9），但 309.7 s 的 CTDP 完整准备完全吃掉这点收益。
- **P6 vs P3-R**：完整成本 549.2 vs 580.5，P6 快 5.7%；在线 239.5 vs 253.8，快 6.0%。这是 pipeline 在 view reuse 之上的真实增量，但远不足以弥补相对 native 的 prep。
- **P6 不是全面最优**：TTFE 19.7 s 优于 P2-R 22.8 s，在线 239.5 s 也略优于 P2-R 246.9 s；但 full cost、prep、view wait 都输给 P2-R/P0-R。
- 所有 run 30/30 valid；P6 view 命中 29/30；view 存储约 3.01 GB。

## 6. 限制

- 8 profiles / 30 tasks / 单 seed；不是 64/500/3 seeds。
- 任务执行仍是 F2P 目标测试（约 68 s 总测试），不是完整 SWE 任务。
- P0-R/P2-R 的下载由 per-run native cache 承担；没有逐字节网络计量，但 cache/HOME 从空开始，且 cache 约 1.3 GB。
- P3-R/P6 的 CTDP prep 有逐 stage 网络字节记录（prefetch 约 1 GB）；P5-R 未运行；无 cgroup/带宽限制。
- 单次运行，prefetch/warm-cache 有测量波动（P3 326.7 vs P6 309.7）。
