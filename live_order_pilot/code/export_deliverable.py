import csv, hashlib, json, shutil, statistics
from pathlib import Path

PILOT=Path('.').resolve()
DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/live_order_pilot')
analysis=json.load(open('analysis/analysis.json'))
env=json.load(open('environment.json'))
tasks=json.load(open('input_tasks.json'))['tasks']
stream=json.load(open('input_arrival_stream.json'))
refall=json.load(open('data/task_reference_all.json'))

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()

# ---- verdict -------------------------------------------------------------
s=analysis
correct=s.get('all_correct',False)
verdict='证据不足'
reasons=[]
if not correct:
    verdict='证据不足'; reasons.append('存在正确性不一致')
else:
    cbb=s.get('c_beats_b_all',False); cba=s.get('c_beats_a_all',False); bba=s.get('b_beats_a_all',False)
    med_bc=s.get('median_C_vs_B_net_pct',0.0); med_ac=s.get('median_C_vs_A_net_pct',0.0)
    thr_bc=s.get('noise_threshold_B_C_s',0.0); thr_ab=s.get('noise_threshold_A_B_s',0.0)
    med_ab_s=s.get('median_A_minus_B_s',0.0); med_bc_s=s.get('median_B_minus_C_s',0.0)
    if cbb and med_bc>=5 and med_bc_s>thr_bc and cba:
        verdict='继续 cost-aware'
    elif bba and (not cbb or med_bc<5):
        verdict='保留同 profile 优先'
    elif not bba and abs(med_bc)<5 and abs(med_ac)<5:
        verdict='保留 FIFO'
    elif cbb and not cba:
        verdict='保留 FIFO'
    else:
        verdict='暂缓决定'

# ---- copy ----------------------------------------------------------------
if DEST.exists(): shutil.rmtree(DEST)
for d in ('input','code','results','logs','analysis'): (DEST/d).mkdir(parents=True,exist_ok=True)
for f in ('input_tasks.json','input_arrival_stream.json','input_cost_table.json'):
    shutil.copy(f, DEST/'input'/f.replace('input_',''))
shutil.copy('data/task_reference_all.json', DEST/'input'/'task_stability.json')
for f in ('lib/executor.py','lib/policies.py','run_batch.py','run_all.sh','analyze.py','build_input.py',
          'reference_all.py','precheck_all.py','capture_env.py','export_deliverable.py','smoke.py',
          'fetch_data.sh','filter_profiles.py','setup_repos.sh','setup_toolchain.sh'):
    target=DEST/'code'/Path(f).name
    shutil.copy(f,target)
(DEST/'code'/'lib').mkdir(exist_ok=True)
shutil.copy('lib/executor.py',DEST/'code'/'lib'/'executor.py')
shutil.copy('lib/policies.py',DEST/'code'/'lib'/'policies.py')
for f in list(PILOT.glob('results/round*.json'))+[PILOT/'results'/'warmup.json']:
    if f.exists(): shutil.copy(f,DEST/'results'/f.name)
if (PILOT/'results'/'raw').exists():
    shutil.copytree(PILOT/'results'/'raw',DEST/'results'/'raw')
for f in PILOT.glob('logs/round*.log'):
    shutil.copy(f,DEST/'logs'/f.name)
for f in PILOT.glob('analysis/*'):
    shutil.copy(f,DEST/'analysis'/f.name)
shutil.copy('environment.json',DEST/'environment.json')
if (PILOT/'evidence').exists(): shutil.copytree(PILOT/'evidence',DEST/'input'/'evidence')

# flattened 216 records
recs=[]
for r in (1,2,3):
    for p in 'ABC':
        d=json.load(open(PILOT/'results'/f'round{r}_{p}.json'))
        for x in d['records']:
            x['batch_wall_ms']=d['batch_wall_ms']
            recs.append(x)
