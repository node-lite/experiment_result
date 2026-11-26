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
| npm | B1 | 1 | 4 | 11.9 | 45.5 | 4 |
| pnpm | B1 | 1 | 1 | 32.0 | 32.0 | 1 |
| yarn | B1 | 1 | 3 | 30.5 | 35.3 | 3 |
| bun | B1 | 2 | 2 | 4.0 | 5.9 | 2 |
| npm | B1 | 2 | 4 | 9.7 | 37.5 | 4 |
| pnpm | B1 | 2 | 1 | 6.6 | 6.6 | 1 |
| yarn | B1 | 2 | 3 | 9.8 | 35.6 | 3 |
| bun | B2 | 1 | 2 | 4.4 | 6.7 | 2 |
| npm | B2 | 1 | 4 | 10.0 | 43.7 | 4 |
| pnpm | B2 | 1 | 1 | 6.7 | 6.7 | 1 |
| yarn | B2 | 1 | 3 | 9.5 | 37.9 | 3 |
| bun | B2 | 2 | 2 | 64.2 | 120.2 | 2 |
| npm | B2 | 2 | 4 | 10.7 | 40.5 | 4 |
| pnpm | B2 | 2 | 1 | 6.4 | 6.4 | 1 |
| yarn | B2 | 2 | 3 | 9.3 | 35.9 | 3 |
| bun | M | 1 | 2 | 5.0 | 7.4 | 2 |
| npm | M | 1 | 4 | 10.0 | 40.3 | 4 |
| pnpm | M | 1 | 1 | 5.2 | 5.2 | 1 |
| yarn | M | 1 | 3 | 10.0 | 31.7 | 3 |
| bun | M | 2 | 2 | 4.7 | 6.8 | 2 |
| npm | M | 2 | 4 | 10.0 | 37.7 | 4 |
| pnpm | M | 2 | 1 | 6.3 | 6.3 | 1 |
| yarn | M | 2 | 3 | 10.2 | 33.6 | 3 |

### 3.1 逐 profile 的第二轮安装耗时
| Profile | PM | B1 r2 (s) | B2 r2 (s) | M r2 (s) | M/B1 | M/B2 |
|---|---|---:|---:|---:|---:|---:|
| GitbookIO__gitbook.81f8ddcf | bun | 6.1 | 126.4 | 7.0 | 0.87 | 18.04 |
| OpenCut-app__OpenCut.e84c0cfd | bun | 1.9 | 1.9 | 2.3 | 0.82 | 0.82 |
| advplyr__audiobookshelf.626596b1 | npm | 42.1 | 45.3 | 42.3 | 1.00 | 1.07 |
| axios__axios.ef36347f | npm | 8.3 | 8.3 | 8.2 | 1.02 | 1.02 |
| emotion-js__emotion.b882bcba | yarn | 38.4 | 38.9 | 36.2 | 1.06 | 1.07 |
| foliojs__pdfkit.d0108157 | yarn | 4.3 | 3.9 | 3.5 | 1.23 | 1.10 |
| iamkun__dayjs.c8a26460 | npm | 11.1 | 13.1 | 11.8 | 0.94 | 1.11 |
| redux-saga__redux-saga.a4ace10d | yarn | 9.8 | 9.3 | 10.2 | 0.96 | 0.91 |
| umijs__qiankun.693cdde7 | pnpm | 6.6 | 6.4 | 6.3 | 1.05 | 1.02 |
| websockets__ws.726c3732 | npm | 2.8 | 4.6 | 1.9 | 1.46 | 2.46 |

- M 的在线耗时与 B1/B2 基本同一量级，逐 profile 有快有慢；没有稳定、一致的额外加速。

## 4. 预准备成本回收（amortization.csv）
| Baseline | Round k | Baseline cumulative (s) | CTDP cumulative (s) | CTDP faster? |
|---|---:|---:|---:|---|
| B0 | 0 | 0.0 | 839.3 | 否 |
| B0 | 1 | 228.7 | 988.5 | 否 |
| B0 | 2 | 461.2 | 1138.7 | 否 |
| B1 | 0 | 0.0 | 839.3 | 否 |
| B1 | 1 | 223.0 | 988.5 | 否 |
| B1 | 2 | 374.9 | 1138.7 | 否 |
| B2 | 0 | 227.2 | 839.3 | 否 |
| B2 | 1 | 391.0 | 988.5 | 否 |
| B2 | 2 | 670.1 | 1138.7 | 否 |

- 回收点明细：
  - 相对 B0：实测范围内未回本。
  - 相对 B1：实测范围内未回本。
  - 相对 B2：实测范围内未回本。

