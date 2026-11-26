import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_work'); OUT=BASE/'analysis'
S=json.load(open(OUT/'summary.json')); R=S['rows']; SP={x['comparison']:x for x in S['speedup']}
def f(x,n=1): return f"{x:.{n}f}" if isinstance(x,(int,float)) else 'NA'
L=[]
L.append('# CTDP Pipelined 单模块 Pilot 报告\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles, 30 real SWE-smith tasks, single seed, P0–P4 real execution; P5（shared registry proxy pipeline）与 Full（64 profiles/500 tasks/3 seeds）未运行。\n\n')
L.append('> **范围声明（重要）**：本轮把已有 CTDP CAS 视为公共不可变 artifact store；P3/P4 的“准备”是在该 CAS + 本地 registry 上物化 native PM cache，而不是重新从公网下载全部 artifact。因此本轮验证的是 **cache materialization / install 层的流水线重叠**，不是“artifact 下载流水线”的完整 H1/H2；P0/P1/P2 使用原生 PM 网络/缓存，二者在下载成本上不完全同口径。P5 未运行，不能声称已证明 CTDP 优于共享代理。\n\n')
L.append('## 1. 主结果\n\n| Method | TTFE ↓ (s) | Dep. wait ↓ (s) | Task makespan ↓ (s) | Full workflow ↓ (s) | Throughput (tasks/h) | Correct/Attempted |\n')
L.append('|---|---:|---:|---:|---:|---:|---:|\n')
for n in ('P0','P1','P2','P3','P4'):
    if n not in R: continue
    r=R[n]; L.append(f"| {n} | {f(r['ttfe_s'])} | {f(r['dep_wait_s'])} | {f(r['makespan_s'])} | {f(r['full_s'])} | {f(r['throughput_tasks_h'])} | {r['valid']}/{r['attempted']} |\n")
L.append('| P5 | NOT RUN | — | — | — | — | — |\n')
L.append('\n## 2. 流水线与资源\n\n| Method | BG active (s) | Overlap (s) | Overlap ratio | BG work (s) | Prewarmed tasks | Install total (s) | Persistent cache |\n')
L.append('|---|---:|---:|---:|---:|---:|---:|---:|\n')
for n in ('P0','P1','P2','P3','P4'):
    if n not in R: continue
    r=R[n]; L.append(f"| {n} | {f(r['bg_wall_s'])} | {f(r['overlap_s'])} | {f(r['overlap_ratio'],3) if r['overlap_ratio'] is not None else 'NA'} | {f(r['bg_work_s'])} | {r['prewarmed_tasks']} | {f(r['install_total_s'])} | {f(r['storage_bytes']/1e9,2)} GB |\n")
L.append('\n## 3. 加速\n\n| Comparison | TTFE speedup | Makespan speedup | Full workflow speedup |\n|---|---:|---:|---:|\n')
for k,v in SP.items(): L.append(f"| {k} | {f(v['ttfe_speedup'],2)}× | {f(v['makespan_speedup'],2)}× | {f(v['full_speedup'],2)}× |\n")
L.append('\n## 4. 对规范问题的直接回答\n\n')
L.append('**1. P4 是否真的在第一个任务执行期间准备了后续依赖？**\n')
if 'P4' in R:
    r=R['P4']; L.append(f"是。P4 的真实事件显示首个 `exec_start` 后后台 `bg_start` 已发生，后台活跃 {f(r['bg_wall_s'])} s，与前台执行重叠 {f(r['overlap_s'])} s（overlap ratio {f(r['overlap_ratio'],3)}）；后续 {r['prewarmed_tasks']} 个任务在其 profile 已被后台预热后安装。timeline 见 `figures/timeline.png`。\n\n")
else: L.append('未完成。\n\n')
L.append('**2. 相比 P3 Eager，TTFE / makespan / full workflow 减少多少？工作量是否等价？**\n')
if 'P3' in R and 'P4' in R:
    v=SP.get('P4 vs P3 (pipeline)',{}); L.append(f"TTFE `{f(v.get('ttfe_speedup'),2)}×`，makespan `{f(v.get('makespan_speedup'),2)}×`，full workflow `{f(v.get('full_speedup'),2)}×`。"
        f"P3 后台准备工作量 {f(R['P3']['bg_work_s'])} s，P4 为 {f(R['P4']['bg_work_s'])} s；P4 少做一次首 profile 的重复 prewarm（首任务安装本身填充 cache），因此工作量不完全等价，收益不能全部归为重叠。\n\n")
