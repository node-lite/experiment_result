# NodeLite P2 + RG + CostDB 联合 Pilot

Status: **PASS (Pilot) / Wpair NOT EXERCISED** — W30：30 个真实任务、8 个 profile、3 次配对冷启动、4 组（J0/J1/J2/J3）= 12 批 / 360 次任务执行。Wpair **NOT EXERCISED**（8 个 profile 的 9 个 dependency root 中无跨 profile 相同对象键）。

> 新 CTDP/P2 的执行路径是 **P2-R**（原生 npm/Yarn 下载安装、保存视图、后台提前准备）。J0=按需复用，J1=固定首次需要顺序的后台准备，J2=J1+RG 对象复用（本轮无对象可复用），J3=J2+CostDB 派发。

## 表 1 · 各组逐轮

| Repeat | Group | Full (s) | TTFE | Foreground wait | Valid/Attempted | View prep | Attach | Test |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | J0 | 363.0 | 19.8 | 0.0 | 30/30 | 219.6 | 28.7 | 96.0 |
| 1 | J1 | 266.7 | 19.4 | 101.8 | 30/30 | 239.6 | 28.9 | 97.0 |
| 1 | J2 | 262.2 | 19.1 | 98.9 | 30/30 | 261.9 | 28.9 | 96.0 |
| 1 | J3 | 267.2 | 20.2 | 97.1 | 30/30 | 230.4 | 28.9 | 95.7 |
| 2 | J0 | 383.1 | 19.1 | 0.0 | 30/30 | 222.3 | 28.8 | 113.2 |
| 2 | J1 | 275.5 | 19.6 | 93.6 | 30/30 | 232.3 | 29.9 | 113.5 |
| 2 | J2 | 278.2 | 25.8 | 91.8 | 30/30 | 237.1 | 28.8 | 113.1 |
| 2 | J3 | 274.4 | 19.6 | 93.1 | 30/30 | 228.4 | 29.1 | 113.7 |
| 3 | J0 | 435.1 | 19.4 | 0.0 | 30/30 | 272.3 | 29.0 | 115.2 |
| 3 | J1 | 283.3 | 19.3 | 100.0 | 30/30 | 239.3 | 29.2 | 115.1 |
| 3 | J2 | 286.1 | 20.0 | 99.5 | 30/30 | 252.2 | 34.1 | 114.0 |
| 3 | J3 | 288.3 | 19.6 | 100.0 | 30/30 | 269.0 | 33.8 | 113.6 |

## 表 2 · 配对差值（Δ = base − new）

| Comparison | Median Δ (s) | Range (s) | Median speedup |
|---|---:|---:|---:|
| J0->J1 | 107.6 | 96.3 … 151.8 | 1.391× |
| J1->J2 | -2.7 | -2.8 … 4.5 | 0.990× |
| J2->J3 | -2.3 | -5.0 … 3.8 | 0.992× |
| J1->J3 | -0.6 | -5.1 … 1.1 | 0.998× |

## 表 3 · 复用机会

- 8 profiles、9 个 dependency roots、9 个独立对象键；**跨 profile 相同对象键：0**。
- W30 主批没有可复用的 root/产物对象；J2 的对象命中 0，跳过的安装命令 0。
- Wpair：`NOT EXERCISED`。W30 的 9 个 root 键全不同；扩大到 64 个真实 profile 后，64 个 profile 来自 64 个 repo、没有同 repo 多 commit，无真实 A/B 候选（`inputs/wpair_search_64.json`）。未用合成夹具进入性能表。
- J1/J2/J3 的完整视图命中分别为：J1 66/90；J2 66/90；J3 66/90（30 任务 × 3 轮）。

## 表 4 · CostDB 派发

| Repeat | Decisions | Changed vs first-need | Wait (s) |
|---|---:|---:|---:|
| 1 | 7 | 0 | 97.1 |
| 2 | 7 | 0 | 93.1 |
| 3 | 7 | 2 | 100.0 |

## 结论

- **P2 本身有稳定收益**：J1 vs J0 的中位配对差 **107.6 s**，中位 speedup **1.39×**（三次：96.3 / 107.6 / 151.8 s）。
- **RG 没有可检验的机会**：9 个 root 对象键全部不同；J2 vs J1 中位差 **-2.7 s**（略慢，属于波动），没有跳过任何安装。W30 的零命中是真实结果，不是 RG 实现失败。
- **CostDB 没有带来整批收益**：J3 vs J2 中位差 **-2.3 s**（约 -0.8%），J3 vs J1 中位差 **-0.6 s**；三轮里两轮完全按 first-need，另一轮只交换了 audiobookshelf/pdfkit。
- **建议**：现阶段优先扩大 P2；RG 需要真实共享 root 的工作负载（Wpair）才有意义；CostDB 在当前 8-profile/30-task 队列上没有超过固定首次需要顺序，暂不扩规模。

## 验收

| ID | 状态 | 说明 |
|---|---|---|
| G1 等价工作与隔离 | PASS（re-baselined） | 12 批均 30 个任务；1 个 axios 任务 reference drift（旧 102 → 新 14），3/3 次独立复跑稳定，冻结新参考并复算为 30/30；四项正确性专项全部通过（lock/manifest 失效、同键单次发布、失败重试）。 |
| G2 P2 并行 | PASS | J1 首环境同步，后续环境后台准备；有真实重叠与等待事件。 |
| G3 图跨环境消费 | NOT EXERCISED | 0 个跨 profile 对象键；无真实 A/B。 |
| G4 CostDB 参与派发 | PASS | J3 冻结模型 + 真实 worker 派发；7 次决策/轮；两轮无改变，一轮 2 次改变；未见收益。 |
| G5 端到端/复现 | PASS（Pilot） | 12 批完成；64-profile inventory 搜索确认无同 repo 多 commit，Wpair `NOT EXERCISED`；reference drift 与校准记录齐全。 |

**总体：PASS（Pilot）。** 工程上跑通了 12 批真实任务，四项正确性专项通过；研究结论是：P2 有收益，RG 在本 W30 无机会，CostDB 无增量。Wpair `NOT EXERCISED`，不得把 W30 零命中写成 RG 正面结果。

## 限制

- W30 只有 8 profiles/30 tasks；64 个真实 profile 均来自不同 repo、没有同 repo 多 commit，Wpair 无真实候选；没有 500 任务多队列。
- 任务执行仍是 F2P 目标测试；不是完整 SWE 任务。
- 1 个 axios 任务 reference drift 已冻结新参考（3/3 次复跑稳定）；旧参考 102 失败 vs 新 14；`correctness/specials.json` 记录四项专项。
- 3 次配对是冷启动重复，不是 3 个 workload seed。
