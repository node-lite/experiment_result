import csv, hashlib, json, shutil, tarfile
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_work'); DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261126-CTDP-p6-view-reuse')
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(s,d): d.parent.mkdir(parents=True,exist_ok=True); shutil.copy(s,d)
if DEST.exists(): shutil.rmtree(DEST)
for d in ('','analysis','figures','code','logs','raw','input','view_manifests'): (DEST/d).mkdir(parents=True,exist_ok=True)
for f in ('main_results.csv','speedup.csv','overlap_summary.csv','view_prep_breakdown.csv','per_profile.csv','reuse_effect.csv','summary.json','final_report.md'):
    if (BASE/'analysis'/f).exists(): cp(BASE/'analysis'/f,DEST/'analysis'/f)
for f in (BASE/'figures').glob('*'):
    if f.is_file(): cp(f,DEST/'figures'/f.name)
for f in (Path(__file__).parent).glob('*.py'): cp(f,DEST/'code'/f.name)
for f in (BASE/'results').glob('*.json'): cp(f,DEST/'raw'/f.name)
with tarfile.open(DEST/'logs'/'runner_logs.tar.gz','w:gz') as tar:
    for f in (BASE/'logs').glob('*.out'): tar.add(f,arcname=f.name)
for f in ('profile_manifest.jsonl',): cp(RG/f,DEST/'input'/f)
for f in ('task_order.json','selected_tasks.json','precheck.json'):
    if (RG/'state'/f).exists(): cp(RG/'state'/f,DEST/'input'/f)
# task manifest
order=json.load(open(RG/'state'/'task_order.json')); sel=json.load(open(RG/'state'/'selected_tasks.json')); pre=json.load(open(RG/'state'/'precheck.json'))
profs={p['profile_id']:p for p in map(json.loads,open(RG/'profile_manifest.jsonl'))}
with open(DEST/'input'/'task_manifest.jsonl','w') as f:
    for x in order:
        pid=x['profile_id']; ent=None; ref=None
        for i,t in enumerate(sel[pid]):
            if t['instance_id']==x['instance_id']: ent=t; ref=pre.get(f"{pid}|{i}"); break
        f.write(json.dumps({'task_id':x['instance_id'],'profile_id':pid,'repo_commit':profs[pid]['commit'],
            'test_files':x['files'],'patch_sha256':hashlib.sha256(ent['patch'].encode()).hexdigest(),
            'reference_failures':(ref or {}).get('fails_all',[]),'reference_ok':bool((ref or {}).get('expected_ok'))})+'\n')
# lock provenance
ctdp=Path('/mnt/Data/xingkun/node-lite/ctdp_only/ctdp-out/resolution.json')
if ctdp.exists():
    with open(DEST/'input'/'lockfile_provenance.jsonl','w') as f:
        for p in json.load(open(ctdp)).get('profiles',[]):
            f.write(json.dumps({k:p.get(k) for k in ('profile_id','dependency_root','package_manager','package_manager_version','resolution_mode','source_lockfile','resolved_lockfile','source_lockfile_sha256','resolved_lockfile_sha256','lockfile_changed')})+'\n')
# flatten
taskrows=[]; events=[]; waits=[]; cache_events=[]
for n in ('P0-R','P2-R','P3-R','P6'):
    p=BASE/'results'/f'{n}.json'
    if not p.exists(): continue
    d=json.load(open(p))
    for r in d['records']: r['run_id']=n; taskrows.append(r)
    for e in d['events']:
        e['run_id']=n; events.append(e)
        if e['event'] in ('view_prepare_start','view_prepare_end'): cache_events.append(dict(e))
        if e['event'] in ('wait_start','wait_end'): waits.append(dict(e))
with open(DEST/'task_runs.jsonl','w') as f:
    for x in taskrows: f.write(json.dumps(x)+'\n')
with open(DEST/'stage_events.jsonl','w') as f:
    for x in events: f.write(json.dumps(x)+'\n')
with open(DEST/'view_events.jsonl','w') as f:
    for x in events:
        if x['event'].startswith('view_'): f.write(json.dumps(x)+'\n')
with open(DEST/'wait_events.jsonl','w') as f:
    for x in waits: f.write(json.dumps(x)+'\n')
with open(DEST/'cache_events.jsonl','w') as f:
    for x in cache_events: f.write(json.dumps(x)+'\n')
# view manifests
for n in ('P0-R','P2-R','P3-R','P6'):
    vdir=BASE/'cache'/n/'views'
    if vdir.exists():
        for m in vdir.glob('*/manifest.json'):
            cp(m,DEST/'view_manifests'/f'{n}-{m.parent.name}.json')
