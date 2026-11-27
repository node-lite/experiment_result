import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p7'); OUT=BASE/'analysis'
S=json.load(open(OUT/'p7_summary.json')); R=S['rows']; SP={x['comparison']:x for x in S['speedup']}
def f(x,n=1): return f"{x:.{n}f}" if isinstance(x,(int,float)) else 'NA'
L=[]
L.append('# P7：CTDP 按 profile 切片 prefetch + view reuse\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。P7 从空 HOME / 空 native cache / 空 CAS / 空 view 开始；全局只做 discover/resolve/normalize/aggregate（25.2 s），不做全量 prefetch barrier；每个 profile 的 prefetch 在任务执行期间按需/后台执行。\n\n')
L.append('## 1. 主结果（完整成本）\n\n| Method | Prep | Online | **Full** | TTFE | View prep | Wait | Valid |\n|---|---:|---:|---:|---:|---:|---:|---:|\n')
for n in ('P0-R','P2-R','P3-R','P6','P7'):
    r=R[n]; L.append(f"| {n} | {f(r['prep_s'])} | {f(r['online_s'])} | **{f(r['full_s'])}** | {f(r['ttfe_s'])} | {f(r['view_prepare_s'])} | {f(r['wait_s'])} | {r['valid']}/{r['attempted']} |\n")
L.append('\n## 2. P7 相对其他方法\n\n| Comparison | Full | Online | TTFE |\n|---|---:|---:|---:|\n')
for k,v in SP.items(): L.append(f"| {k} | {f(v['full_speedup'],2)}× | {f(v['online_speedup'],2)}× | {f(v['ttfe_speedup'],2)}× |\n")
L.append('\n> 方向：`P7 vs P2-R` 的 full_speedup = 246.9/384.2 = 0.64，表示 P2-R 的完整成本是 P7 的 0.64 倍，即 **P2-R 快 1.56×**。\n\n')
L.append('## 3. P7 的 profile 准备拆解\n\n| Profile | Prefetch | View install | Total |\n|---|---:|---:|---:|\n')
for e in json.load(open(BASE/'P7'/'results'/'P7.json'))['events']:
    if e['event']=='profile_prepare_end':
        L.append(f"| {e['profile']} | {f((e.get('prefetch_ms') or 0)/1000)} | {f((e.get('view_ms') or 0)/1000)} | {f(e['ms']/1000)} |\n")
L.append('\n## 4. 结论\n\n')
L.append(f"- **P7 比 P6 快 1.43×**（384.2 vs 549.2）：去掉 309.7 s 的全局 prefetch barrier 确实有效。\n")
L.append(f"- **但 P7 仍然输给 P2-R 1.56×**（384.2 vs 246.9），也略输给 P0-R（384.2 vs 358.8，P0 快 7%）。\n")
L.append(f"- **P7 的准备工作量反而更大**：8 个 profile 的 prefetch + view install 合计 447.8 s，后台活跃 403.4 s；而 P2-R 的 view 准备合计 264.1 s。\n")
L.append(f"- **重叠仍然很小**：P7 真实重叠只有 5.7 s（1.4%），任务累计等待 198.0 s；因为 30 个任务总测试只有 64.3 s，而 8 个 profile 的 per-profile 准备要 403 s。\n")
L.append(f"- **首任务被拖慢**：P7 TTFE 45.3 s，P2-R 22.8 s；第一个 profile 的 prefetch+view 有 44.4 s，无法隐藏。\n")
L.append(f"- 全部 run 30/30 valid；P7 view 命中 29/30。\n")
L.append('\n## 5. 为什么 P7 还是不如 P2\n\n')
L.append('P7 每个 profile 做两件事：先 `prefetch` 下载到 CAS，再 `view install` 从本地 registry 安装；P2 只做一次“下载 + 安装 view”。\n\n')
L.append('- P7 的 per-profile prefetch 合计仍要下载/处理 artifact，而且拆成 8 次进程/8 次计划，固定开销更大；\n')
L.append('- P2 的 native PM 在 install 时直接下载并写入 view，一次完成；P7 是“CAS 下载 + 再物化”两遍；\n')
L.append('- P7 的 `view_prepare_s` 447.8 s > P2 的 264.1 s，说明切片减少了 barrier，但没有减少总准备量，反而增加了固定开销；\n')
L.append('- 任务窗口只有 64 s，后台 403 s 无法被隐藏，任务等待 198 s。\n')
L.append('\n## 6. 限制\n\n- 8 profiles / 30 tasks / 单 seed；任务执行是 F2P 目标测试（约 64 s），不是完整 SWE 任务。\n- P7 使用共享 CAS 的 per-profile out；per-profile prefetch 有 8 次进程开销。\n- 无 cgroup/带宽限制；P5/Full 未运行。\n')
(OUT/'p7_report.md').write_text(''.join(L))
print('written')
