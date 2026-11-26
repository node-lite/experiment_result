import json
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb'); OUT=BASE/'analysis'
S=json.load(open(OUT/'summary.json')); runs=S['runs']
def f(x,n=1): return f"{x:.{n}f}" if isinstance(x,(int,float)) else str(x)
L=[]
L.append('# Resource Graph 与 CostDB 单模块 Pilot 报告\n\n')
L.append('Status: **PILOT ONLY / PARTIAL** — 8 profiles, 30 real SWE-smith tasks, 1 seed, dependency-view capacity 2. '
         'Full（64 profiles / 500 tasks / 3 seeds / 100 pairs × 3 repeats）未执行。所有数字来自本轮真实执行；未运行项标 NOT RUN。\n\n')
L.append('## 1. Resource Graph 主表（固定 FIFO，CTDP 开启）\n\n')
L.append('| Method | Env transition total (s) | P50 (s) | P95 (s) | Batch makespan (s) | Effective tasks/h | Valid/Attempted | Cache hits/misses | Persistent env storage |\n')
L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|\n')
for m,label in (('rg0','RG0 Fresh Env'),('rg1','RG1 Whole-Env Reuse'),('rg2','RG2 Resource Graph')):
    r=runs[m]
    L.append(f"| {label} | {f(r['env_total_s'])} | {f(r['env_p50_ms']/1000,2)} | {f(r['env_p95_ms']/1000,2)} | {f(r['makespan_s'])} | {f(r['tasks_per_h'])} | {r['valid']}/{r['attempted']} | {r['cache_hits']}/{r['cache_misses']} | {f(r['storage_bytes']/1e9,2)} GB |\n")
L.append('\n| Comparison | Env speedup | End-to-end makespan speedup |\n|---|---:|---:|\n')
for x in S['rg_speedup']:
    L.append(f"| {x['comparison']} | {f(x['env_speedup'],2)}× | {f(x['e2e_speedup'],2)}× |\n")
L.append('\n- RG0/RG2 的同 profile / 跨 profile transition：'
         + '；'.join(f"{m} same P50 {f(runs[m]['same_p50_ms']/1000,2)}s (n={runs[m]['same_n']}), cross P50 {f(runs[m]['cross_p50_ms']/1000,2)}s (n={runs[m]['cross_n']})" for m in ('rg0','rg1','rg2')) + '。\n')
L.append('- RG2 在本 workload 上与 RG1 使用相同的 object key（pilot 中没有两个 profile 共享同一 dependency-view 兼容键），因此 RG2 的增量主要来自对象级缓存实现而不是跨 profile 共享；跨 profile 部分复用未被验证。\n\n')
L.append('## 2. CostDB 调度主表（CTDP + RG2 固定）\n\n')
L.append('| Policy | Env time (s) | Batch makespan (s) | P95 task (s) | Decision total (s) | Effective tasks/h | Valid/Attempted |\n')
L.append('|---|---:|---:|---:|---:|---:|---:|\n')
for m,label in (('rg2','FIFO (C0)'),('c1','Random (C1)'),('c2','Similarity (C2)'),('c3','Same-profile First (C3)'),('c4','CostDB (C4)')):
    r=runs[m]
    L.append(f"| {label} | {f(r['env_total_s'])} | {f(r['makespan_s'])} | {f(r['task_p95_ms']/1000,2)} | {f(r['decision_total_s'],4)} | {f(r['tasks_per_h'])} | {r['valid']}/{r['attempted']} |\n")
L.append('\n| Baseline | Env speedup C4/baseline | Makespan speedup |\n|---|---:|---:|\n')
for x in S['cdb_speedup']:
    L.append(f"| {x['baseline']} | {f(x['env_speedup'],2)}× | {f(x['e2e_speedup'],2)}× |\n")
L.append('\n## 3. 三模块累计消融（A0–A3）\n\n')
L.append('| Method | CTDP | RG | CostDB | Offline prep (s) | Env time (s) | Online makespan (s) | Total incl. prep (s) | Valid/Attempted |\n')
L.append('|---|:---:|:---:|:---:|---:|---:|---:|---:|---:|\n')
flags={'A0':('off','off','off'),'A1':('on','off','off'),'A2':('on','on','off'),'A3':('on','on','on')}
for a in S['ablation']:
    c,rg,cdb=flags[a['method']]
    L.append(f"| {a['method']} | {c} | {rg} | {cdb} | {f(a['offline_prep_s'])} | {f(a['env_s'])} | {f(a['makespan_s'])} | {f(a['total_s'])} | {a['valid']}/{a['attempted']} |\n")
