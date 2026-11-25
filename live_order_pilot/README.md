# NodeLite JS/TS 调度小实验（live_order_pilot）
执行日期：2026-11-25T19:09:30+08:00　主机：`hydu8x5090gpu`　工作区：`/mnt/Data/xingkun/node-lite`
## 结论（首页）
**构造流上的判读：保留同 profile 优先。** C 相对 B 的配对净降幅中位数 `1.482%`，C 相对 A 的净降幅中位数 `48.876%`。
- 真实到达流：**阻塞（证据不足）**。当前快照、工作区与 `/mnt/Data/xingkun` 下没有发现提交队列/作业日志/rollout 请求日志；本次使用**构造流**（seed=20261125，24 请求，8/8/8），结论只适用于该流。
- 主指标（计入选序成本的整批墙钟，秒）：A(FIFO) 中位 132.3，B(同 profile 优先) 68.4，C(cost-aware) 67.4。
- **B 相对 A**：每批中位节省 61.8 s（47.23%）；**C 相对 B**：中位节省 1.0 s（1.48%）；**C 相对 A**：中位节省 62.7 s（48.88%）。
- 正确性：216/216 条执行记录与参考失败集一致。

> 适用边界：单 worker、依赖视图容量=1（LRU）、三种 profile、24 请求、每任务只复用依赖视图；这些 profile 的原始 SWE-smith harness 不执行 build，因此 `build_ms=0`。它不是真实生产队列的结论。

## 1. 实验协议
| 项 | 值 |
|---|---|
| 主机 | `hydu8x5090gpu` / 384 vCPU / 755 GiB |
| Node | v18.20.8（pilot 工具链），npm 10.x |
| 隔离 | 直接宿主进程；Docker daemon 不可用，`unshare` 被拒绝 |
| 输入 | SWE-bench/SWE-smith-js + SWE-smith-ts（真实 SWE-smith 任务实例） |
| 切片 | 64 个 JS/TS profile 共 11105 条 instance；本批 24 条 |
| 执行器 | git archive 工作区 → git apply 任务 patch → 依赖视图（冷装/热挂）→ mocha 指定测试文件 → 清理 |
| 复用容量 | 依赖视图容量 1（LRU）；全局 npm cache 预先预热 |
| 任务 patch | SWE-smith 任务自带的 bug patch；测试为受影响文件，期望 F2P 失败 |
| A/B/C | A=FIFO；B=窗口内同 profile 优先；C=窗口内预测转移成本最小（Phase 4 成本表） |
| 窗口 | 8 个请求，单 worker；首个请求三组统一为 FIFO 队首 |
| 轮次 | 3 轮，顺序 A→B→C / B→C→A / C→A→B；共 9 个完整批次 |