## 5. 正确性
- 10 个 pilot profile 的安装结果：80/80 条记录 `ready=true`。
- 依赖集合可比较的记录：80 条，和同 profile 的 B0 参考集合一致：78 条。
- 依赖集合由 npm/pnpm/yarn/bun 的 list 输出解析为 `name@version` 集合；不同 PM 的物理布局差异不计入。
- CTDP 自带 validator（G1/G2，忽略 scripts）结果：success `6`、external miss `1`、native/system `1`、other `2`；它与本轮真实 install 是两套口径，不能合并。
- 依赖集合不一致：2 条；涉及 websockets__ws.726c3732。根因：该仓库提交了 `.npmrc` `package-lock=false`，即使复制了 canonical lock 也会被 npm 忽略；M 的本地 registry packument 不携带依赖元数据，于是 `npm install` 只安装了顶层依赖。修复路径是强制 `package-lock=true` 或让本地 registry 返回完整 packument；本轮 A3 记 PARTIAL。
- 第二轮离群点：`GitbookIO__gitbook.81f8ddcf` B2 r1 6.9s → r2 126.4s。主表保留原始值；解释 B2 第二轮时需扣除该抖动。

## 6. 去重、CAS 与跨 PM 共享
- 依赖引用 `17677`，唯一 immutable artifacts `10487`，去重率 `0.0765`（按 artifact 字节计）。
- 跨 ≥2 种 PM 被引用的 artifact：`1412` 个，约 `0.04 GB`。
- CAS integrity failures：`0`；prefetch 下载 payload：`3.63 GB`。
- 跨 PM 实际消费核验：M 的本地 registry 请求日志按 profile 记录，见 `install_runs.jsonl` 的 `local_artifacts` 字段。
- 本轮未能在 M 的逐任务请求日志中定位到同一 artifact 被两种 PM 实际消费的例子；跨 PM 共享只按 manifest 统计，A7 记为 PARTIAL。

## 7. Pilot 结论
- **在线（不含一次性准备，共同子集）**：M 相对 B0 首轮 `1.51×`、第二轮 `1.52×`；相对 B1 `1.47×` / `1.00×`；相对 B2 `1.09×` / `1.85×`。第二轮 M 与 B1 基本持平；B2 第二轮被 gitbook 的 126 s 离群点抬高（剔除后约 150 s，M/B2≈1.0×），按逐 profile 对比 M 也不快于 B2。
- **计入一次性准备**：M 的 `14.0 min` 预准备使其两轮总耗时是 B0 的 `0.41×`、B1 的 `0.33×`、B2 的 `0.59×`（小于 1 表示更慢）；两轮内未回本。
- **存储/流量**：M 的 CAS + native cache 为 `11.89 GB`，是 B1/B2 的 `2.60×`；总公网 bytes 为 `3.92 GB`，高于 B1/B2（预取占 `3.63 GB`）。M 的在线段外网接近 0，但预准备段把流量前移了。
- **本 pilot 的倾向性结论**：在这 10 个 profile、2 轮的规模上，CTDP 的在线安装速度与原生 PM 共享缓存 / 原生预准备基本同一量级，没有稳定、可复核的额外在线优势；一次性预准备成本与 2.6× 的持久存储开销在实测两轮内未回本。这是一个 **PARTIAL / 负向** 的 pilot 结果，不是对 64-profile Full 的结论。
- **仍然成立的价值**：跨 PM 的 artifact 去重确实存在（见第 6 节），M 的在线外网流量接近 0；如果后续 workload 的重复度更高、预准备可摊销到更多轮次，结论可能改变，需要用 Full 验证。

## 8. 对规范中六个问题的直接回答

**1. CTDP 相比 Fresh Install 的真实在线时间加速是多少？首轮/第二轮各多少？**

本轮 pilot（共同子集 9 profiles）：首轮 `1.51×`，第二轮 `1.52×`；全 10 profiles 为 `1.53×` / `1.55×`。

**2. CTDP 相比 Native PM Cache 和 Native PM Prewarm 还能额外加速多少？**

共同子集：相对 B1 首轮 `1.47×`、第二轮 `1.00×`；相对 B2 首轮 `1.09×`、第二轮 `1.85×`（B2 r2 被 gitbook 126 s 离群点抬高；剔除后约 1.0×）。
按 PM 的 P50 对比见 Table 2；本轮样本只有 10 个 profile，PM 级差异只能作为方向性证据。

**3. CTDP 一次性预准备用了多久？计入成本后总流程是否加速？实际几轮回本？**

