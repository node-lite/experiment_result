# P8：下载到 CAS + 安装 view 一遍完成（caching proxy pipeline）

Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。严格空状态：空 HOME / native cache / CAS / view；没有全局 prefetch、没有 warm-cache、没有 validate barrier。

## 1. P8 做了什么

P8 在本地起一个 **caching registry proxy**：

```text
npm/yarn/pnpm/bun install view
  → 本地 proxy（127.0.0.1）
      → 首次请求：从公网拉 metadata/tarball，写入 CAS，返回
      → 后续请求：直接读 CAS/本地缓存
  → 同一次 install 直接得到 node_modules
  → 捕获为 prepared view
```

因此没有“先 prefetch 到 CAS、再 install 一遍”的两遍物化；下载和安装 view 是同一次 install。

## 2. 主结果（完整成本）

| Method | Prep | Online | **Full** | TTFE | View prep | Wait | Valid |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0-R | 0.0 | 358.8 | **358.8** | 20.4 | 236.0 | 0.0 | 30/30 |
| P2-R | 0.0 | 246.9 | **246.9** | 22.8 | 264.1 | 92.2 | 30/30 |
| P3-R | 326.7 | 253.8 | **580.5** | 136.4 | 253.4 | 0.0 | 30/30 |
| P6 | 309.7 | 239.5 | **549.2** | 19.7 | 241.0 | 94.4 | 30/30 |
| P7 | 25.2 | 359.0 | **384.2** | 45.3 | 447.8 | 198.0 | 30/30 |
| P8 | 0.0 | 251.6 | **251.6** | 30.1 | 277.8 | 95.4 | 30/30 |

## 3. 加速

| Comparison | Full | Online | TTFE |
|---|---:|---:|---:|
| P8 vs P7 | 1.53× | 1.43× | 1.51× |
| P8 vs P6 | 2.18× | 0.95× | 0.65× |
| P8 vs P3-R | 2.31× | 1.01× | 4.53× |
| P8 vs P2-R | 0.98× | 0.98× | 0.76× |
| P8 vs P0-R | 1.43× | 1.43× | 0.68× |

> `P8 vs P2-R` 的 full_speedup = 246.9/251.6 = 0.98，表示 P2-R 是 P8 的 0.98 倍，即 **P2-R 快 1.9%**；P8 与 P2 基本持平但略慢。

## 4. P8 的准备拆解

| Profile | One-pass prep |
|---|---:|
| iamkun__dayjs.c8a26460 | 29.5 |
| axios__axios.ef36347f | 15.4 |
| redux-saga__redux-saga.a4ace10d | 41.7 |
| caolan__async.23dbf76a | 13.0 |
| foliojs__pdfkit.d0108157 | 13.2 |
| emotion-js__emotion.b882bcba | 93.3 |
| websockets__ws.726c3732 | 2.7 |
| advplyr__audiobookshelf.626596b1 | 68.9 |

Proxy 统计：tarballs `5195`，metadata `3829`，cache hits `773`，tarball bytes `217.9 MB`，CAS `204.4 MB`。

## 5. 结论

- **合并成一遍确实有效**：P8 251.6 s，比 P7 的 384.2 s 快 **1.53×**，比 P6 的 549.2 s 快 **2.18×**，比 P3-R 快 **2.31×**，比 P0-R 快 **1.43×**。
- **但仍没有超过 P2-R**：P8 251.6 vs P2 246.9，P2 快 **1.9%**；P8 的 TTFE 30.1 vs P2 22.8，view prep 277.8 vs 264.1。
- **差距来自 proxy 层开销**：5,195 个 tarball、3,829 个 metadata 请求、lockfile URL 重写、CAS 写入、HTTP 转发；P2 是 PM 直接下载+安装，少一层代理。
- **P8 已经是目前最好的 CTDP 变体**：它证明“下载+安装一遍”能追到 native 的水平，但 CTDP 的 CAS 仍然只是多一层中转，没有带来额外吞吐。
- 全部 30/30 valid；view 命中 29/30；CAS 约 204 MB；view 约 3.01 GB。

## 6. 限制

- 8 profiles/30 tasks/单 seed；任务执行是 F2P 目标测试（约 65 s），不是完整 SWE 任务。
- Proxy 只覆盖 npm-compatible 请求；yarn classic/berry/pnpm/bun 通过 registry 配置与 lockfile 重写接入；未做 TLS/MITM。
- 无 cgroup/带宽限制；P5/Full 未运行。
