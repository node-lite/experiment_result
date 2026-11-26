import csv, hashlib, json, shutil, tarfile
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_work'); DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/ctdp_pipelined')
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(s,d): d.parent.mkdir(parents=True,exist_ok=True); shutil.copy(s,d)
if DEST.exists(): shutil.rmtree(DEST)
for d in ('','analysis','figures','code','logs','raw','input'): (DEST/d).mkdir(parents=True,exist_ok=True)
for f in ('pilot_main_results.csv','overlap_summary.csv','speedup.csv','per_pm_results.csv','summary.json','final_report.md'):
    if (BASE/'analysis'/f).exists(): cp(BASE/'analysis'/f,DEST/'analysis'/f)
for f in (BASE/'figures').glob('*'):
    if f.is_file(): cp(f,DEST/'figures'/f.name)
for f in (Path(__file__).parent).glob('*.py'): cp(f,DEST/'code'/f.name)
for f in (BASE/'results').glob('*.json'): cp(f,DEST/'raw'/f.name)
# logs
with tarfile.open(DEST/'logs'/'runner_logs.tar.gz','w:gz') as tar:
    for f in (BASE/'logs').glob('*.out'): tar.add(f,arcname=f.name)
# inputs
for f in ('profile_manifest.jsonl',):
    cp(RG/f,DEST/'input'/f)
S=json.load(open(BASE/'analysis'/'summary.json')) if (BASE/'analysis'/'summary.json').exists() else {'rows':{},'speedup':[]}
# task manifest/order/reference
sel=json.load(open(RG/'state'/'selected_tasks.json')); pre=json.load(open(RG/'state'/'precheck.json')); order=json.load(open(RG/'state'/'task_order.json'))
profs={p['profile_id']:p for p in map(json.loads,open(RG/'profile_manifest.jsonl'))}
with open(DEST/'input'/'task_manifest.jsonl','w') as f:
    for x in order:
        pid=x['profile_id']; ent=None; ref=None
        for i,t in enumerate(sel[pid]):
            if t['instance_id']==x['instance_id']: ent=t; ref=pre.get(f"{pid}|{i}"); break
        f.write(json.dumps({'task_id':x['instance_id'],'profile_id':pid,'repo_commit':profs[pid]['commit'],
            'test_files':x['files'],'patch_sha256':hashlib.sha256(ent['patch'].encode()).hexdigest(),
            'reference_failures':(ref or {}).get('fails_all',[]),'reference_ok':bool((ref or {}).get('expected_ok'))})+'\n')
json.dump({'seed':20261126,'order':[x['instance_id'] for x in order]},open(DEST/'input'/'task_order.json','w'),indent=1)
with open(DEST/'input'/'reference_results.jsonl','w') as f:
    for x in order:
        pid=x['profile_id']; ref=None
        for i,t in enumerate(sel[pid]):
            if t['instance_id']==x['instance_id']: ref=pre.get(f"{pid}|{i}"); break
        f.write(json.dumps({'task_id':x['instance_id'],'profile_id':pid,'failures':(ref or {}).get('fails_all',[])})+'\n')
# lockfile provenance from ctdp
ctdp=Path('/mnt/Data/xingkun/node-lite/ctdp_only/ctdp-out/resolution.json')
if ctdp.exists():
    with open(DEST/'input'/'lockfile_provenance.jsonl','w') as f:
        for p in json.load(open(ctdp)).get('profiles',[]):
            f.write(json.dumps({k:p.get(k) for k in ('profile_id','dependency_root','package_manager','package_manager_version','resolution_mode','source_lockfile','resolved_lockfile','source_lockfile_sha256','resolved_lockfile_sha256','lockfile_changed')})+'\n')
# flatten runs
taskrows=[]; events=[]; artifacts=[]; prefs=[]; caches=[]
for n in ('P0','P1','P2','P3','P4'):
    p=BASE/'results'/f'{n}.json'
    if not p.exists(): continue
    d=json.load(open(p))
    for r in d['records']:
        r['run_id']=n; r['provider']=d['provider']; r['policy']=d['policy']; taskrows.append(r)
    for e in d['events']:
        e['run_id']=n; events.append(e)
        if e['event']=='bg_start': prefs.append({'run_id':n,'profile':e.get('profile'),'decision':'background_prewarm','ts_ns':e['ts_ns']})
        if e['event']=='bg_end': artifacts.append({'run_id':n,'profile':e.get('profile'),'kind':'prewarm','ms':e.get('ms'),'ok':e.get('ok'),'ts_ns':e['ts_ns']})
        if e['event']=='bg_end': caches.append({'run_id':n,'profile':e.get('profile'),'event':'prewarm_end','ms':e.get('ms')})