# run summary/config
S=json.load(open(BASE/'analysis'/'summary.json'))
with open(DEST/'run_summary.jsonl','w') as f:
    for n in ('P0-R','P2-R','P3-R','P6'):
        p=BASE/'results'/f'{n}.json'
        if p.exists():
            d=json.load(open(p)); f.write(json.dumps({k:d[k] for k in ('run_id','provider','policy','ttfe_s','view_prepare_total_s','attach_total_s','wait_total_s','test_total_s','makespan_s','full_s','bg_wall_s','overlap_s','overlap_ratio','attempted','valid','view_hits','view_misses','views')})+'\n')
json.dump({'seed':20261126,'methods':['P0-R','P2-R','P3-R','P6'],'tasks':30,'profiles':8,'view_capacity':8,
           'background_workers':2,'p5_r':'NOT RUN','full':'NOT RUN','cas':'pre-populated public artifact store'},open(DEST/'run_config.json','w'),indent=1)
json.dump({'hostname':__import__('platform').node(),'cpu_count':__import__('os').cpu_count(),
           'note':'single worker, no cgroup/bandwidth limits'},open(DEST/'hardware.json','w'),indent=1)
json.dump({'CTDP_head':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/CTDP','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),
           'experiment_result_head':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/experiment_result','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()},open(DEST/'code_versions.json','w'),indent=1)
# storage/correctness/failures
with open(DEST/'storage_runs.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','view_storage_bytes','views']);
    for n,r in S['rows'].items(): w.writerow([n,r['storage_bytes'],r['views']])
with open(DEST/'correctness.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','task_id','profile_id','valid','view_hit','attach_ms','test_ms'])
    for x in taskrows: w.writerow([x['run_id'],x['task_id'],x['profile_id'],x['valid'],x['view_hit'],x['attach_ms'],x['test_ms']])
with open(DEST/'failures.jsonl','w') as f:
    for x in taskrows:
        if not x['valid']: f.write(json.dumps({'run':x['run_id'],'task_id':x['task_id'],'profile_id':x['profile_id'],'failures':x['failures']})+'\n')
# docs
(DEST/'README.md').write_text('# CTDP P6：Pipelined + Prepared-View Reuse\n\nStatus: **PILOT ONLY / PARTIAL**（8 profiles、30 tasks、单 seed、view capacity 8）。\n\n- 主报告：[final_report.md](final_report.md)\n- P6：CTDP Pipelined + view reuse；对照 P0-R（Native Demand + Reuse）、P2-R（Native Pipeline + Reuse）、P3-R（CTDP Eager + Reuse）。\n- 关键：旧 P4 582.4 s → P6 223.0 s（2.61×）；P6 vs P3-R makespan 1.08×、TTFE 7.68×；P6 vs P2-R 0.98×（未跑赢原生）。\n- P5-R（shared proxy）与 Full 未运行；CAS 预置，见 `final_report.md` 的限制。\n')
(DEST/'pilot_summary.md').write_text('# P6 Pilot Summary\n\n| Run | TTFE | Makespan | Valid | View hits |\n|---|---:|---:|---:|---:|\n'
    + ''.join(f"| {n} | {S['rows'][n]['ttfe_s']:.1f} | {S['rows'][n]['makespan_s']:.1f} | {S['rows'][n]['valid']}/{S['rows'][n]['attempted']} | {S['rows'][n]['hits']} |\n" for n in ('P0-R','P2-R','P3-R','P6'))
    + '\n旧 P4（无 reuse）582.4 s → P6 223.0 s（2.61×）；P6 vs P3-R 1.08×；P6 vs P2-R 0.98×。\n')
json.dump({'P-A1':'PARTIAL','P-A2':'PASS (pilot, 30/30)','P-A3':'PASS (pilot)','P-A4':'PASS (pilot)','P-A5':'PARTIAL',
           'P-A6':'PARTIAL','P-A7':'PASS (pilot)','P-A8':'PARTIAL','P-A9':'NOT RUN','P-A10':'PARTIAL',
           'P-A11':'PARTIAL','P-A12':'PARTIAL','overall':'PARTIAL - Pilot only; P5-R and Full not run'},
          open(DEST/'acceptance.json','w'),indent=1)
if (BASE/'analysis'/'final_report.md').exists(): cp(BASE/'analysis'/'final_report.md',DEST/'final_report.md')
(DEST/'reproduction.md').write_text('# Reproduction\n\n```bash\ncd /mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined_reuse\npython3 run_reuse.py --methods P3-R,P6 --tasks 3\npython3 run_reuse.py --methods P0-R,P2-R,P3-R,P6\npython3 analyze_reuse.py\n/mnt/Data/xingkun/node-lite/ctdp_only/.venv/bin/python figures_reuse.py\npython3 report_reuse.py\npython3 export_reuse.py\n```\n\nP5-R/Full not run. All methods use prepared-view reuse; see final_report.md.\n')
# checksums
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(DEST).as_posix(),sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for n,d in files: f.write(f"{d}  {n}\n")
print('exported',DEST,len(files))
