import csv, hashlib, json, shutil, tarfile
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261126-components-speedup-test')
CTDP_EXP=BASE/'code'

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy(src,dst)
if DEST.exists(): shutil.rmtree(DEST)
for d in ('','analysis','figures','code','logs','raw','input'): (DEST/d).mkdir(parents=True,exist_ok=True)
# analysis + figures
for f in ('summary.json','rg_results.csv','rg_speedup.csv','scheduler_results.csv','costdb_speedup.csv',
          'ablation_main_results.csv','module_speedups.csv','predicted_vs_actual.csv','costdb_prediction_summary.csv',
          'correctness.csv','failures.jsonl','final_report.md'):
    if (BASE/'analysis'/f).exists(): cp(BASE/'analysis'/f,DEST/'analysis'/f)
for f in (BASE/'figures').glob('*'):
    if f.is_file(): cp(f,DEST/'figures'/f.name)
# code
for f in (BASE/'code').glob('*.py'):
    cp(f,DEST/'code'/f.name)
# raw results
for f in (BASE/'results').glob('*.json'):
    cp(f,DEST/'raw'/f.name)
# logs archive
logsrc=BASE/'logs'
with tarfile.open(DEST/'logs'/'runner_logs.tar.gz','w:gz') as tar:
    for f in logsrc.glob('*.out'):
        tar.add(f,arcname=f.name)
# manifests
cp(BASE/'profile_manifest.jsonl',DEST/'input'/'profile_manifest.jsonl')
# task manifest
sel=json.load(open(BASE/'state'/'selected_tasks.json')); pre=json.load(open(BASE/'state'/'precheck.json')); order=json.load(open(BASE/'state'/'task_order.json'))
profiles={p['profile_id']:p for p in map(json.loads,open(BASE/'profile_manifest.jsonl'))}
tasks=[]
for x in order:
    pid=x['profile_id']
    # find selected entry
    ent=None
    for t in sel[pid]:
        if t['instance_id']==x['instance_id']: ent=t; break
    ref=None
    for i,t in enumerate(sel[pid]):
        if t['instance_id']==x['instance_id']: ref=pre.get(f"{pid}|{i}"); break
    tasks.append({'task_id':x['instance_id'],'profile_id':pid,'repo_commit':profiles[pid]['commit'],
                  'patch_sha256':hashlib.sha256((ent or {}).get('patch','').encode()).hexdigest(),
                  'test_files':x['files'],'f2p':(ent or {}).get('f2p',[]),'reference_failures':(ref or {}).get('fails_all',[]),
                  'reference_ok':bool((ref or {}).get('expected_ok'))})
with open(DEST/'input'/'task_manifest.jsonl','w') as f:
    for t in tasks: f.write(json.dumps(t)+'\n')
with open(DEST/'input'/'workload_orders.json','w') as f:
    json.dump({'seed':20261126,'order':[t['task_id'] for t in tasks]},f,indent=1)
with open(DEST/'input'/'reference_results.jsonl','w') as f:
    for t in tasks: f.write(json.dumps({'task_id':t['task_id'],'profile_id':t['profile_id'],'failures':t['reference_failures']})+'\n')