CTDP offline prep 实测 `14.0 min`（discover/resolve/normalize/aggregate/prefetch/warm-cache/validate 之和）。计入后两轮总耗时相对 B0 `0.41×`、相对 B1 `0.33×`、相对 B2 `0.59×`；回收点见第 4 节。

**4. 公网流量和实际总磁盘占用分别减少/增加多少？是否存在跨 PM 原生缓存副本或未覆盖的 lifecycle 下载？**

流量（总 bytes，含一次性预准备）：M 相对 B0 增加 `29.8%`、相对 B1 增加 `141.0%`、相对 B2 增加 `120.8%`。存储：M 的 CAS + native cache 合计 `11.89 GB`，是 B1 的 `2.60×`。CTDP 的 native cache 按 PM 版本分开（本机实测 7 个 manager 记录，pnpm 和 Yarn Berry 4.10.3 为 partial），因此**跨 PM 原生缓存副本确实存在**；lifecycle 额外下载在 M 的 external 流量中单独保留，本轮存在（如 emotion 的 155 MB）。

**5. 64 个 profile 有多少完整验证成功？哪些失败、为什么？**

本轮只执行 10 个代表 profile（Pilot）；10 个 profile 的四方法 ready 均为 10/10，但 ws 的 M 依赖集合只装到 10/267（见第 5 节），不能算语义等价；CTDP validator 的 6 success / 1 external miss / 1 native failure / 2 other 只覆盖 G1/G2 语义，且与真实 install 口径不同。Full 的 64 profile 未执行，不能给出 64 个的完成率。

**6. 是否满足 A1–A9？**

| 编号 | 状态 | 说明 |
|---|---|---|
| A1 输入覆盖 | PARTIAL | 10/64 profiles 已归档并尝试；全部 root、commit、PM 来源已记录 |
| A2 对照完整 | PARTIAL | B0/B1/B2/M 均真实 install；仅 10 个 profile、1 次独立运行 |
| A3 正确性 | PARTIAL | 10 个 pilot 中 9 个依赖集合与 B0 一致；ws 的 M 因 `.npmrc package-lock=false` + 本地 registry 缺依赖元数据而只装顶层依赖；64 profile 未覆盖 |
| A4 缓存隔离 | PASS（pilot） | B0 每任务空缓存并删除；B1/B2/M 缓存目录独立；无 node_modules 复用 |
| A5 真实测量 | PASS（pilot） | 原始 install_runs/preparation_runs/network/storage 可追溯；下载时间未拆分处标 NA |
| A6 重复性 | NOT RUN | Full 的 2 轮 × 3 次独立运行未执行 |
| A7 CAS 机制 | PARTIAL | 跨 PM artifact 去重与本地 registry 消费已统计；未能在逐任务日志中定位同一 artifact 被两种 PM 实际消费的例子；integrity=0 |
| A8 费用回收 | PARTIAL | pilot 内给出回收点；Full 规模未验证 |
| A9 结果可复现 | PARTIAL | 表格可由原始 JSONL/CSV 重算；代码/命令已固定；pilot 可复现 |
**总体：PARTIAL。** Pilot 的工程/实验验收基本成立，研究结论只能限定在 10 个 pilot profile 与 2 轮范围内；Full（64 profile × 3 独立运行）未运行，因此不能对 64 个 profile 或生产 workload 下结论。

## 9. 适用范围与限制
- 10 个代表 profile：npm（axios/dayjs/ws/audiobookshelf）、pnpm（qiankun）、Yarn Classic（redux-saga）、Yarn Berry（emotion 3.2.3 / pdfkit 4.10.3）、Bun（gitbook / OpenCut）。
- 单 worker、串行安装；没有验证并发下的 I/O 竞争。
- 安装命令来自 CTDP inventory 的 SWE-smith 原始 install 命令；未额外执行应用全量测试。
- `download_ms` 无法从 PM 日志中可靠拆出，记录为 NA；外网字节由 HTTP 代理 wire bytes 提供。
- CTDP 的 prefetch/warm-cache/validate 统计包含本机其他负载造成的 host RX 噪声；install 阶段的流量来自 HTTP 代理 wire bytes，口径更干净。
- pnpm 和 Yarn Berry 4.10.3 的 CTDP native cache 为 `partial`，M 对这两个 PM 使用空的 native cache + 本地 registry；这是 CTDP 实现层面的真实发现。
- 未执行 B3（Verdaccio 等普通 registry proxy），因此不能区分“统一 CAS 去重”与“通用 registry 缓存”的增量价值。