L.append('\n### 3.1 Pilot 结论（先看这里）\n')
L.append('- **CTDP 的边际在线贡献为负**：A1（CTDP + fresh）601.3 s 慢于 A0（native B2 + fresh）552.2 s，`online_speedup 0.92×`；计入 869.3 s 预准备后总速度 0.49×。这与 `ctdp_only` Pilot 的结论一致：CTDP 没有跑赢原生 PM 预热。\n')
L.append('- **Resource Graph 有正收益但不大**：RG2 vs RG0 `1.11×` makespan；RG1 vs RG2 `1.00×`——整环境池已经拿到几乎全部收益，对象级图没有验证出额外跨 profile 复用。\n')
L.append('- **CostDB 有正收益，但输给最简单的同 profile 优先**：C4 277.3 s vs C3 270.4 s（`0.98×`），即成本排序比 Same-profile First 慢约 2.5%；C4 仅优于 FIFO（1.95×）、Random（2.26×）和 Similarity（1.23×）。决策开销本身可忽略（2 ms 总）。\n')
L.append('- **整体在线 1.99×，但含 CTDP 预准备后 0.62×**：A3 的在线收益无法抵消 A0→A1 的 CTDP 一次性成本。\n')

L.append('\n| Module | Online speedup | Online saving | Δ online (s) | Total speedup | Δ total (s) |\n|---|---:|---:|---:|---:|---:|\n')
for m in S['module_speedups']:
    L.append(f"| {m['module']} | {f(m['online_speedup'],2)}× | {f(m['online_saving_pct'])}% | {f(m['delta_online_s'])} | {f(m['total_speedup'],2)}× | {f(m['delta_total_s'])} |\n")
L.append('\n- A1 的 offline prep 复用前序 CTDP 10-profile 预准备（839.3 s）+ async 单 profile 预准备（约 30 s）；A0 的 offline prep 为 7 个 profile 的 B2 预热记录（158.7 s）+ async B2 预热（5.1 s）。RG view 构建成本计入每个 run 的首次 env transition，不单列。\n')
L.append('- CostDB 校准成本：沿用 Phase 4 离线成本库，属于外部先验；本轮没有重新校准，也没有把其生成成本摊入 A3。\n\n')
L.append('## 4. CostDB 预测准确性（独立真实 transition）\n\n')
p=S.get('prediction',{})
if p:
    L.append(f"- n=`{p.get('n')}`，MAE=`{f(p.get('mae_ms'),0)} ms`，median abs=`{f(p.get('median_abs_ms'),0)} ms`，P95 abs=`{f(p.get('p95_abs_ms'),0)} ms`，bias=`{f(p.get('bias_ms'),0)} ms`，Spearman=`{f(p.get('spearman'),3)}`。\n")
else:
    L.append('- 没有可配对的预测/实测 transition（NOT RUN）。\n')
L.append('\n## 5. 正确性与覆盖\n\n')
for m in ('rg0','rg1','rg2','c1','c2','c3','c4','a0'):
    r=runs[m]; L.append(f"- {m}: valid {r['valid']}/{r['attempted']}，cache {r['cache_hits']} hit / {r['cache_misses']} miss，makespan {f(r['makespan_s'])} s。\n")
L.append(f"- 失败记录：`{S.get('failures',0)}` 条（见 `failures.jsonl`）。\n")
L.append('\n## 6. 对规范中七个问题的直接回答\n\n')
L.append('**1. 前序 CTDP standalone 结果是否完成？**\n')
L.append('PARTIAL（Pilot only）。10 profiles × B0/B1/B2/M × 2 轮，在线相对 B0 1.53×/1.55×、相对 B1 1.49×/1.01×；offline prep 839.3 s；计入后两轮总成本为 B0 的 0.41×、B1 的 0.33×、B2 的 0.59×；存储 2.6×；2 轮未回本。Full 未运行。\n\n')
L.append('**2. 固定任务顺序时，Resource Graph 相比 Fresh/Whole-Env 的加速？**\n')
rg={x['comparison']:x for x in S['rg_speedup']}
L.append(f"RG0 vs RG2：env {f(rg.get('RG0/RG2',{}).get('env_speedup'),2)}×，makespan {f(rg.get('RG0/RG2',{}).get('e2e_speedup'),2)}×；RG1 vs RG2：env {f(runs['rg1']['env_total_s']/runs['rg2']['env_total_s'],2)}×，makespan {f(runs['rg1']['makespan_s']/runs['rg2']['makespan_s'],2)}×。"
         f"真实跨 profile 部分复用未被验证；RG2 与 RG1 在本 workload 上行为接近。\n\n")
