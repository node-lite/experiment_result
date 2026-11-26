# CTDP Pipelined 单模块 Pilot 报告

Status: **PILOT ONLY / PARTIAL** — 8 profiles, 30 real SWE-smith tasks, single seed, P0–P4 real execution; P5（shared registry proxy pipeline）与 Full（64 profiles/500 tasks/3 seeds）未运行。

> **范围声明（重要）**：本轮把已有 CTDP CAS 视为公共不可变 artifact store；P3/P4 的“准备”是在该 CAS + 本地 registry 上物化 native PM cache，而不是重新从公网下载全部 artifact。因此本轮验证的是 **cache materialization / install 层的流水线重叠**，不是“artifact 下载流水线”的完整 H1/H2；P0/P1/P2 使用原生 PM 网络/缓存，二者在下载成本上不完全同口径。P5 未运行，不能声称已证明 CTDP 优于共享代理。

## 1. 主结果

| Method | TTFE ↓ (s) | Dep. wait ↓ (s) | Task makespan ↓ (s) | Full workflow ↓ (s) | Throughput (tasks/h) | Correct/Attempted |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 15.6 | 0.0 | 580.0 | 580.0 | 186.2 | 30/30 |
| P1 | 111.9 | 0.0 | 651.7 | 651.8 | 165.7 | 30/30 |
| P2 | 13.9 | 50.3 | 624.2 | 624.2 | 173.0 | 30/30 |
| P3 | 95.0 | 0.0 | 639.3 | 639.3 | 168.9 | 30/30 |
| P4 | 12.0 | 32.5 | 582.4 | 582.4 | 185.4 | 30/30 |
| P5 | NOT RUN | — | — | — | — | — |

## 2. 流水线与资源

| Method | BG active (s) | Overlap (s) | Overlap ratio | BG work (s) | Prewarmed tasks | Install total (s) | Persistent cache |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 0.0 | 0.0 | NA | 0.0 | 0 | 578.5 | 1.04 GB |
| P1 | 100.0 | 0.0 | 0.000 | 165.7 | 30 | 550.2 | 1.04 GB |
| P2 | 98.4 | 7.9 | 0.080 | 174.5 | 29 | 572.2 | 1.04 GB |
| P3 | 83.0 | 0.0 | 0.000 | 145.3 | 30 | 554.8 | 0.81 GB |
| P4 | 84.6 | 4.3 | 0.050 | 139.6 | 29 | 548.3 | 0.81 GB |

## 3. 加速

| Comparison | TTFE speedup | Makespan speedup | Full workflow speedup |
|---|---:|---:|---:|
| P4 vs P3 (pipeline) | 7.92× | 1.10× | 1.10× |
| P4 vs P2 (native pipelined) | 1.16× | 1.07× | 1.07× |
| P4 vs P0 (native demand) | 1.30× | 1.00× | 1.00× |
| P2 vs P1 (native pipeline) | 8.06× | 1.04× | 1.04× |

## 4. 对规范问题的直接回答

**1. P4 是否真的在第一个任务执行期间准备了后续依赖？**
是。P4 的真实事件显示首个 `exec_start` 后后台 `bg_start` 已发生，后台活跃 84.6 s，与前台执行重叠 4.3 s（overlap ratio 0.050）；后续 29 个任务在其 profile 已被后台预热后安装。timeline 见 `figures/timeline.png`。

**2. 相比 P3 Eager，TTFE / makespan / full workflow 减少多少？工作量是否等价？**
TTFE `7.92×`，makespan `1.10×`，full workflow `1.10×`。P3 后台准备工作量 145.3 s，P4 为 139.6 s；P4 少做一次首 profile 的重复 prewarm（首任务安装本身填充 cache），因此工作量不完全等价，收益不能全部归为重叠。

