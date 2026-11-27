# P7：CTDP 按 profile 切片 prefetch + view reuse

Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。P7 从空 HOME / 空 native cache / 空 CAS / 空 view 开始；全局只做 discover/resolve/normalize/aggregate（25.2 s），不做全量 prefetch barrier；每个 profile 的 prefetch 在任务执行期间按需/后台执行。

## 1. 主结果（完整成本）

| Method | Prep | Online | **Full** | TTFE | View prep | Wait | Valid |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0-R | 0.0 | 358.8 | **358.8** | 20.4 | 236.0 | 0.0 | 30/30 |
| P2-R | 0.0 | 246.9 | **246.9** | 22.8 | 264.1 | 92.2 | 30/30 |
| P3-R | 326.7 | 253.8 | **580.5** | 136.4 | 253.4 | 0.0 | 30/30 |
| P6 | 309.7 | 239.5 | **549.2** | 19.7 | 241.0 | 94.4 | 30/30 |
| P7 | 25.2 | 359.0 | **384.2** | 45.3 | 447.8 | 198.0 | 30/30 |

## 2. P7 相对其他方法

| Comparison | Full | Online | TTFE |
|---|---:|---:|---:|
| P7 vs P6 | 1.43× | 0.67× | 0.43× |
| P7 vs P3-R | 1.51× | 0.71× | 3.01× |
| P7 vs P2-R | 0.64× | 0.69× | 0.50× |
| P7 vs P0-R | 0.93× | 1.00× | 0.45× |

> 方向：`P7 vs P2-R` 的 full_speedup = 246.9/384.2 = 0.64，表示 P2-R 的完整成本是 P7 的 0.64 倍，即 **P2-R 快 1.56×**。

## 3. P7 的 profile 准备拆解

| Profile | Prefetch | View install | Total |
|---|---:|---:|---:|
| iamkun__dayjs.c8a26460 | 26.2 | 17.8 | 44.4 |
| axios__axios.ef36347f | 29.9 | 14.0 | 43.9 |
| redux-saga__redux-saga.a4ace10d | 29.5 | 21.2 | 50.8 |
| caolan__async.23dbf76a | 15.5 | 8.4 | 24.1 |
| foliojs__pdfkit.d0108157 | 10.6 | 8.4 | 19.1 |
| advplyr__audiobookshelf.626596b1 | 31.9 | 65.4 | 97.6 |
| websockets__ws.726c3732 | 3.0 | 2.5 | 5.6 |
| emotion-js__emotion.b882bcba | 81.1 | 80.6 | 162.2 |

## 4. 结论

- **P7 比 P6 快 1.43×**（384.2 vs 549.2）：去掉 309.7 s 的全局 prefetch barrier 确实有效。
- **但 P7 仍然输给 P2-R 1.56×**（384.2 vs 246.9），也略输给 P0-R（384.2 vs 358.8，P0 快 7%）。
- **P7 的准备工作量反而更大**：8 个 profile 的 prefetch + view install 合计 447.8 s，后台活跃 403.4 s；而 P2-R 的 view 准备合计 264.1 s。
- **重叠仍然很小**：P7 真实重叠只有 5.7 s（1.4%），任务累计等待 198.0 s；因为 30 个任务总测试只有 64.3 s，而 8 个 profile 的 per-profile 准备要 403 s。
- **首任务被拖慢**：P7 TTFE 45.3 s，P2-R 22.8 s；第一个 profile 的 prefetch+view 有 44.4 s，无法隐藏。
- 全部 run 30/30 valid；P7 view 命中 29/30。

## 5. 为什么 P7 还是不如 P2

P7 每个 profile 做两件事：先 `prefetch` 下载到 CAS，再 `view install` 从本地 registry 安装；P2 只做一次“下载 + 安装 view”。

- P7 的 per-profile prefetch 合计仍要下载/处理 artifact，而且拆成 8 次进程/8 次计划，固定开销更大；
- P2 的 native PM 在 install 时直接下载并写入 view，一次完成；P7 是“CAS 下载 + 再物化”两遍；
- P7 的 `view_prepare_s` 447.8 s > P2 的 264.1 s，说明切片减少了 barrier，但没有减少总准备量，反而增加了固定开销；
- 任务窗口只有 64 s，后台 403 s 无法被隐藏，任务等待 198 s。

## 6. 限制

- 8 profiles / 30 tasks / 单 seed；任务执行是 F2P 目标测试（约 64 s），不是完整 SWE 任务。
- P7 使用共享 CAS 的 per-profile out；per-profile prefetch 有 8 次进程开销。
- 无 cgroup/带宽限制；P5/Full 未运行。
