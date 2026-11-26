# CTDP 单模块实验（Pilot）——执行回答

> 这是 2026-11-26 这次执行的完整回答。实验状态：**PILOT ONLY / PARTIAL**。Full（64 profile × 3 次独立运行）没有跑；所有数字来自本轮真实执行，未运行项标 NOT RUN，没有用历史 Phase 1 数字或模拟值替代。

Pilot 做完了，**Full 没有跑**。结论是 **PARTIAL，而且对 CTDP 是偏负向的**：在线安装阶段 CTDP 只比 Fresh 快约 1.5×，和 Native PM Cache / Prewarm 基本同一量级；一次性预准备 14 分钟、存储 2.6×，两轮内没有回本。

## 实际做了什么

- 在 `CTDP/experiments/ctdp_only/` 实现了共用 `InstallRunner`，四种方法使用同一批 10 个 profile、同一 Node/PM 版本、同一安装命令和同一顺序：
  - **B0** Fresh：每任务空缓存，任务后删除；
  - **B1** Native PM Cache：每种 PM/版本共享缓存，run 开始为空；
  - **B2** Native PM Prewarm：先用真实 install 预热缓存，再跑两轮；
  - **M** CTDP：真实跑完 discover → resolve → normalize → aggregate → prefetch → warm-cache → validate，再用本地 CAS registry + CTDP native cache 真实安装。
- 10 个 profile 覆盖 npm / pnpm / Yarn Classic / Yarn Berry（3.2.3、4.10.3）/ Bun（1.3.7、1.2.18），含一个双 root 的 audiobookshelf。
- 80 条正式 install 记录（10 × 4 × 2 轮，B2 另有 10 条 prewarm），**0 条 install 失败**；外网流量用自己写的 CONNECT 代理按 wire bytes 计量，缓存隔离做了核验（工作区无 node_modules 残留，B0 缓存全删）。
- 任务清单、canonical lock、CTDP 阶段耗时、网络、存储、依赖集合都落盘。

## 主结果

| Method | Offline prep | Round 1 | Round 2 | Total (2 rounds) | Internet | Persistent storage | Ready |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 Fresh | 0 | 228.7 s | 232.6 s | 461.2 s | 3.02 GB | 0 | 20/20 |
| B1 Native cache | 0 | 223.0 s | 151.9 s | 374.9 s | 1.63 GB | 4.57 GB | 20/20 |
| B2 Prewarm | 227.2 s | 163.7 s | 279.1 s | 670.1 s | 1.78 GB | 4.57 GB | 20/20 |
| **M CTDP** | **839.3 s** | **149.3 s** | **150.2 s** | **1138.7 s** | **3.92 GB** | **11.89 GB** | 20/20 |

- **在线加速**：M 相对 B0 首轮 `1.53×`、第二轮 `1.55×`；相对 B1 `1.49×` / `1.01×`；相对 B2 `1.10×` / `1.86×`。
  - B2 第二轮被 gitbook 的 `126.4 s` 离群点抬高（B2 r1 只有 6.9 s，两轮复现）；剔除后约 150 s，M/B2 ≈ `1.0×`。
- **计入一次性准备后**：M 两轮总成本是 B0 的 `0.41×`、B1 的 `0.33×`、B2 的 `0.59×`——即 **CTDP 更慢**，两轮内未回本。
- **存储**：M 的 CAS + native cache `11.89 GB`，是 B1/B2 的 `2.60×`。
- **流量**：M 总 bytes `3.92 GB`，比 B0 多 29.8%、比 B1 多 141%、比 B2 多 121%；在线段外网接近 0，但预取段用掉 `3.63 GB`。

## 关键发现

1. **CTDP 的在线收益主要来自“不用公网”，而不是比原生缓存更快。** B1 第二轮 151.9 s、M 150.2 s，几乎持平；B2 预热后在线也同量级。对 10 个 profile 的 workload，原生 PM cache/prewarm 已经把大部分可省的时间省掉了。
2. **预准备成本是硬伤。** 839 s 里 prefetch 403.7 s、warm-cache 285.4 s、validate 111.6 s；而每轮相对 B0 只省约 80 s、相对 B1 基本不省。按当前速率，相对 B0 约需 10+ 轮才回本，相对 B1/B2 基本永远不回本。
3. **存储与流量前移。** M 的持久存储 2.6×，总公网流量反而更高；跨 PM 去重确实存在（1,412 个 artifact 被 ≥2 种 PM 引用），但字节量只有约 0.04 GB，去重率 7.65%——在 10-profile pilot 上不足以抵消 native cache 副本。
4. **正确性发现了一个真实 bug。** `websockets/ws` 仓库自带 `.npmrc` `package-lock=false`，即使复制了 CTDP canonical lock 也被 npm 忽略；M 的本地 registry packument 不携带依赖元数据，于是 `npm install` 只装了顶层 **10** 个依赖，而参考是 **267** 个。修复路径是强制 `package-lock=true` 或让本地 registry 返回完整 packument。这是 A3 只能 PARTIAL 的直接原因。
5. **CTDP 自身 validator 是 6 success / 1 external miss / 1 native failure / 2 other**；pnpm 9.15.0 与 Yarn Berry 4.10.3 的 native cache warmup 为 `partial`（pnpm 缓存 0 字节）。
6. **B3 没有做**（未接 Verdaccio），所以不能区分“统一 CAS 去重”和“通用 registry proxy 缓存”的增量价值。