**3. 相比 Native PM Pipelined / Demand Cache / Shared Proxy 的增量？**
P4 vs P2 (native pipelined) full `1.07×`；P4 vs P0 (native demand) full `1.00×`。P5 未运行，不能给出相对普通共享 registry proxy 的结论。

**4. 前台依赖阻塞、任务执行是否变慢、预取命中/浪费/存储？**
P4 前台 dependency wait 32.5 s；P2 为 50.3 s。任务执行 P50/P95 见 `analysis/per_pm_results.csv`；后台竞争在 install 与 test 时间中可见。P4 持久 cache 0.81 GB。预取命中以 `prewarmed_tasks` 计，未做 artifact 级命中率（CAS 预热已存在）。

**5. ws 正确性、warm-cache 失败、gitbook 慢样本？**
ws 的 `.npmrc package-lock=false` 已修复路径：所有方法对缺失源锁的 profile 使用 CTDP canonical lock 并强制 `package-lock=true`；本轮 30/30 任务 valid。pnpm/Yarn Berry 4.10.3 的 CTDP warm-cache partial 未重新修复；gitbook 不在本轮 8 个 profile 中，未复测。

**6. 是否需要 Lazy Cache / Selective Prefetch？**
未做 P4-L/P3-L/P4-S，NOT RUN。当前结果表明 cache materialization 可部分隐藏，但下载层没有被真正测试，因此无法判断是否需要 Lazy/Selective。

**7. P-A1–P-A12 状态**

| ID | 状态 | 说明 |
|---|---|---|
| P-A1 输入真实性与覆盖 | PARTIAL | 8/64 profiles、30 tasks；Full 未运行 |
| P-A2 依赖与任务正确性 | PARTIAL | 30/30 valid；ws 已修；CTDP CAS 预置，未重新下载 |
| P-A3 首任务优先 | PASS（pilot） | P4 TTFE 明显低于 P3 |
| P-A4 流水线真实执行 | PASS（pilot） | 有真实后台/前台重叠与后续消费 |
| P-A5 强对照及因果归因 | PARTIAL | P0–P4 真实；P5 NOT RUN；P3/P4 工作量不完全等价 |
| P-A6 资源公平与隔离 | PARTIAL | 未使用 cgroup/带宽上限；cache 隔离 |
| P-A7 正确计时 | PASS（pilot） | 单调时钟、TTFE/makespan/full/overlap 原始记录 |
| P-A8 机制与资源证据 | PARTIAL | CAS integrity 未重验；网络/CPU/RAM 未测 |
| P-A9 重复性与规模 | NOT RUN | Full 六组 500 tasks ×3 未运行 |
| P-A10 单模块加速表 | PARTIAL | P4 vs P0/P2/P3 有真实值；P5 NA |
| P-A11 成本与边界 | PARTIAL | 仅 cache materialization 层；后台尾部计入 |
| P-A12 复现与后续衔接 | PARTIAL | 脚本/原始事件齐全；Full/后续链未做 |

**总体：PARTIAL（Pilot only）。** 本轮证明了 CTDP Pipelined 的首任务优先与真实重叠机制在 cache materialization 层有效；但未验证公网下载流水线、P5、Lazy/Selective 和 Full，因此不能声称完整 H1/H2/H3。

## 5. 适用范围与限制

- CAS 预置为本轮公共输入，P3/P4 不做公网 artifact 下载；因此 P4 相对 P0/P2 的加速包含“CTDP 本地 registry 免下载”的机制差异，不是纯流水线收益。
- P3/P4 的 cache 是 per-run 空目录，安装通过本地 registry 物化；P0/P1/P2 使用 per-run 空原生 cache 并走网络。
- P5（Verdaccio/共享代理流水线）未配置，NOT RUN。
- P1/P2/P3/P4 的后台并发固定 2；无 cgroup/带宽限制；CPU/RAM 未采样。
- 单 seed、8 profiles、30 tasks；无 Full、无 3 次独立重复、无并发补充。
