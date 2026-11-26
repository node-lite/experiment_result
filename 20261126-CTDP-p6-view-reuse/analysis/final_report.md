# CTDP Pipelined + Prepared-View Reuse（P6）Pilot 报告

Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实 SWE-smith 任务、单 seed、view capacity 8。

> 范围：本轮唯一改动是“预热产物直接复用”。所有方法（P0-R/P2-R/P3-R/P6）都使用 view reuse，因此不是只让 CTDP 复用。CTDP CAS 仍为预置公共 artifact store；P5-R（共享 proxy）与 Full 未运行。

## 1. 主结果

| Method | Provider / Policy | TTFE ↓ | View prep total | Attach total | Wait total | Test total | Makespan ↓ | Throughput | Valid | View hits/misses | View storage |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P0-R | Native Demand + Reuse | 18.3 | 188.2 | 34.6 | 0.0 | 71.5 | 316.0 | 341.8 | 30/30 | 22/8 | 3.01 GB |
| P2-R | Native Pipeline + Reuse | 17.2 | 203.7 | 35.3 | 75.2 | 71.1 | 219.0 | 493.2 | 30/30 | 29/1 | 3.01 GB |
| P3-R | CTDP Eager + Reuse | 112.4 | 203.7 | 34.6 | 0.0 | 72.1 | 240.9 | 448.4 | 30/30 | 30/0 | 3.01 GB |
| P6 | CTDP Pipeline + Reuse (P6) | 14.6 | 206.2 | 34.0 | 80.8 | 70.4 | 223.0 | 484.2 | 30/30 | 29/1 | 3.01 GB |

### 1.1 相对旧版（无 view reuse）

| Comparison | Old makespan | New makespan | Speedup |
|---|---:|---:|---:|
| P3 (old, no reuse) -> P3-R | 639.3 s | 240.9 s | 2.65× |
| P4 (old, no reuse) -> P6 (reuse) | 582.4 s | 223.0 s | 2.61× |

## 2. 加速

| Comparison | TTFE | Makespan / Full |
|---|---:|---:|
| P6 vs P3-R (pipeline, same CTDP+reuse) | 7.68× | 1.08× |
| P6 vs P2-R (CTDP vs native, both reuse+pipeline) | 1.18× | 0.98× |
| P6 vs P0-R (pipeline+CTDP vs demand+native) | 1.25× | 1.42× |

## 3. 结论（先看这里）

- **View reuse 是量级收益**：旧 P3 639.3 s → P3-R 240.9 s（`2.65×`），旧 P4 582.4 s → P6 223.0 s（`2.61×`）。之前“没效果”的主因就是预热只填 cache、任务还要再 install 一次；去掉重复安装后收益立刻出现。
- **Pipeline 终于有价值**：P6 vs P0-R（按需 + 复用）makespan `1.42×`；P2-R vs P0-R `1.44×`。这说明当预热产物被复用时，把后续 view 准备移到后台可以缩短整批。
- **但 CTDP 没有跑赢原生**：P6 223.0 s vs P2-R 219.0 s，`0.98×`（P6 略慢 1.8%）；TTFE 只快 `1.18×`。在本 workload 上，本地 CAS/去重没有带来可测的额外吞吐。
- **P6 vs P3-R**：TTFE `7.68×`，makespan `1.08×`；流水线本身在 view reuse 之上仍有约 8% 整批收益。
- **重叠仍然不大**：P6 后台活跃 192.4 s，真实重叠 10.3 s（0.054）；任务等待 view 80.8 s。收益来自“每个 profile 只安装一次 + 后台提前准备”，不是完全隐藏。
- **正确性**：四个 run 均 30/30 valid；view 命中 29/30（首任务创建 view），8 个 view，持久存储约 3.01 GB。

## 4. 解释

- 旧 P4 的预热是额外安装：8 次预热 + 30 次任务安装 = 38 次安装；新 P6 是 8 次 view 准备 + 30 次 attach，没有重复安装。
- P0-R 的 8 次安装全部在任务关键路径上，任务首次遇到 profile 要等安装；P2-R/P6 把 7 次安装放到后台，所以即使重叠只有 10–15 s，整批仍从 316 s 降到 219/223 s。
- P6 比 P2-R 略慢：CTDP view 准备略慢（206.2 vs 203.7 s）、等待略多（80.8 vs 75.2 s）；在 30 个短任务上差异接近噪声。
- 由于 CAS 预置，P6 的 view 准备走本地 registry；P2-R 走原生网络/cache。即使 CTDP 有“免下载”优势，也没有跑赢 native，说明当前 workload 的下载/去重不是决定项。

## 5. 适用范围与限制

- 8 profiles、30 个任务、单 seed、view capacity 8；没有 64/500/3 seeds。
- 任务执行仍是 F2P 目标测试（总测试约 70 s），不是完整 SWE 任务；长任务会放大 pipeline 收益，但也会放大后台竞争。
- P5-R 未运行；无法回答 CTDP 相对共享 registry proxy 的增量。
- CAS 预置；P3-R/P6 不重新从公网下载全部 artifact，P0-R/P2-R 走原生网络。
- 未做 cgroup/带宽限制；后台 2 worker；没有 CPU/RAM/I/O 采样。

## 6. 结论一句话

**把预热产物直接复用后，旧 P4 的 582 s 降到 P6 的 223 s（2.61×），pipeline 也终于比按需快 1.42×；但这 2.6× 主要来自“去掉重复安装”，而不是 CTDP——同口径的 native pipeline P2-R 是 219 s，反而略快于 P6。**