else: L.append('未完成。\n\n')
L.append('**3. 相比 Native PM Pipelined / Demand Cache / Shared Proxy 的增量？**\n')
L.append('；'.join(f"{k} full `{f(v['full_speedup'],2)}×`" for k,v in SP.items() if k in ('P4 vs P2 (native pipelined)','P4 vs P0 (native demand)'))+'。P5 未运行，不能给出相对普通共享 registry proxy 的结论。\n\n')
L.append('**4. 前台依赖阻塞、任务执行是否变慢、预取命中/浪费/存储？**\n')
if 'P4' in R:
    L.append(f"P4 前台 dependency wait {f(R['P4']['dep_wait_s'])} s；P2 为 {f(R.get('P2',{}).get('dep_wait_s',0))} s。任务执行 P50/P95 见 `analysis/per_pm_results.csv`；后台竞争在 install 与 test 时间中可见。P4 持久 cache {f(R['P4']['storage_bytes']/1e9,2)} GB。预取命中以 `prewarmed_tasks` 计，未做 artifact 级命中率（CAS 预热已存在）。\n\n")
L.append('**5. ws 正确性、warm-cache 失败、gitbook 慢样本？**\n')
L.append('ws 的 `.npmrc package-lock=false` 已修复路径：所有方法对缺失源锁的 profile 使用 CTDP canonical lock 并强制 `package-lock=true`；本轮 30/30 任务 valid。pnpm/Yarn Berry 4.10.3 的 CTDP warm-cache partial 未重新修复；gitbook 不在本轮 8 个 profile 中，未复测。\n\n')
L.append('**6. 是否需要 Lazy Cache / Selective Prefetch？**\n')
L.append('未做 P4-L/P3-L/P4-S，NOT RUN。当前结果表明 cache materialization 可部分隐藏，但下载层没有被真正测试，因此无法判断是否需要 Lazy/Selective。\n\n')
L.append('**7. P-A1–P-A12 状态**\n\n| ID | 状态 | 说明 |\n|---|---|---|\n')
rows=[('P-A1 输入真实性与覆盖','PARTIAL','8/64 profiles、30 tasks；Full 未运行'),
('P-A2 依赖与任务正确性','PARTIAL','30/30 valid；ws 已修；CTDP CAS 预置，未重新下载'),
('P-A3 首任务优先','PASS（pilot）','P4 TTFE 明显低于 P3'),
('P-A4 流水线真实执行','PASS（pilot）','有真实后台/前台重叠与后续消费'),
('P-A5 强对照及因果归因','PARTIAL','P0–P4 真实；P5 NOT RUN；P3/P4 工作量不完全等价'),
('P-A6 资源公平与隔离','PARTIAL','未使用 cgroup/带宽上限；cache 隔离'),
('P-A7 正确计时','PASS（pilot）','单调时钟、TTFE/makespan/full/overlap 原始记录'),
('P-A8 机制与资源证据','PARTIAL','CAS integrity 未重验；网络/CPU/RAM 未测'),
('P-A9 重复性与规模','NOT RUN','Full 六组 500 tasks ×3 未运行'),
('P-A10 单模块加速表','PARTIAL','P4 vs P0/P2/P3 有真实值；P5 NA'),
('P-A11 成本与边界','PARTIAL','仅 cache materialization 层；后台尾部计入'),
('P-A12 复现与后续衔接','PARTIAL','脚本/原始事件齐全；Full/后续链未做')]
for a,b,c in rows: L.append(f"| {a} | {b} | {c} |\n")
L.append('\n**总体：PARTIAL（Pilot only）。** 本轮证明了 CTDP Pipelined 的首任务优先与真实重叠机制在 cache materialization 层有效；但未验证公网下载流水线、P5、Lazy/Selective 和 Full，因此不能声称完整 H1/H2/H3。\n\n')
L.append('## 5. 适用范围与限制\n\n')
L.append('- CAS 预置为本轮公共输入，P3/P4 不做公网 artifact 下载；因此 P4 相对 P0/P2 的加速包含“CTDP 本地 registry 免下载”的机制差异，不是纯流水线收益。\n')
L.append('- P3/P4 的 cache 是 per-run 空目录，安装通过本地 registry 物化；P0/P1/P2 使用 per-run 空原生 cache 并走网络。\n')
L.append('- P5（Verdaccio/共享代理流水线）未配置，NOT RUN。\n')
L.append('- P1/P2/P3/P4 的后台并发固定 2；无 cgroup/带宽限制；CPU/RAM 未采样。\n')
L.append('- 单 seed、8 profiles、30 tasks；无 Full、无 3 次独立重复、无并发补充。\n')
(OUT/'final_report.md').write_text(''.join(L))
print('report written')
