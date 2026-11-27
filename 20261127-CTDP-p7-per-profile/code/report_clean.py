import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean'); OUT=BASE/'analysis'
S=json.load(open(OUT/'fresh_summary.json')); R=S['rows']; SP={x['comparison']:x for x in S['speedup']}
def f(x,n=1): return f"{x:.{n}f}"
L=[]
L.append('# CTDP P6：严格空状态 / 完整成本 Pilot\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。每个 method 独立运行，开始时 **无任何包缓存 / 无 CAS / 无 view**；需要的包全部从公网下载。\n\n')
L.append('> 本报告修正上一轮的口径错误：上一轮 P6/P3-R 使用了预置 CTDP CAS，没有重新下载；本轮 P3-R/P6 都从空 `ctdp-out` 开始跑完整 discover/resolve/normalize/aggregate/prefetch/warm-cache/validate，P0-R/P2-R 从空 native cache + 空 HOME 开始走公网。\n\n')
L.append('## 1. 严格空状态\n\n')
L.append('| Method | 起始状态 | 下载 | CTDP prep |\n|---|---|---|---|\n')
L.append('| P0-R | 空 HOME / 空 native cache / 空 view | 公网 npm/yarn/bun | 无 |\n')
L.append('| P2-R | 空 HOME / 空 native cache / 空 view | 公网 | 无 |\n')
L.append('| P3-R | 空 HOME / 空 native cache / 空 view / **空 ctdp-out** | 公网 + CTDP prefetch | discover..validate |\n')
L.append('| P6 | 空 HOME / 空 native cache / 空 view / **空 ctdp-out** | 公网 + CTDP prefetch | discover..validate |\n')
L.append('\n每个 method 使用独立目录，互不共享 cache/CAS/view。\n\n')
L.append('## 2. 完整成本主表\n\n| Method | Prep (s) | Online (s) | **Full (s)** | TTFE | View prep | Attach | Wait | Test | Valid | Hits |\n')
L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
for n in ('P0-R','P2-R','P3-R','P6'):
    r=R[n]; L.append(f"| {n} | {f(r['prep_s'])} | {f(r['online_s'])} | **{f(r['full_s'])}** | {f(r['ttfe_s'])} | {f(r['view_prepare_s'])} | {f(r['attach_s'])} | {f(r['wait_s'])} | {f(r['test_s'])} | {r['valid']}/{r['attempted']} | {r['hits']}/30 |\n")
L.append('\n## 3. 加速\n\n| Comparison | Full speedup | Online speedup | Full Δ |\n|---|---:|---:|---:|\n')
for k,v in SP.items(): L.append(f"| {k} | {f(v['full_speedup'],2)}× | {f(v['online_speedup'],2)}× | {f(v['full_delta_s'])} s |\n")
L.append('\n> 注意方向：`P6 vs P2-R` 的 full_speedup = 246.9/549.2 = 0.45，表示 P2-R 的完整成本是 P6 的 0.45 倍，即 **P2-R 快 2.22×**。\n\n')
L.append('## 4. CTDP 完整准备拆解\n\n| Run | discover | resolve | normalize | aggregate | prefetch | warm-cache | validate | Total |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n')
for n in ('P3-R','P6'):
    st={s['stage']:s['wall_ms']/1000 for s in json.load(open(BASE/n/'results'/f'{n}.json'))['prep_stages']}
    L.append(f"| {n} | {f(st.get('discover',0))} | {f(st.get('resolve',0))} | {f(st.get('normalize',0))} | {f(st.get('aggregate',0))} | {f(st.get('prefetch',0))} | {f(st.get('warm-cache',0))} | {f(st.get('validate',0))} | **{f(sum(st.values()))}** |\n")
L.append('\n## 5. 结论\n\n')
L.append(f"- **完整成本最优是 P2-R：246.9 s**；P0-R 358.8 s；P6 549.2 s；P3-R 580.5 s。\n")
L.append(f"- **P6 完整成本比 P2-R 慢 2.22×，比 P0-R 慢 1.53×**；P6 只在“在线 view + 任务”这一段比 P2-R 快约 3.1%（239.5 vs 246.9），但 309.7 s 的 CTDP 完整准备完全吃掉这点收益。\n")
L.append(f"- **P6 vs P3-R**：完整成本 549.2 vs 580.5，P6 快 5.7%；在线 239.5 vs 253.8，快 6.0%。这是 pipeline 在 view reuse 之上的真实增量，但远不足以弥补相对 native 的 prep。\n")
L.append(f"- **P6 不是全面最优**：TTFE 19.7 s 优于 P2-R 22.8 s，在线 239.5 s 也略优于 P2-R 246.9 s；但 full cost、prep、view wait 都输给 P2-R/P0-R。\n")
L.append(f"- 所有 run 30/30 valid；P6 view 命中 29/30；view 存储约 3.01 GB。\n")
L.append('\n## 6. 限制\n\n')
L.append('- 8 profiles / 30 tasks / 单 seed；不是 64/500/3 seeds。\n')
L.append('- 任务执行仍是 F2P 目标测试（约 68 s 总测试），不是完整 SWE 任务。\n')
L.append('- P0-R/P2-R 的下载由 per-run native cache 承担；没有逐字节网络计量，但 cache/HOME 从空开始，且 cache 约 1.3 GB。\n')
L.append('- P3-R/P6 的 CTDP prep 有逐 stage 网络字节记录（prefetch 约 1 GB）；P5-R 未运行；无 cgroup/带宽限制。\n')
L.append('- 单次运行，prefetch/warm-cache 有测量波动（P3 326.7 vs P6 309.7）。\n')
(OUT/'fresh_report.md').write_text(''.join(L))
print('report written')