with open(DEST/'task_runs.jsonl','w') as f:
    for x in taskrows: f.write(json.dumps(x)+'\n')
with open(DEST/'stage_events.jsonl','w') as f:
    for x in events: f.write(json.dumps(x)+'\n')
with open(DEST/'artifact_events.jsonl','w') as f:
    for x in artifacts: f.write(json.dumps(x)+'\n')
with open(DEST/'prefetch_decisions.jsonl','w') as f:
    for x in prefs: f.write(json.dumps(x)+'\n')
with open(DEST/'cache_events.jsonl','w') as f:
    for x in caches: f.write(json.dumps(x)+'\n')
# NOT RUN / NA artifacts
open(DEST/'network_runs.jsonl','w').write(json.dumps({'status':'NA','reason':'per-run network bytes not instrumented in this Pilot; CTDP CAS was pre-populated'})+'\n')
open(DEST/'resource_samples.jsonl','w').write(json.dumps({'status':'NA','reason':'CPU/RAM/I/O sampling not implemented in this Pilot'})+'\n')
open(DEST/'analysis'/'paired_seed_results.csv','w').write('status,reason\nNOT RUN,"single seed Pilot; 3 paired independent runs not executed"\n')
if (BASE/'analysis'/'pilot_main_results.csv').exists():
    shutil.copy(BASE/'analysis'/'pilot_main_results.csv', DEST/'analysis'/'main_results.csv')
# run summary
with open(DEST/'run_summary.jsonl','w') as f:
    for n in ('P0','P1','P2','P3','P4'):
        p=BASE/'results'/f'{n}.json'
        if p.exists():
            d=json.load(open(p)); f.write(json.dumps({k:d[k] for k in ('run_id','provider','policy','ttfe_s','makespan_s','full_s','exec_wall_s','bg_wall_s','overlap_s','overlap_ratio','attempted','valid')})+'\n')
# storage/correctness/failures
with open(DEST/'storage_runs.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','persistent_cache_bytes'])
    for n,r in S['rows'].items(): w.writerow([n,r['storage_bytes']])
with open(DEST/'correctness.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','task_id','profile_id','valid','ready','install_ms','test_ms'])
    for x in taskrows: w.writerow([x['run_id'],x['task_id'],x['profile_id'],x['valid'],x['ready'],x['install_ms'],x['test_ms']])
with open(DEST/'failures.jsonl','w') as f:
    for x in taskrows:
        if not x['valid']: f.write(json.dumps({'run':x['run_id'],'task_id':x['task_id'],'profile_id':x['profile_id'],'ready':x['ready'],'failures':x['failures']})+'\n')
# config/hardware/code
json.dump({'seed':20261126,'methods':['P0','P1','P2','P3','P4'],'p5':'NOT RUN','tasks':len(order),
           'foreground_slots':1,'prefetch_workers':2,'lookahead':'all-known profiles, first task priority',
           'cache':'per-run empty native cache; CTDP CAS pre-populated as public artifact store',
           'time_boundary':'run start -> last bg job + cleanup','capacity':None},
          open(DEST/'run_config.json','w'),indent=1)
json.dump({'hostname':__import__('platform').node(),'cpu_count':__import__('os').cpu_count(),
           'note':'no cgroup/bandwidth limits; single worker'},open(DEST/'hardware.json','w'),indent=1)
json.dump({'pilot_commit':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/CTDP','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),
           'code_sha256':{p.name:sha(p) for p in (Path(__file__).parent).glob('*.py')}},open(DEST/'code_versions.json','w'),indent=1)