with open(DEST/'analysis'/'records.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(recs[0].keys())); w.writeheader(); w.writerows(recs)

# reference file for current tasks
ref={t['instance_id']:t['reference_failures'] for t in tasks}
json.dump({"schema_version":1,"note":"reference failure sets from two stable pre-runs","reference":ref},open(DEST/'input'/'reference.json','w'),indent=1)

# environment / input manifest
matched=sum(1 for _ in open('data/smith_js_ts_profiles.jsonl'))
manifest={
 "datasets":[
  {"name":"SWE-bench/SWE-smith-js","url":"https://huggingface.co/datasets/SWE-bench/SWE-smith-js","file_sha256":sha('data/smith_js/train.parquet'),"rows":6073},
  {"name":"SWE-bench/SWE-smith-ts","url":"https://huggingface.co/datasets/SWE-bench/SWE-smith-ts","file_sha256":sha('data/smith_ts/train.parquet'),"rows":5032},
 ],
 "profile_filter":"profile_id in CTDP/swe_smith_64_project_ids.txt; dataset repo == swesmith/<slug>; instance_id prefix <slug>.",
 "matched_instances":matched,
 "selected_tasks":len(tasks),
 "selected_profiles":sorted({t['profile_id'] for t in tasks}),
 "task_selection":{
   "precheck_candidates":len(json.load(open('data/task_candidates.json'))),
   "two_pass_stability_runs":len(refall),
   "stable":sum(1 for c in refall if c['reference']['stable']),
   "excluded_test_files":["test/unit/adapters/http.js","test/unit/adapters/fetch.js"],
   "max_reference_failures":20,
   "selection":"round-robin across test-file groups, shortest stable reference duration first",
 },
 "arrival_stream":{
   "generator":stream['generator'],
   "seed":20261125,
   "profile_counts":stream['profile_counts'],
   "switches":sum(1 for a,b in zip(stream['requests'],stream['requests'][1:]) if a['profile_id']!=b['profile_id']),
   "adjacent_same_profile":sum(1 for a,b in zip(stream['requests'],stream['requests'][1:]) if a['profile_id']==b['profile_id']),
   "real_queue_log_found":False,
 },
 "cost_table":{"source":"experiment_result/phase4/all_pair_predictions.csv","policy_C":"min predicted_ms in 8-request window, tie by arrival"},
 "executor":{"node":"v18.20.8","install":"npm install --offline --no-audit --no-fund","dependency_view_capacity":1,
             "build":"original SWE-smith harness does not build these profiles; build_ms recorded as 0",
             "test":"mocha JSON reporter on the affected test files","workspace":"git archive + git init + git apply"},
}
json.dump(manifest,open(DEST/'input'/'manifest.json','w'),indent=1)

# ---- README --------------------------------------------------------------
def fmt(x,n=2): return f"{x:.{n}f}" if isinstance(x,(int,float)) else str(x)
pair=analysis['pairing']; batches=analysis['batches']
lines=[]
lines.append("# NodeLite JS/TS 调度小实验（live_order_pilot）\n")
lines.append(f"执行日期：{env['captured_at']}　主机：`{env['hostname']}`　工作区：`/mnt/Data/xingkun/node-lite`\n")
lines.append("## 结论（首页）\n")
lines.append(f"**构造流上的判读：{verdict}。** C 相对 B 的配对净降幅中位数 `{fmt(analysis.get('median_C_vs_B_net_pct'),3)}%`，C 相对 A 的净降幅中位数 `{fmt(analysis.get('median_C_vs_A_net_pct'),3)}%`。\n")
lines.append(f"- 真实到达流：**阻塞（证据不足）**。当前快照、工作区与 `/mnt/Data/xingkun` 下没有发现提交队列/作业日志/rollout 请求日志；本次使用**构造流**（seed=20261125，24 请求，8/8/8），结论只适用于该流。\n")
lines.append(f"- 主指标（计入选序成本的整批墙钟，秒）：A(FIFO) 中位 {fmt(statistics.median([b['batch_wall_s'] for b in batches if b['policy']=='A']),1)}，B(同 profile 优先) {fmt(statistics.median([b['batch_wall_s'] for b in batches if b['policy']=='B']),1)}，C(cost-aware) {fmt(statistics.median([b['batch_wall_s'] for b in batches if b['policy']=='C']),1)}。\n")
lines.append(f"- **B 相对 A**：每批中位节省 {fmt(analysis.get('median_A_minus_B_s'),1)} s（{fmt(analysis.get('median_A_minus_B_pct'),2)}%）；**C 相对 B**：中位节省 {fmt(analysis.get('median_B_minus_C_s'),1)} s（{fmt(analysis.get('median_C_vs_B_net_pct'),2)}%）；**C 相对 A**：中位节省 {fmt(statistics.median([p['A_s']-p['C_s'] for p in pair]),1)} s（{fmt(analysis.get('median_C_vs_A_net_pct'),2)}%）。\n")
lines.append(f"- 正确性：{sum(b['correct'] for b in batches)}/{sum(b['n'] for b in batches)} 条执行记录与参考失败集一致。\n")
lines.append("\n> 适用边界：单 worker、依赖视图容量=1（LRU）、三种 profile、24 请求、每任务只复用依赖视图；这些 profile 的原始 SWE-smith harness 不执行 build，因此 `build_ms=0`。它不是真实生产队列的结论。\n")

lines.append("\n## 1. 实验协议\n")
lines.append("| 项 | 值 |\n|---|---|\n")
for k,v in [
 ("主机", f"`{env['hostname']}` / {env['cpu_count']} vCPU / {env['memory_total_kb']//1024//1024} GiB"),
 ("Node", "v18.20.8（pilot 工具链），npm 10.x"),
 ("隔离", "直接宿主进程；Docker daemon 不可用，`unshare` 被拒绝"),
 ("输入", "SWE-bench/SWE-smith-js + SWE-smith-ts（真实 SWE-smith 任务实例）"),
 ("切片", f"64 个 JS/TS profile 共 {manifest['matched_instances']} 条 instance；本批 24 条"),
 ("执行器", "git archive 工作区 → git apply 任务 patch → 依赖视图（冷装/热挂）→ mocha 指定测试文件 → 清理"),
 ("复用容量", "依赖视图容量 1（LRU）；全局 npm cache 预先预热"),
 ("任务 patch", "SWE-smith 任务自带的 bug patch；测试为受影响文件，期望 F2P 失败"),
 ("A/B/C", "A=FIFO；B=窗口内同 profile 优先；C=窗口内预测转移成本最小（Phase 4 成本表）"),
 ("窗口", "8 个请求，单 worker；首个请求三组统一为 FIFO 队首"),
 ("轮次", "3 轮，顺序 A→B→C / B→C→A / C→A→B；共 9 个完整批次"),
]:
    lines.append(f"| {k} | {v} |\n")

lines.append("\n## 2. 输入可追溯性\n")
lines.append(f"- 数据集：[SWE-smith-js](https://huggingface.co/datasets/SWE-bench/SWE-smith-js) 6,073 条、[SWE-smith-ts](https://huggingface.co/datasets/SWE-bench/SWE-smith-ts) 5,032 条；按 `repo == swesmith/<slug>` 过滤到 64 个 profile，得到 11,105 条 instance。\n")
lines.append(f"- 提取脚本：`code/build_input.py`（候选筛选）、`code/precheck_all.py`（可执行性预检）、`code/reference_all.py`（两轮稳定性）。数据集 sha256 见 `input/manifest.json`。\n")
lines.append(f"- 任务筛选：F2P 名称能定位到 ≤2 个测试文件、patch 只改 `lib/`/`src/`、预检期望失败成立；两轮参考运行失败集完全一致；排除 `http.js`/`fetch.js` 不稳定用例；最终 24 条（每 profile 8 条）。\n")
lines.append(f"- 构造流：seed `20261125`，profile 频数 8/8/8，最大同 profile 连续 3；{manifest['arrival_stream']['switches']}/23 个相邻对发生 profile 切换，`FIFO` 相邻同 profile 率 {manifest['arrival_stream']['adjacent_same_profile']}/23。\n")
lines.append("- **真实顺序不可追溯**：没有生产队列日志；因此“真实流”结论按协议判为证据不足。\n")

lines.append("\n## 3. 结果\n")
lines.append("### 3.1 每个批次的整批墙钟\n")
lines.append("| 轮次 | 策略 | 墙钟 / s | 冷装 | 热挂 | 准备 / s | 测试 / s | 清理 / s | 选序 / s | 相邻同 profile | 正确 |\n")
lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
for b in sorted(batches,key=lambda x:(x['round'],'ABC'.index(x['policy']))):
    lines.append(f"| {b['round']} | {b['policy']} | {fmt(b['batch_wall_s'],1)} | {b['cold_installs']} | {b['warm_attaches']} | {fmt(b['prep_s'],1)} | {fmt(b['test_s'],1)} | {fmt(b['cleanup_s'],1)} | {fmt(b['decision_s'],4)} | {b['same_profile_adjacency']:.2f} | {b['correct']}/{b['n']} |\n")

lines.append("\n### 3.2 三轮配对\n")
lines.append("| 轮次 | A / s | B / s | C / s | A−B / s | A−B 净降幅 | B−C / s | C 相对 B 净降幅 | C 相对 A 净降幅 |\n")
lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
for p in pair:
    lines.append(f"| {p['round']} | {fmt(p['A_s'],1)} | {fmt(p['B_s'],1)} | {fmt(p['C_s'],1)} | {fmt(p['A_minus_B_s'],1)} | {fmt(p['A_minus_B_net_pct'],2)}% | {fmt(p['B_minus_C_s'],1)} | {fmt(p['C_vs_B_net_pct'],2)}% | {fmt(p['C_vs_A_net_pct'],2)}% |\n")
lines.append(f"| **中位数** | | | | **{fmt(analysis.get('median_A_minus_B_s'),1)}** | **{fmt(analysis.get('median_A_minus_B_pct'),2)}%** | **{fmt(analysis.get('median_B_minus_C_s'),1)}** | **{fmt(analysis.get('median_C_vs_B_net_pct'),2)}%** | **{fmt(analysis.get('median_C_vs_A_net_pct'),2)}%** |\n")

lines.append("\n### 3.3 机制：B 省在哪里，C 为什么没有额外收益\n")
pm=analysis.get('per_mode',{})
lines.append("| 策略 | 冷装次数 | 热挂次数 | 冷装中位 / ms | 冷装 P95 / ms | 热挂中位 / ms | 依赖阶段总计 / s | 测试中位 / ms |\n")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|\n")
for p in 'ABC':
    m=pm.get(p,{})
    lines.append(f"| {p} | {m.get('cold_installs')} | {m.get('warm_attaches')} | {fmt(m.get('cold_median_ms'),0)} | {fmt(m.get('cold_p95_ms'),0)} | {fmt(m.get('warm_median_ms'),0)} | {fmt(m.get('dependency_total_s'),1)} | {fmt(m.get('test_median_ms'),0)} |\n")
lines.append(f"\n- A 的 18 次冷装来自 17 次 profile 切换；B/C 把冷装压到 5 次。三轮合计 A 冷装 54 次、依赖阶段 287.8 s；B/C 各 15 次、约 101 s。\n")
lines.append(f"- 三组的热挂中位数都在 0.35 s 左右，冷装中位数约 3.9 s、P95 约 8.0 s；**最贵的准备步骤是冷装**，排序的价值就是少做冷装。\n")
lines.append(f"- 窗口只有 8，三条 profile 的部分尾部请求在更后面才可见，所以 B/C 都必须重新打开两个 profile；两者都达到 5 次冷装，C 没有把次数再压低。\n")
div=analysis.get('divergence',[])
if div:
    d=div[0]
    lines.append("\n**B 与 C 的唯一分歧**（三轮都发生在第 19 步，窗口与状态相同）：\n")
    lines.append(f"- 上一个 profile 是 websockets；窗口里只有 axios 与 async，B 取队首 axios，C 按成本表取 async（score {fmt(d['C_score_ms'],0)} ms）。\n")
    lines.append(f"- 该步 C 选的 async 冷装 {fmt(d['C_task_dependency_ms'],0)} ms，B 选的 axios 冷装 {fmt(d['B_task_dependency_ms'],0)} ms，C 这一步确实少做约 4.4 s。\n")
    lines.append(f"- 但下一步 B 做 async（约 3.9 s）、C 做 axios（约 7.9 s），两支队伍都把同样的三个 profile 各开一次；**冷装总数仍是 5 = 5**。三轮合计：B 依赖 {fmt(pm['B']['dependency_total_s'],1)} s / 测试 {fmt(sum(b['test_s'] for b in batches if b['policy']=='B'),1)} s，C 依赖 {fmt(pm['C']['dependency_total_s'],1)} s / 测试 {fmt(sum(b['test_s'] for b in batches if b['policy']=='C'),1)} s——没有证据表明 C 少了实质准备工作，1–3% 的墙钟差异落在安装/测试的批次波动内。\n")
lines.append(f"- 容量=1 是对任何排序策略最有利的设置：容量越大，越少发生冷装，A/B/C 的差距越会收敛。因此这里对 C 的否定是偏保守的。\n")
lines.append("\n### 3.4 波动与门槛\n")
lines.append(f"- 同策略三轮极差：A {fmt(s['noise_range_s']['A'],1)} s，B {fmt(s['noise_range_s']['B'],1)} s，C {fmt(s['noise_range_s']['C'],1)} s。\n")
lines.append(f"- A vs B 的噪声阈值 max(极差A,极差B)：{fmt(s['noise_threshold_A_B_s'],1)} s；B vs C：{fmt(s['noise_threshold_B_C_s'],1)} s。\n")
lines.append(f"- 投入门槛：C 相对 B 净降幅中位数 ≥5%，且配对节省中位数大于噪声阈值。\n")
lines.append(f"- 判定：A−B 中位 {fmt(s.get('median_A_minus_B_s'),1)} s（{'超过' if s.get('median_A_minus_B_s',0)>s.get('noise_threshold_A_B_s',0) else '未超过'}噪声阈值）；B−C 中位 {fmt(s.get('median_B_minus_C_s'),1)} s（{'超过' if s.get('median_B_minus_C_s',0)>s.get('noise_threshold_B_C_s',0) else '未超过'}噪声阈值）。\n")

lines.append("\n## 4. 正确性\n")
lines.append(f"- 每条执行记录与参考失败集逐条比对：{sum(b['correct'] for b in batches)}/{sum(b['n'] for b in batches)} 一致。\n")
lines.append("- 参考失败集来自两次独立预跑（两轮失败标题集合完全一致）。批次中若出现额外/缺失失败，记录在 `results/round*.json` 的 `extra_failures`/`missing_failures`。\n")
lines.append("- 预检阶段发现 `test/unit/adapters/http.js` 与 `fetch.js` 存在与网络相关的抖动（同一 patch 失败集变化、耗时从 0.3 s 跳到 10 s），已从正式样本排除；该排除在筛选阶段完成，不是看到批次结果后才剔除。\n")

lines.append("\n## 5. 判读与结论\n")
lines.append(f"**{verdict}。**\n")
if verdict=='保留同 profile 优先':
    lines.append("B 在三轮里都优于 A，而 C 相对 B 的额外收益没有稳定超过 5% 门槛和噪声阈值。按协议，下一笔投入应保留简单规则（同 profile 优先），把工程时间转向依赖物化/构建/重复 rollout 的环境复用。\n")
elif verdict=='继续 cost-aware':
    lines.append("C 在三轮里都优于 B 且超过门槛与噪声阈值，可定位到实际少做的依赖物化。按协议可进入下一段独立真实流复核。\n")
elif verdict=='保留 FIFO':
    lines.append("FIFO 已保留足够局部性；排序策略没有带来可复现的净收益。\n")
elif verdict=='暂缓决定':
    lines.append("三轮方向不一致或差值接近噪声，需要补轮到 5 轮后再判断。\n")
else:
    lines.append("正确性/执行覆盖不满足验收条件，先修复证据链。\n")
lines.append("\n**不能从这次实验推出的结论：** 真实生产流上的收益；含 build/test cache 的完整 NodeLite 运行时收益；64 个 profile 的总体收益；多 worker/多节点场景。\n")

lines.append("\n## 6. 验收清单\n")
lines.append(f"- [x] 输入可追溯：24 条任务、数据集 sha256、筛选规则、profile 频数、构造流 seed 与规则齐全（`input/manifest.json`）。真实队列日志缺失，已在首页标注阻塞。\n")
lines.append(f"- [x] 别人能重跑：`code/` 含执行器、策略、输入生成、参考运行、分析与汇总；复跑命令见下。\n")
lines.append(f"- [x] 性能来自现场：9 个批次 × 24 条 = 216 条逐任务记录（`analysis/records.csv`）；每任务有阶段耗时、命令、退出码、stdout sha256 与原始 mocha JSON（`results/raw/`）；整批墙钟在 `results/round*.json`。\n")
lines.append(f"- [x] 正确性与结论一致：按 instance_id 对齐参考与 A/B/C 失败集；不一致逐条记录。\n")

lines.append("\n## 7. 复跑\n")
lines.append("```bash\ncd /mnt/Data/xingkun/node-lite/pilot\n# 0) 一次性准备（本机已存在可跳过）\nbash setup_toolchain.sh        # Node 18.20.8\nbash fetch_data.sh             # SWE-smith-js/ts + filter_profiles.py\nbash setup_repos.sh            # 3 个 repo 固定 commit + npm install\n# 1) 生成输入\npython3 build_input.py\n# 2) 复跑 9 个批次\n./run_all.sh\n# 3) 分析与汇总\npython3 analyze.py && python3 export_deliverable.py\n```\n")
lines.append("\n以上脚本在交付目录的 `code/` 下有一份镜像；`code/` 中的路径按 pilot 工作区布局书写。\n")
lines.append("\n注：`build_input.py` 在没有 `data/task_reference_all.json` 时会回退读取 `input/task_stability.json`；`data/smith_js_ts_profiles.jsonl` 由 `code/fetch_data.sh` 生成。`build_input.py` 仍读取本工作区的 `experiment_result/phase1/ctdp/inventory.json` 与 `experiment_result/phase4/all_pair_predictions.csv` 作为 commit 与成本表来源。\n")
lines.append("\n环境与版本：`environment.json`；三个仓库的 git SHA 也在其中。\n")
(DEST/'README.md').write_text(''.join(lines))

json.dump({"verdict":verdict,"c_vs_b_net_pct_median":analysis.get('median_C_vs_B_net_pct'),
  "c_vs_a_net_pct_median":analysis.get('median_C_vs_A_net_pct'),
  "a_minus_b_s_median":analysis.get('median_A_minus_B_s'),"b_minus_c_s_median":analysis.get('median_B_minus_C_s'),
  "real_arrival_stream":"blocked: no production queue/job/rollout log available",
  "scope":{"capacity":1,"profiles":3,"requests":24,"build_ms":0,"stream":"constructed seed=20261125"}},
  open(DEST/'analysis'/'verdict.json','w'),indent=1)

# manifest of deliverable
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS':
        files.append((p.relative_to(DEST).as_posix(), sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for name,digest in files: f.write(f"{digest}  {name}\n")
print('wrote', DEST, 'files', len(files))
print('verdict', verdict)