## 2. 输入可追溯性
- 数据集：[SWE-smith-js](https://huggingface.co/datasets/SWE-bench/SWE-smith-js) 6,073 条、[SWE-smith-ts](https://huggingface.co/datasets/SWE-bench/SWE-smith-ts) 5,032 条；按 `repo == swesmith/<slug>` 过滤到 64 个 profile，得到 11,105 条 instance。
- 提取脚本：`code/build_input.py`（候选筛选）、`code/precheck_all.py`（可执行性预检）、`code/reference_all.py`（两轮稳定性）。数据集 sha256 见 `input/manifest.json`。
- 任务筛选：F2P 名称能定位到 ≤2 个测试文件、patch 只改 `lib/`/`src/`、预检期望失败成立；两轮参考运行失败集完全一致；排除 `http.js`/`fetch.js` 不稳定用例；最终 24 条（每 profile 8 条）。
- 构造流：seed `20261125`，profile 频数 8/8/8，最大同 profile 连续 3；17/23 个相邻对发生 profile 切换，`FIFO` 相邻同 profile 率 6/23。
- **真实顺序不可追溯**：没有生产队列日志；因此“真实流”结论按协议判为证据不足。

## 3. 结果
### 3.1 每个批次的整批墙钟
| 轮次 | 策略 | 墙钟 / s | 冷装 | 热挂 | 准备 / s | 测试 / s | 清理 / s | 选序 / s | 相邻同 profile | 正确 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | A | 123.5 | 18 | 6 | 96.2 | 21.0 | 6.3 | 0.0000 | 0.26 | 24/24 |
| 1 | B | 65.2 | 5 | 19 | 34.2 | 24.4 | 6.5 | 0.0001 | 0.83 | 24/24 |
| 1 | C | 63.1 | 5 | 19 | 33.9 | 22.7 | 6.5 | 0.0002 | 0.83 | 24/24 |
| 2 | A | 132.3 | 18 | 6 | 97.2 | 28.9 | 6.3 | 0.0000 | 0.26 | 24/24 |
| 2 | B | 68.4 | 5 | 19 | 34.6 | 27.4 | 6.4 | 0.0001 | 0.83 | 24/24 |
| 2 | C | 67.4 | 5 | 19 | 34.3 | 26.4 | 6.6 | 0.0002 | 0.83 | 24/24 |
| 3 | A | 135.0 | 18 | 6 | 96.6 | 32.2 | 6.3 | 0.0000 | 0.26 | 24/24 |
| 3 | B | 73.3 | 5 | 19 | 35.0 | 31.7 | 6.6 | 0.0001 | 0.83 | 24/24 |
| 3 | C | 72.3 | 5 | 19 | 34.0 | 31.7 | 6.6 | 0.0002 | 0.83 | 24/24 |

### 3.2 三轮配对
| 轮次 | A / s | B / s | C / s | A−B / s | A−B 净降幅 | B−C / s | C 相对 B 净降幅 | C 相对 A 净降幅 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 123.5 | 65.2 | 63.1 | 58.3 | 47.23% | 2.0 | 3.12% | 48.88% |
| 2 | 132.3 | 68.4 | 67.4 | 63.9 | 48.31% | 1.0 | 1.48% | 49.08% |
| 3 | 135.0 | 73.3 | 72.3 | 61.8 | 45.74% | 0.9 | 1.26% | 46.43% |
| **中位数** | | | | **61.8** | **47.23%** | **1.0** | **1.48%** | **48.88%** |

### 3.3 机制：B 省在哪里，C 为什么没有额外收益
| 策略 | 冷装次数 | 热挂次数 | 冷装中位 / ms | 冷装 P95 / ms | 热挂中位 / ms | 依赖阶段总计 / s | 测试中位 / ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 54 | 18 | 3955 | 8014 | 351 | 287.8 | 189 |
| B | 15 | 57 | 3912 | 8092 | 348 | 101.6 | 188 |
| C | 15 | 57 | 3997 | 8034 | 350 | 100.2 | 192 |

- A 的 18 次冷装来自 17 次 profile 切换；B/C 把冷装压到 5 次。三轮合计 A 冷装 54 次、依赖阶段 287.8 s；B/C 各 15 次、约 101 s。
- 三组的热挂中位数都在 0.35 s 左右，冷装中位数约 3.9 s、P95 约 8.0 s；**最贵的准备步骤是冷装**，排序的价值就是少做冷装。
- 窗口只有 8，三条 profile 的部分尾部请求在更后面才可见，所以 B/C 都必须重新打开两个 profile；两者都达到 5 次冷装，C 没有把次数再压低。

**B 与 C 的唯一分歧**（三轮都发生在第 19 步，窗口与状态相同）：
- 上一个 profile 是 websockets；窗口里只有 axios 与 async，B 取队首 axios，C 按成本表取 async（score 44553 ms）。
- 该步 C 选的 async 冷装 3162 ms，B 选的 axios 冷装 7599 ms，C 这一步确实少做约 4.4 s。
- 但下一步 B 做 async（约 3.9 s）、C 做 axios（约 7.9 s），两支队伍都把同样的三个 profile 各开一次；**冷装总数仍是 5 = 5**。三轮合计：B 依赖 101.6 s / 测试 83.4 s，C 依赖 100.2 s / 测试 80.8 s——没有证据表明 C 少了实质准备工作，1–3% 的墙钟差异落在安装/测试的批次波动内。
- 容量=1 是对任何排序策略最有利的设置：容量越大，越少发生冷装，A/B/C 的差距越会收敛。因此这里对 C 的否定是偏保守的。

### 3.4 波动与门槛
- 同策略三轮极差：A 11.5 s，B 8.1 s，C 9.2 s。
- A vs B 的噪声阈值 max(极差A,极差B)：11.5 s；B vs C：9.2 s。
- 投入门槛：C 相对 B 净降幅中位数 ≥5%，且配对节省中位数大于噪声阈值。
- 判定：A−B 中位 61.8 s（超过噪声阈值）；B−C 中位 1.0 s（未超过噪声阈值）。

## 4. 正确性
- 每条执行记录与参考失败集逐条比对：216/216 一致。
- 参考失败集来自两次独立预跑（两轮失败标题集合完全一致）。批次中若出现额外/缺失失败，记录在 `results/round*.json` 的 `extra_failures`/`missing_failures`。
- 预检阶段发现 `test/unit/adapters/http.js` 与 `fetch.js` 存在与网络相关的抖动（同一 patch 失败集变化、耗时从 0.3 s 跳到 10 s），已从正式样本排除；该排除在筛选阶段完成，不是看到批次结果后才剔除。

## 5. 判读与结论
**保留同 profile 优先。**
B 在三轮里都优于 A，而 C 相对 B 的额外收益没有稳定超过 5% 门槛和噪声阈值。按协议，下一笔投入应保留简单规则（同 profile 优先），把工程时间转向依赖物化/构建/重复 rollout 的环境复用。

**不能从这次实验推出的结论：** 真实生产流上的收益；含 build/test cache 的完整 NodeLite 运行时收益；64 个 profile 的总体收益；多 worker/多节点场景。

## 6. 验收清单
- [x] 输入可追溯：24 条任务、数据集 sha256、筛选规则、profile 频数、构造流 seed 与规则齐全（`input/manifest.json`）。真实队列日志缺失，已在首页标注阻塞。
- [x] 别人能重跑：`code/` 含执行器、策略、输入生成、参考运行、分析与汇总；复跑命令见下。
- [x] 性能来自现场：9 个批次 × 24 条 = 216 条逐任务记录（`analysis/records.csv`）；每任务有阶段耗时、命令、退出码、stdout sha256 与原始 mocha JSON（`results/raw/`）；整批墙钟在 `results/round*.json`。
- [x] 正确性与结论一致：按 instance_id 对齐参考与 A/B/C 失败集；不一致逐条记录。

## 7. 复跑
```bash
cd /mnt/Data/xingkun/node-lite/pilot
# 0) 一次性准备（本机已存在可跳过）
bash setup_toolchain.sh        # Node 18.20.8
bash fetch_data.sh             # SWE-smith-js/ts + filter_profiles.py
bash setup_repos.sh            # 3 个 repo 固定 commit + npm install
# 1) 生成输入
python3 build_input.py
# 2) 复跑 9 个批次
./run_all.sh
# 3) 分析与汇总
python3 analyze.py && python3 export_deliverable.py
```

以上脚本在交付目录的 `code/` 下有一份镜像；`code/` 中的路径按 pilot 工作区布局书写。

注：`build_input.py` 在没有 `data/task_reference_all.json` 时会回退读取 `input/task_stability.json`；`data/smith_js_ts_profiles.jsonl` 由 `code/fetch_data.sh` 生成。`build_input.py` 仍读取本工作区的 `experiment_result/phase1/ctdp/inventory.json` 与 `experiment_result/phase4/all_pair_predictions.csv` 作为 commit 与成本表来源。

环境与版本：`environment.json`；三个仓库的 git SHA 也在其中。