## 验收状态

| 项 | 状态 |
|---|---|
| A1 输入覆盖 | PARTIAL（10/64） |
| A2 对照完整 | PARTIAL（四方法真实 install，但仅 10 profile、1 次独立运行） |
| A3 正确性 | PARTIAL（9/10 依赖集合一致；ws 的 M 只装顶层） |
| A4 缓存隔离 | PASS（pilot） |
| A5 真实测量 | PASS（pilot；`download_ms` 无法可靠拆分，记 NA） |
| A6 重复性 | **NOT RUN**（Full 的 2 轮 × 3 次独立运行未执行） |
| A7 CAS 机制 | PARTIAL（跨 PM 统计有，逐任务实际双 PM 消费例子未定位到） |
| A8 费用回收 | PARTIAL（pilot 两轮内未回本） |
| A9 可复现 | PARTIAL（脚本/原始记录齐全，未做 Full 复现） |

## 交付物

- 主报告：[final_report.md](final_report.md)（含六个问题的直接回答）
- 索引：[README.md](README.md)
- 简表：[pilot_summary.md](pilot_summary.md)
- 复现：[reproduction.md](reproduction.md)
- 原始数据：[install_runs.jsonl](install_runs.jsonl)（另有 [install_runs_raw.jsonl](install_runs_raw.jsonl)）、[preparation_runs.jsonl](preparation_runs.jsonl)、[batches.jsonl](batches.jsonl)、[network_runs.jsonl](network_runs.jsonl)、[failures.jsonl](failures.jsonl)
- 表与图：[analysis/main_results.csv](analysis/main_results.csv)、[analysis/speedup.csv](analysis/speedup.csv)、[analysis/amortization.csv](analysis/amortization.csv)、[analysis/artifact_dedup.json](analysis/artifact_dedup.json)、[figures/fig1_cumulative_time.png](figures/fig1_cumulative_time.png)、[figures/fig2_latency.png](figures/fig2_latency.png)
- 代码：[code/runner.py](code/runner.py)、[code/proxy.py](code/proxy.py)、[code/run_pilot.py](code/run_pilot.py)、[code/analyze.py](code/analyze.py)、[code/report.py](code/report.py)

## 我的建议

**现在还不能写“CTDP 比原生 PM cache/prewarm 更好”。** 这个 pilot 反而说明：在 10 个 profile、2 轮的规模上，CTDP 的在线收益与 B1/B2 同一量级，一次性成本与 2.6× 存储无法摊销。

下一步优先级：

1. **先修 ws 这类无锁/禁用锁的 profile**：强制 `package-lock=true` 或本地 registry 返回完整 packument，再重跑 Pilot 的 M；这是 A3 的唯一硬伤。
2. **Full 之前先做摊销分析**：以当前 14 min 预准备、每轮相对 B1 省 ≈0 的速度，Full 的 3 次独立运行也不会回本；要么扩大 reuse/轮次，要么把 CTDP 定位成“离线依赖准备 + 离线安装”，而不是“比 native cache 更快的在线安装”。
3. **B3 必须做**：否则无法回答“统一 CAS 去重”相对通用 registry proxy 的增量，这是审稿人最可能追问的点。
4. **Full 仍是 PARTIAL/NOT RUN**：64 profile × 3 次独立运行 + 2 轮 ≈ 1536 次真实 install，按本机速率约 2–3 天；在跑之前建议先把上面 1–3 做掉，否则只是重复这次结论。

---

### 目录说明

本目录是 `20261126-CTDP-ablation-speedup-test`，由原来的 `ctdp_only` 结果目录改名而来，保持 `README.md` / `final_report.md` / `analysis/` / `code/` / `figures/` / `logs/` 的相对结构。原始执行工作区仍是 `/mnt/Data/xingkun/node-lite/ctdp_only/`（不在本仓库内），`reproduction.md` 中的绝对路径按该工作区书写；本目录是导出的结果快照。
