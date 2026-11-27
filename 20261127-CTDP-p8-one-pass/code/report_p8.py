import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p8'); OUT=BASE/'analysis'
S=json.load(open(OUT/'p8_summary.json')); R=S['rows']; SP={x['comparison']:x for x in S['speedup']}
def f(x,n=1): return f"{x:.{n}f}" if isinstance(x,(int,float)) else 'NA'
L=[]
L.append('# P8：下载到 CAS + 安装 view 一遍完成（caching proxy pipeline）\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles、30 个真实任务、单 seed。严格空状态：空 HOME / native cache / CAS / view；没有全局 prefetch、没有 warm-cache、没有 validate barrier。\n\n')
L.append('## 1. P8 做了什么\n\n')
L.append('P8 在本地起一个 **caching registry proxy**：\n\n```text\nnpm/yarn/pnpm/bun install view\n  → 本地 proxy（127.0.0.1）\n      → 首次请求：从公网拉 metadata/tarball，写入 CAS，返回\n      → 后续请求：直接读 CAS/本地缓存\n  → 同一次 install 直接得到 node_modules\n  → 捕获为 prepared view\n```\n\n因此没有“先 prefetch 到 CAS、再 install 一遍”的两遍物化；下载和安装 view 是同一次 install。\n\n')
L.append('## 2. 主结果（完整成本）\n\n| Method | Prep | Online | **Full** | TTFE | View prep | Wait | Valid |\n|---|---:|---:|---:|---:|---:|---:|---:|\n')
for n in ('P0-R','P2-R','P3-R','P6','P7','P8'):
    r=R[n]; L.append(f"| {n} | {f(r['prep_s'])} | {f(r['online_s'])} | **{f(r['full_s'])}** | {f(r['ttfe_s'])} | {f(r['view_prepare_s'])} | {f(r['wait_s'])} | {r['valid']}/{r['attempted']} |\n")
L.append('\n## 3. 加速\n\n| Comparison | Full | Online | TTFE |\n|---|---:|---:|---:|\n')
for k,v in SP.items(): L.append(f"| {k} | {f(v['full_speedup'],2)}× | {f(v['online_speedup'],2)}× | {f(v['ttfe_speedup'],2)}× |\n")
L.append('\n> `P8 vs P2-R` 的 full_speedup = 246.9/251.6 = 0.98，表示 P2-R 是 P8 的 0.98 倍，即 **P2-R 快 1.9%**；P8 与 P2 基本持平但略慢。\n\n')
L.append('## 4. P8 的准备拆解\n\n| Profile | One-pass prep |\n|---|---:|\n')
for e in json.load(open(BASE/'P8'/'results'/'P8.json'))['events']:
    if e['event']=='profile_prepare_end': L.append(f"| {e['profile']} | {f(e['ms']/1000)} |\n")
L.append(f"\nProxy 统计：tarballs `{S['proxy']['tarballs']}`，metadata `{S['proxy']['metadata']}`，cache hits `{S['proxy']['hits']}`，tarball bytes `{S['proxy']['bytes']/1e6:.1f} MB`，CAS `{S['cas_bytes']/1e6:.1f} MB`。\n\n")
L.append('## 5. 结论\n\n')
L.append('- **合并成一遍确实有效**：P8 251.6 s，比 P7 的 384.2 s 快 **1.53×**，比 P6 的 549.2 s 快 **2.18×**，比 P3-R 快 **2.31×**，比 P0-R 快 **1.43×**。\n')
L.append('- **但仍没有超过 P2-R**：P8 251.6 vs P2 246.9，P2 快 **1.9%**；P8 的 TTFE 30.1 vs P2 22.8，view prep 277.8 vs 264.1。\n')
L.append('- **差距来自 proxy 层开销**：5,195 个 tarball、3,829 个 metadata 请求、lockfile URL 重写、CAS 写入、HTTP 转发；P2 是 PM 直接下载+安装，少一层代理。\n')
L.append('- **P8 已经是目前最好的 CTDP 变体**：它证明“下载+安装一遍”能追到 native 的水平，但 CTDP 的 CAS 仍然只是多一层中转，没有带来额外吞吐。\n')
L.append('- 全部 30/30 valid；view 命中 29/30；CAS 约 204 MB；view 约 3.01 GB。\n')
L.append('\n## 6. 限制\n\n- 8 profiles/30 tasks/单 seed；任务执行是 F2P 目标测试（约 65 s），不是完整 SWE 任务。\n- Proxy 只覆盖 npm-compatible 请求；yarn classic/berry/pnpm/bun 通过 registry 配置与 lockfile 重写接入；未做 TLS/MITM。\n- 无 cgroup/带宽限制；P5/Full 未运行。\n')
(OUT/'p8_report.md').write_text(''.join(L))
print('written')
