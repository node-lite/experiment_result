import csv, hashlib, json, shutil, tarfile
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean'); DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261127-CTDP-p6-fresh-state')
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(s,d): d.parent.mkdir(parents=True,exist_ok=True); shutil.copy(s,d)
if DEST.exists(): shutil.rmtree(DEST)
for d in ('','analysis','figures','code','logs','raw','input'): (DEST/d).mkdir(parents=True,exist_ok=True)
for f in ('fresh_main_results.csv','fresh_speedup.csv','fresh_prep_stages.csv','fresh_summary.json','fresh_report.md'):
    cp(BASE/'analysis'/f,DEST/'analysis'/f)
for f in (BASE/'figures').glob('*'):
    if f.is_file(): cp(f,DEST/'figures'/f.name)
for f in (Path(__file__).parent).glob('*.py'): cp(f,DEST/'code'/f.name)
for n in ('P0-R','P2-R','P3-R','P6'):
    cp(BASE/n/'results'/f'{n}.json',DEST/'raw'/f'{n}.json')
    if (BASE/n/'prep_logs').exists():
        with tarfile.open(DEST/'logs'/f'{n}-ctdp-prep-logs.tar.gz','w:gz') as tar:
            for f in (BASE/n/'prep_logs').glob('*'): tar.add(f,arcname=f.name)
# flatten
taskrows=[]; events=[]
for n in ('P0-R','P2-R','P3-R','P6'):
    d=json.load(open(BASE/n/'results'/f'{n}.json'))
    for r in d['records']: r['run_id']=n; taskrows.append(r)
    for e in d['events']: e['run_id']=n; events.append(e)
with open(DEST/'task_runs.jsonl','w') as f:
    for x in taskrows: f.write(json.dumps(x)+'\n')
with open(DEST/'stage_events.jsonl','w') as f:
    for x in events: f.write(json.dumps(x)+'\n')
with open(DEST/'view_events.jsonl','w') as f:
    for x in events:
        if x['event'].startswith('view_'): f.write(json.dumps(x)+'\n')
# input
for f in ('profile_manifest.jsonl',): cp(RG/f,DEST/'input'/f)
for f in ('task_order.json','selected_tasks.json','precheck.json'):
    if (RG/'state'/f).exists(): cp(RG/'state'/f,DEST/'input'/f)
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
# correctness/csv
with open(DEST/'correctness.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','task_id','profile_id','valid','view_hit','attach_ms','test_ms'])
    for x in taskrows: w.writerow([x['run_id'],x['task_id'],x['profile_id'],x['valid'],x['view_hit'],x['attach_ms'],x['test_ms']])
with open(DEST/'failures.jsonl','w') as f:
    for x in taskrows:
        if not x['valid']: f.write(json.dumps({'run':x['run_id'],'task_id':x['task_id'],'profile_id':x['profile_id'],'failures':x['failures']})+'\n')
# run summary/config
with open(DEST/'run_summary.jsonl','w') as f:
    for n in ('P0-R','P2-R','P3-R','P6'):
        d=json.load(open(BASE/n/'results'/f'{n}.json'))
        f.write(json.dumps({k:d[k] for k in ('run_id','provider','policy','prep_s','full_cost_s','makespan_s','ttfe_s','view_prepare_total_s','attach_total_s','wait_total_s','test_total_s','attempted','valid','view_hits','view_misses')})+'\n')
json.dump({'seed':20261126,'methods':['P0-R','P2-R','P3-R','P6'],'tasks':30,'profiles':8,
           'fresh_state':True,'packages_reused':False,'ctdp_out':'fresh per method','native_cache':'fresh per method',
           'views':'fresh per method','public_download':True,'p5':'NOT RUN','full':'NOT RUN'},
          open(DEST/'run_config.json','w'),indent=1)
json.dump({'hostname':__import__('platform').node(),'cpu_count':__import__('os').cpu_count(),
           'note':'single worker, no cgroup/bandwidth limits'},open(DEST/'hardware.json','w'),indent=1)
json.dump({'CTDP_head':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/CTDP','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()},open(DEST/'code_versions.json','w'),indent=1)
(DEST/'README.md').write_text('# CTDP P6：严格空状态 / 完整成本\n\n每个 method 独立运行，起始无包缓存/CAS/view；P3-R/P6 从空 ctdp-out 跑完整 CTDP prep，P0-R/P2-R 从空 native cache 公网下载。\n\n- 主报告：[fresh_report.md](analysis/fresh_report.md)\n- 完整成本：P2-R 246.9 s，P0-R 358.8 s，P6 549.2 s，P3-R 580.5 s；P6 比 P2-R 慢 2.22×。\n- P6 不是全面最优；完整成本 P2-R 最优。\n- P5/Full 未运行；8 profiles/30 tasks/单 seed。\n')
json.dump({'P-A1':'PARTIAL','P-A2':'PASS (pilot, 30/30)','P-A3':'PASS (pilot)','P-A4':'PASS (pilot)','P-A5':'PARTIAL',
           'P-A6':'PARTIAL','P-A7':'PASS (pilot)','P-A8':'PARTIAL','P-A9':'NOT RUN','P-A10':'PARTIAL',
           'P-A11':'PARTIAL','P-A12':'PARTIAL','overall':'PARTIAL - fresh-state Pilot only; P5/Full not run'},
          open(DEST/'acceptance.json','w'),indent=1)
# checksums
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(DEST).as_posix(),sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for n,d in files: f.write(f"{d}  {n}\n")
print('exported',DEST,len(files))