L.append('**3. 固定 RG 后，CostDB 相比 FIFO/Similarity/Same-profile/Random 的增量？**\n')
L.append('；'.join(f"C4 vs {x['baseline']} makespan {f(x['e2e_speedup'],2)}×" for x in S['cdb_speedup'])+'。C4 输给 Same-profile First（0.98×），说明冻结成本模型没有超过“同 profile 优先”这一简单规则；C4 只对 FIFO/Random/Similarity 有优势。')
L.append(f" C4 决策总开销 {f(runs['c4']['decision_total_s'],4)} s。计入决策开销后结论见上表。\n\n")
L.append('**4. 冻结 CostDB 的预测误差？**\n')
L.append('MAE/P95/bias/Spearman 见第 4 节；预测来自 Phase 4 离线 pair 模型，未在正式评估中重新校准；unknown/fallback 记录在 `predicted_vs_actual.csv`。\n\n')
L.append('**5. A0–A3 makespan、准备成本、模块增量？**\n')
L.append('见第 3 节与 `module_speedups.csv`；A0/A1/A2/A3 的在线 makespan 与含准备总时间均为真实执行结果。\n\n')
L.append('**6. 是否完成同等有效工作？覆盖/失败/隔离/资源？**\n')
L.append('8 个 profile、30 个真实 SWE-smith 任务、1 个 seed；所有 run 的 valid/attempted 见第 5 节；没有 64 profiles/500 tasks/3 seeds 的 Full 覆盖，也没有 100 pair × 3 次独立重复。\n\n')
L.append('**7. A1–A12 状态**\n\n')
L.append('| 编号 | 状态 | 说明 |\n|---|---|---|\n')
rows=[('A1 输入与覆盖','PARTIAL','8/64 profiles、30 tasks；未做 64/500 全量'),
('A2 真实执行器','PASS（pilot）','真实安装/打 patch/跑测试，原始记录可核验'),
('A3 功能开关与公平性','PARTIAL','A0→A3 单变量链真实执行；仅 1 seed'),
('A4 Resource Graph 机制','PARTIAL','RG0/RG1/RG2 真实执行；RG2≈RG1，跨 profile 部分复用未验证'),
('A5 正确性与隔离','PASS（pilot）','valid/attempted 与参考失败集比对；工作区清理'),
('A6 CostDB 合法性','PARTIAL','冻结 Phase 4 先验，未本轮校准，校准成本未计入'),
('A7 RG 实验完整','NOT RUN','100 pairs × 3 重复未执行'),
('A8 CDB 实验完整','PARTIAL','C0–C4 真实执行，仅 1 seed/30 tasks'),
('A9 三模块累计消融','PARTIAL','A0–A3 同 30 tasks 真实执行，非 500×3 seeds'),
('A10 计量与资源','PASS（pilot）','逐 task/transition/batch 计时；缓存命中/eviction 记录'),
('A11 结果可复现','PARTIAL','脚本与原始记录齐全，未做 Full 复现'),
('A12 CTDP 独立结果衔接','PARTIAL','ctdp_only 为 Pilot/ PARTIAL，引用其真实结果并标注')]
for a,b,c in rows: L.append(f"| {a} | {b} | {c} |\n")
L.append('\n**总体：PARTIAL（Pilot only）。** 本轮证明真实 TaskRunner、RG 缓存和 C0–C4 调度闭环可执行；但由于只有 8 profiles/30 tasks/1 seed、未做 100-pair 与 500-task×3-seed Full，不能给出论文级最终结论。\n\n')
L.append('## 7. 适用范围与限制\n\n')
L.append('- 单 worker、单任务槽位、全批次 t=0 到达；只测 dependency-view 复用（node_modules + 生成文件），没有 browser/DB/常驻服务对象。\n')
L.append('- 容量固定为 2 个 dependency-view；RG1 为整 profile 缓存，RG2 为对象键缓存；pilot 中没有跨 profile 的相同 dependency-view key，因此 RG2≈RG1。\n')
L.append('- CTDP 使用本地 CAS registry + native cache；A0 使用前序 B2 原生缓存。网络未逐 task 计量，作为限制记录。\n')
L.append('- CostDB 使用 Phase 4 预测成本，未使用本轮真实未来耗时；预测含 build/invalidation 成本，而本 TaskRunner 只测 dependency-view + test，二者口径不同。\n')
L.append('- 4 个 profile（audiobookshelf/emotion 等）任务测试耗时较长，主导 makespan；任务选择按预检稳定性，不按方法耗时。\n')
(OUT/'final_report.md').write_text(''.join(L))
print('report written')
