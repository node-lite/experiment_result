import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_work'); OUT=BASE/'analysis'
S=json.load(open(OUT/'summary.json')); R=S['rows']; SP={x['comparison']:x for x in S['speedup']}
def f(x,n=1): return f"{x:.{n}f}" if isinstance(x,(int,float)) else 'NA'
L=[]
L.append('# CTDP Pipelined + Prepared-View Reuse（P6）Pilot 报告\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实 SWE-smith 任务、单 seed、view capacity 8。\n\n')
L.append('> 范围：本轮唯一改动是“预热产物直接复用”。所有方法（P0-R/P2-R/P3-R/P6）都使用 view reuse，因此不是只让 CTDP 复用。CTDP CAS 仍为预置公共 artifact store；P5-R（共享 proxy）与 Full 未运行。\n\n')
L.append('## 1. 主结果\n\n| Method | Provider / Policy | TTFE ↓ | View prep total | Attach total | Wait total | Test total | Makespan ↓ | Throughput | Valid | View hits/misses | View storage |\n')
L.append('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
labels={'P0-R':'Native Demand + Reuse','P2-R':'Native Pipeline + Reuse','P3-R':'CTDP Eager + Reuse','P6':'CTDP Pipeline + Reuse (P6)'}
for n in ('P0-R','P2-R','P3-R','P6'):
    r=R[n]; L.append(f"| {n} | {labels[n]} | {f(r['ttfe_s'])} | {f(r['view_prepare_s'])} | {f(r['attach_s'])} | {f(r['wait_s'])} | {f(r['test_s'])} | {f(r['makespan_s'])} | {f(r['throughput'])} | {r['valid']}/{r['attempted']} | {r['hits']}/{r['misses']} | {f(r['storage_bytes']/1e9,2)} GB |\n")
L.append('\n### 1.1 相对旧版（无 view reuse）\n\n| Comparison | Old makespan | New makespan | Speedup |\n|---|---:|---:|---:|\n')
for x in S['reuse_effect']: L.append(f"| {x['comparison']} | {f(x['old_makespan_s'])} s | {f(x['new_makespan_s'])} s | {f(x['speedup'],2)}× |\n")
L.append('\n## 2. 加速\n\n| Comparison | TTFE | Makespan / Full |\n|---|---:|---:|\n')
for k,v in SP.items(): L.append(f"| {k} | {f(v['ttfe_speedup'],2)}× | {f(v['makespan_speedup'],2)}× |\n")
L.append('\n## 3. 结论（先看这里）\n\n')
L.append(f"- **View reuse 是量级收益**：旧 P3 639.3 s → P3-R {f(R['P3-R']['makespan_s'])} s（`2.65×`），旧 P4 582.4 s → P6 {f(R['P6']['makespan_s'])} s（`2.61×`）。之前“没效果”的主因就是预热只填 cache、任务还要再 install 一次；去掉重复安装后收益立刻出现。\n")
L.append(f"- **Pipeline 终于有价值**：P6 vs P0-R（按需 + 复用）makespan `{f(SP['P6 vs P0-R (pipeline+CTDP vs demand+native)']['makespan_speedup'],2)}×`；P2-R vs P0-R `{f(R['P0-R']['makespan_s']/R['P2-R']['makespan_s'],2)}×`。这说明当预热产物被复用时，把后续 view 准备移到后台可以缩短整批。\n")
L.append(f"- **但 CTDP 没有跑赢原生**：P6 {f(R['P6']['makespan_s'])} s vs P2-R {f(R['P2-R']['makespan_s'])} s，`{f(SP['P6 vs P2-R (CTDP vs native, both reuse+pipeline)']['makespan_speedup'],2)}×`（P6 略慢 1.8%）；TTFE 只快 `{f(SP['P6 vs P2-R (CTDP vs native, both reuse+pipeline)']['ttfe_speedup'],2)}×`。在本 workload 上，本地 CAS/去重没有带来可测的额外吞吐。\n")
L.append(f"- **P6 vs P3-R**：TTFE `{f(SP['P6 vs P3-R (pipeline, same CTDP+reuse)']['ttfe_speedup'],2)}×`，makespan `{f(SP['P6 vs P3-R (pipeline, same CTDP+reuse)']['makespan_speedup'],2)}×`；流水线本身在 view reuse 之上仍有约 8% 整批收益。\n")
L.append(f"- **重叠仍然不大**：P6 后台活跃 {f(R['P6']['bg_wall_s'])} s，真实重叠 {f(R['P6']['overlap_s'])} s（{f(R['P6']['overlap_ratio'],3)}）；任务等待 view {f(R['P6']['wait_s'])} s。收益来自“每个 profile 只安装一次 + 后台提前准备”，不是完全隐藏。\n")
L.append(f"- **正确性**：四个 run 均 {R['P6']['valid']}/{R['P6']['attempted']} valid；view 命中 29/30（首任务创建 view），8 个 view，持久存储约 {f(R['P6']['storage_bytes']/1e9,2)} GB。\n")
L.append('\n## 4. 解释\n\n')
L.append('- 旧 P4 的预热是额外安装：8 次预热 + 30 次任务安装 = 38 次安装；新 P6 是 8 次 view 准备 + 30 次 attach，没有重复安装。\n')
L.append('- P0-R 的 8 次安装全部在任务关键路径上，任务首次遇到 profile 要等安装；P2-R/P6 把 7 次安装放到后台，所以即使重叠只有 10–15 s，整批仍从 316 s 降到 219/223 s。\n')
L.append('- P6 比 P2-R 略慢：CTDP view 准备略慢（206.2 vs 203.7 s）、等待略多（80.8 vs 75.2 s）；在 30 个短任务上差异接近噪声。\n')
L.append('- 由于 CAS 预置，P6 的 view 准备走本地 registry；P2-R 走原生网络/cache。即使 CTDP 有“免下载”优势，也没有跑赢 native，说明当前 workload 的下载/去重不是决定项。\n')
L.append('\n## 5. 适用范围与限制\n\n')
L.append('- 8 profiles、30 个任务、单 seed、view capacity 8；没有 64/500/3 seeds。\n')
L.append('- 任务执行仍是 F2P 目标测试（总测试约 70 s），不是完整 SWE 任务；长任务会放大 pipeline 收益，但也会放大后台竞争。\n')
L.append('- P5-R 未运行；无法回答 CTDP 相对共享 registry proxy 的增量。\n')
L.append('- CAS 预置；P3-R/P6 不重新从公网下载全部 artifact，P0-R/P2-R 走原生网络。\n')
L.append('- 未做 cgroup/带宽限制；后台 2 worker；没有 CPU/RAM/I/O 采样。\n')
L.append('\n## 6. 结论一句话\n\n')
L.append('**把预热产物直接复用后，旧 P4 的 582 s 降到 P6 的 223 s（2.61×），pipeline 也终于比按需快 1.42×；但这 2.6× 主要来自“去掉重复安装”，而不是 CTDP——同口径的 native pipeline P2-R 是 219 s，反而略快于 P6。**\n')
(OUT/'final_report.md').write_text(''.join(L))
print('report written')
