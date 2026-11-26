# CTDP 单模块实验报告（Pilot）
执行日期：2026-11-26　主机：`hydu8x5090gpu`　工作负载：10 个代表 profile × 2 轮 × 1 次独立运行

> **实验状态：PILOT ONLY / PARTIAL。** 本轮完成了 10 个代表 profile 的 B0/B1/B2/M 真实安装对照（2 轮、1 次独立运行），未执行 Full（64 profile × 3 次独立运行）。所有数字来自本轮真实执行；未运行项标 NOT RUN，不用历史 Phase 1 数字替代。

## 1. 主结果（Table 1）
| Method | Offline prep ↓ (s) | Round 1 batch ↓ (s) | Round 2 batch ↓ (s) | Total (2 rounds) ↓ (s) | Internet bytes ↓ | Persistent storage ↓ | Ready / Attempted ↑ |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 Fresh Install | 0.0 | 228.7 | 232.6 | 461.2 | 3.02 GB | 0 | 20 / 20 |
| B1 Native PM Cache | 0.0 | 223.0 | 151.9 | 374.9 | 1.63 GB | 4.57 GB | 20 / 20 |
| B2 Native PM Prewarm | 227.2 | 163.7 | 279.1 | 670.1 | 1.78 GB | 4.57 GB | 20 / 20 |
| M CTDP | 839.3 | 149.3 | 150.2 | 1138.7 | 3.92 GB | 11.89 GB | 20 / 20 |

- `Total` = offline prep + round1 + round2；batch 为真实串行墙钟（单 worker，无排队等待）。
- `Internet bytes` 为 HTTP 代理 wire bytes（含 TLS 开销），M 的 offline 段用 CTDP prefetch 的 payload bytes，二者口径不同，见第 3 节。

### 1.1 共同成功子集（排除依赖集合不一致的 websockets__ws.726c3732，共 9 个 profile）
| Method | Offline prep (s) | Round 1 (s) | Round 2 (s) | Total (s) | Internet | Ready |
|---|---:|---:|---:|---:|---:|---:|
| B0 Fresh Install | 0.0 | 222.4 | 225.5 | 447.9 | 2.98 GB | 18/18 |
| B1 Native PM Cache | 0.0 | 215.5 | 148.6 | 364.0 | 1.61 GB | 18/18 |
| B2 Native PM Prewarm | 227.2 | 160.0 | 273.8 | 661.0 | 1.78 GB | 18/18 |
| M CTDP | 839.3 | 147.0 | 147.9 | 1134.2 | 3.92 GB | 18/18 |
- M vs B0（共同子集）：R1 `1.51×`、R2 `1.52×`、两轮总成本 `0.39×`。
- M vs B1（共同子集）：R1 `1.47×`、R2 `1.00×`、两轮总成本 `0.32×`。
- M vs B2（共同子集）：R1 `1.09×`、R2 `1.85×`、两轮总成本 `0.58×`。

## 2. 加速与流量/存储变化（speedup.csv）
| Baseline | Online R1 speedup | Online R2 speedup | Total (2 rounds) speedup | Internet reduction | M / baseline storage |
|---|---:|---:|---:|---:|---:|
| B0 | 1.53× | 1.55× | 0.41× | 增加 29.8% | N/A（B0 不留缓存） |
| B1 | 1.49× | 1.01× | 0.33× | 增加 141.0% | 2.60× |
| B2 | 1.10× | 1.86× | 0.59× | 增加 120.8% | 2.60× |

## 3. 按 Package Manager 拆分（Table 2）
| Package manager | Method | Round | n | P50 (s) | P95 (s) | Success |
|---|---|---:|---:|---:|---:|---:|
| bun | B0 | 1 | 2 | 8.4 | 10.6 | 2 |
| npm | B0 | 1 | 4 | 11.7 | 43.5 | 4 |
| pnpm | B0 | 1 | 1 | 31.1 | 31.1 | 1 |
| yarn | B0 | 1 | 3 | 28.1 | 41.1 | 3 |
| bun | B0 | 2 | 2 | 8.0 | 10.7 | 2 |
| npm | B0 | 2 | 4 | 12.5 | 45.4 | 4 |
| pnpm | B0 | 2 | 1 | 31.1 | 31.1 | 1 |
| yarn | B0 | 2 | 3 | 30.4 | 39.4 | 3 |
| bun | B1 | 1 | 2 | 8.2 | 10.7 | 2 |