# coverage
cov={}
for t in tasks: cov.setdefault(t['profile_id'],0); cov[t['profile_id']]+=1
with open(DEST/'input'/'coverage.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['profile_id','tasks','pm','node'])
    for pid,n in cov.items(): w.writerow([pid,n,profiles[pid]['package_manager'],profiles[pid]['node_version']])
# resource inventory
with open(DEST/'input'/'resource_inventory.jsonl','w') as f:
    for pid,p in profiles.items():
        if pid not in cov: continue
        f.write(json.dumps({'profile_id':pid,'node_runtime':p['node_version'],'package_manager':p['package_manager'],
            'pm_version':p.get('package_manager_version'),'roots':[r['dependency_root'] for r in p['roots']],
            'view_bytes':0,'objects':['node_runtime','package_artifacts','dependency_view','repo_baseline','test_transform_cache']})+'\n')
json.dump({'dependency_view_key':['package_manager','variant','pm_version','node_abi','lock_hash'],
           'reuse_conditions':{'ready':'identity match and object state ready','dirty':'reset or rebuild',
                               'invalid':'switch/materialize','unknown':'rebuild'}},
          open(DEST/'input'/'compatibility_rules.json','w'),indent=1)
# transitions/task/scheduler flatten
inst=[];trans=[];dec=[]
for n in ('rg0','rg1','rg2','a0','c1','c2','c3','c4'):
    p=BASE/'results'/f'{n}.json'
    if not p.exists(): continue
    r=json.load(open(p))
    for x in r['records']:
        x['run_id']=n; x['mode']=r['mode']; x['policy']=r['policy']; inst.append(x)
    for x in r['transitions']: x['run_id']=n; trans.append(x)
    for x in r['decisions']: x['run_id']=n; dec.append(x)
with open(DEST/'task_runs.jsonl','w') as f:
    for x in inst: f.write(json.dumps(x)+'\n')
with open(DEST/'transition_runs.jsonl','w') as f:
    for x in trans: f.write(json.dumps(x)+'\n')
with open(DEST/'scheduler_decisions.jsonl','w') as f:
    for x in dec: f.write(json.dumps(x)+'\n')
with open(DEST/'action_spans.jsonl','w') as f:
    for x in inst:
        for j,c in enumerate(x.get('commands',[])):
            f.write(json.dumps({'run_id':x['run_id'],'task_id':x['task_id'],'action_id':f"{x['task_id']}:{j}",
                'resource_kind':'dependency_view','action':'install' if not x['cache_hit'] else 'attach',
                'command':c.get('command'),'wall_ms':c.get('ms'),'exit_code':c.get('rc')})+'\n')
# batch summaries
with open(DEST/'batch_runs.jsonl','w') as f:
    for n in ('rg0','rg1','rg2','a0','c1','c2','c3','c4'):
        p=BASE/'results'/f'{n}.json'
        if p.exists():
            r=json.load(open(p)); f.write(json.dumps({k:v for k,v in r.items() if k not in ('records','transitions','decisions')})+'\n')
# pair manifest from observed transitions
seen={}
for x in trans:
    if x['source_profile_id'] and x['source_profile_id']!=x['target_profile_id']:
        seen[(x['source_profile_id'],x['target_profile_id'])]=1
with open(DEST/'input'/'pair_manifest.jsonl','w') as f:
    for s,t in seen: f.write(json.dumps({'source_profile_id':s,'target_profile_id':t,'evidence':'observed_in_pilot','independent_repeats':0})+'\n')
# preparation
prep=[{'module':'CTDP','stage':'main_10profiles_total','wall_ms':839254,'source':'ctdp_only/logs/ctdp_prep/stages.jsonl'},
      {'module':'CTDP','stage':'async_single_profile_estimate','wall_ms':30000,'source':'ctdp-async-out logs'},
      {'module':'CTDP','stage':'A0_B2_prewarm_7profiles','wall_ms':158702,'source':'ctdp_only/preparation_runs.jsonl'},
      {'module':'CTDP','stage':'A0_B2_prewarm_async','wall_ms':5100,'source':'measured this run'}]
with open(DEST/'preparation_runs.jsonl','w') as f:
    for x in prep: f.write(json.dumps(x)+'\n')
# costdb frozen / provenance
pairs={}
for r in csv.DictReader(open('/mnt/Data/xingkun/node-lite/experiment_result/phase4/all_pair_predictions.csv')):
    if r['source_profile_id'] in profiles and r['target_profile_id'] in profiles:
        pairs[f"{r['source_profile_id']}|{r['target_profile_id']}"]={'predicted_ms':float(r['predicted_ms']),'shared_object_count':int(r['shared_object_count'])}
json.dump({'source':'experiment_result/phase4/all_pair_predictions.csv','pairs':pairs},open(DEST/'costdb_frozen.json','w'),indent=1)
json.dump({'schema_version':1,'calibration_environment':'env:7a9cda66bc6b151a7886 (historical)','recalibrated_this_round':False,
           'calibration_cost':'not measured / external prior','note':'predicted_ms includes build/invalidation costs; TaskRunner only exercises dependency_view + tests'},
          open(DEST/'costdb_provenance.json','w'),indent=1)
with open(DEST/'costdb_coverage.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['pairs','exact','proxy','unknown']); w.writerow([len(pairs),len(pairs),0,0])
(DEST/'calibration_summary.md').write_text('# CostDB calibration\n\n本轮未重新校准；沿用 Phase 4 历史先验（见 costdb_provenance.json）。预测含 build/invalidation 成本，与本次 TaskRunner 实际执行的 dependency-view + test 口径不同，因此预测误差不能直接解释为模型质量。\n')
# storage / correctness / isolation / failures
shutil.copy(BASE/'analysis'/'correctness.csv',DEST/'analysis'/'correctness.csv')
shutil.copy(BASE/'analysis'/'failures.jsonl',DEST/'failures.jsonl')
iso={'workspace_retained':False,'cache_capacity':2,'cache_policy':'LRU per dependency-view key','note':'each task workspace removed after execution; caches only retain prepared dependency views'}
open(DEST/'isolation_checks.jsonl','w').write(json.dumps(iso)+'\n');
# acceptance
acc={'A1':'PARTIAL','A2':'PASS (pilot)','A3':'PARTIAL','A4':'PARTIAL','A5':'PASS (pilot)','A6':'PARTIAL',
     'A7':'NOT RUN','A8':'PARTIAL','A9':'PARTIAL','A10':'PASS (pilot)','A11':'PARTIAL','A12':'PARTIAL',
     'overall':'PARTIAL - Pilot only; Full 64 profiles/500 tasks/3 seeds/100 pairs not run'}
json.dump(acc,open(DEST/'acceptance.json','w'),indent=1)
# docs
(DEST/'implementation_audit.md').write_text('# Implementation audit\n\n- 真实 TaskRunner 执行 source checkout、真实安装/attach dependency view、git apply 任务 patch、真实测试与 cleanup。\n- RG0 每个任务重新安装；RG1/RG2 使用容量 2 的 dependency-view 缓存；RG2 以对象键建模，但 pilot 中 8 个 profile 没有共享相同 key，因此行为接近 RG1。\n- A0 使用前序 B2 原生缓存；A1/A2/A3 使用本地 CTDP CAS registry + native cache。\n- CostDB 使用 Phase 4 冻结 pair 预测；未使用未来耗时。\n- 未实现 browser/DB/常驻服务对象；未做 100-pair × 3 重复、500 tasks、3 seeds。\n')
with open(DEST/'protocol_changes.jsonl','w') as f:
    for x in [
      {'change':'Full -> Pilot','reason':'资源与时间预算；未声称 Full'},
      {'change':'500 tasks -> 30 tasks','reason':'Pilot 阶段'},
      {'change':'3 seeds -> 1 seed','reason':'Pilot 阶段'},
      {'change':'100 pairs x3 -> observed transitions only','reason':'未做独立 pair 重复'},
      {'change':'RG2 capacity 2','reason':'与 RG1 同预算'},
      {'change':'CostDB calibration reused Phase 4 prior','reason':'本轮未重新校准'}]:
        f.write(json.dumps(x)+'\n')
(DEST/'reproduction.md').write_text('# Reproduction\n\n## 1. View/context\n`views/` 由 `code/prep_views2.py` 生成（真实 CTDP M 安装）；`ctdp-only` 与 `ctdp-async-out` 提供本地 CAS registry。\n\n## 2. Run\n```bash\ncd /mnt/Data/xingkun/node-lite/rg_cdb/code\npython3 precheck_tasks.py\npython3 run_experiments.py --seed 20261126 --capacity 2\n```\n\n## 3. Analyze\n```bash\npython3 analyze_rg.py\n.venv/bin/python figures_rg.py  # 或 /mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python\npython3 report_rg.py\npython3 export_rg.py\n```\n\n## 4. Limits\nPilot only: 8 profiles, 30 tasks, 1 seed, capacity 2; no 100-pair repeats, 500-task, 3-seed Full.\n')
(DEST/'README.md').write_text('# experiment_result/20261126-components-speedup-test\n\nPilot-only RG + CostDB experiments. See `final_report.md` and `analysis/`.\n\n- 8 profiles / 30 real SWE-smith tasks / 1 seed / capacity 2\n- RG0/RG1/RG2, C0–C4, A0–A3\n- Full (64 profiles / 500 tasks / 3 seeds / 100 pairs) NOT RUN; status PARTIAL.\n')
# explicit NOT RUN / auxiliary files
open(DEST/'pair_runs.jsonl','w').write(json.dumps({'status':'NOT RUN','reason':'Pilot only; 100 pairs x 3 independent repeats not executed; observed transitions are in transition_runs.jsonl'})+'\n')
open(DEST/'costdb_calibration_runs.jsonl','w').write(json.dumps({'status':'NOT RUN','reason':'CostDB reused from Phase 4 frozen prior; no fresh calibration this round'})+'\n')
with open(DEST/'decision_overhead.csv','w',newline='') as f:
    import csv as _csv
    w=_csv.writer(f); w.writerow(['run','decision_total_ms','decision_count','decision_p50_ms'])
    for n in ('rg0','rg1','rg2','a0','c1','c2','c3','c4'):
        rp=BASE/'results'/f'{n}.json'
        if not rp.exists(): continue
        rr=json.load(open(rp)); ds=[x['decision_ms'] for x in rr['decisions']]
        w.writerow([n,sum(ds),len(ds),(sorted(ds)[len(ds)//2] if ds else 0)])
open(DEST/'arrival_sensitivity.csv','w').write('status,reason\nNOT RUN,"grouped-input supplementary档 not executed in Pilot"\n')
# pilot summary
S=json.load(open(BASE/'analysis'/'summary.json'))
lines=['# RG + CostDB Pilot Summary\n\n','Status: PARTIAL (Pilot only: 8 profiles, 30 tasks, 1 seed, capacity 2). Full not run.\n\n',
 '| Run | Makespan (s) | Env (s) | Valid | Cache hits/misses |\n|---|---:|---:|---:|---:|\n']
for n,r in S['runs'].items():
    lines.append(f"| {n} | {r['makespan_s']:.1f} | {r['env_total_s']:.1f} | {r['valid']}/{r['attempted']} | {r['cache_hits']}/{r['cache_misses']} |\n")
(DEST/'pilot_summary.md').write_text(''.join(lines))
# storage_runs.csv
import csv as _csv
with open(DEST/'storage_runs.csv','w',newline='') as f:
    w=_csv.writer(f); w.writerow(['run','persistent_env_storage_bytes','cache_hits','cache_misses','evictions'])
    for n,r in S['runs'].items():
        w.writerow([n,r['storage_bytes'],r['cache_hits'],r['cache_misses'],r['evictions']])
# final report copy
if (BASE/'analysis'/'final_report.md').exists(): cp(BASE/'analysis'/'final_report.md',DEST/'final_report.md')
# checksums
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(DEST).as_posix(),sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for n,d in files: f.write(f"{d}  {n}\n")
print('exported',DEST,'files',len(files))