# docs
(DEST/'historical_audit.md').write_text('# Historical audit\n\n上次 ctdp_only Pilot（10 profiles/2 rounds/1 run）数据：B0 461.2 s，B1 374.9 s，B2 670.1 s，M 1138.7 s；CTDP offline prep 839.3 s，包含 prefetch 403.7 / warm-cache 285.4 / validate 111.6；ws 曾被 `.npmrc package-lock=false` 导致只装 10/267 个依赖。本轮不把这些数字当新主表，只用于定位流水线问题。\n')
(DEST/'correctness_fix.md').write_text('# Correctness fix\n\n本轮的公共安装路径对缺失源 lock 的 profile（如 `websockets/ws`）使用 CTDP canonical lock，并在项目 `.npmrc` 追加 `package-lock=true`，避免仓库自带 `package-lock=false` 让 npm 只安装顶层依赖。30/30 个真实任务与冻结参考失败集合一致。pnpm/Yarn Berry 4.10.3 的 CTDP warm-cache partial 仍未重新验证；gitbook 不在本轮 8 个 profile 中。\n')
(DEST/'baseline_fairness.md').write_text('# Baseline fairness\n\n- P0/P1/P2 使用原生 PM + 每 run 空原生 cache，走网络。\n- P3/P4 使用已有 CTDP CAS 作为公共不可变 artifact store + 本地 registry，准备阶段物化 per-run native cache；不从公网重新下载全部 artifact。\n- 因此 P4 相对 P0/P2 的差异同时包含 provider 与 pipeline 两个因素；P3 vs P4 是同一 provider 下的 pipeline 对照。\n- P5（Verdaccio/共享 registry proxy）未运行，NOT RUN。\n- 无 cgroup/带宽上限；前后台共享同一主机资源。\n')
(DEST/'smoke_summary.md').write_text('# Smoke summary\n\n3-task smoke（P3/P4）：P3 TTFE 40.4 s、makespan 63.1 s、overlap 0；P4 TTFE 12.1 s、makespan 46.0 s、overlap 2.3 s（后台活跃 16.9 s，overlap ratio 0.139），3/3 valid。事件日志见 `stage_events.jsonl` 与 `figures/timeline.png`。\n')
# pilot summary
lines=['# CTDP Pipelined Pilot Summary\n\n','Status: PARTIAL (8 profiles, 30 tasks, 1 seed; P5/Full NOT RUN).\n\n',
 '| Run | TTFE (s) | Makespan (s) | Full (s) | Overlap (s) | Valid |\n|---|---:|---:|---:|---:|---:|\n']
for n,r in S['rows'].items(): lines.append(f"| {n} | {r['ttfe_s']:.1f} | {r['makespan_s']:.1f} | {r['full_s']:.1f} | {r['overlap_s']:.1f} | {r['valid']}/{r['attempted']} |\n")
(DEST/'pilot_summary.md').write_text(''.join(lines))
json.dump({'correctness':True,'overlap':True,'strong_baselines':False,'p5':False,'full':False,'gate':'PARTIAL'},
          open(DEST/'pilot_gate.json','w'),indent=1)
acc={'P-A1':'PARTIAL','P-A2':'PARTIAL','P-A3':'PASS (pilot)','P-A4':'PASS (pilot)','P-A5':'PARTIAL',
     'P-A6':'PARTIAL','P-A7':'PASS (pilot)','P-A8':'PARTIAL','P-A9':'NOT RUN','P-A10':'PARTIAL',
     'P-A11':'PARTIAL','P-A12':'PARTIAL','overall':'PARTIAL - Pilot only; P5 and Full not run'}
json.dump(acc,open(DEST/'acceptance.json','w'),indent=1)
if (BASE/'analysis'/'final_report.md').exists(): cp(BASE/'analysis'/'final_report.md',DEST/'final_report.md')
(DEST/'reproduction.md').write_text('# Reproduction\n\n```bash\ncd /mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined\n# smoke\npython3 run_pip.py --methods P3,P4 --tasks 3\n# pilot\npython3 run_pip.py --methods P0,P1,P2,P3,P4\n# analysis\npython3 analyze_pip.py\n/mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python figures_pip.py\npython3 report_pip.py\npython3 export_pip.py\n```\n\nP5（Verdaccio）与 Full 未运行，见 run_config.json。\n')
(DEST/'README.md').write_text('# experiment_result/ctdp_pipelined\n\nCTDP Pipelined Pilot（P0–P4）。状态 PARTIAL；P5 与 Full NOT RUN。主报告见 `final_report.md`。\n')
# checksums
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(DEST).as_posix(),sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for n,d in files: f.write(f"{d}  {n}\n")
print('exported',DEST,len(files))
