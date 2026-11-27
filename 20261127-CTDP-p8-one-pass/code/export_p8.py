import csv,hashlib,json,shutil
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p8'); DEST=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261127-CTDP-p8-one-pass')
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(s,d): d.parent.mkdir(parents=True,exist_ok=True); shutil.copy(s,d)
if DEST.exists(): shutil.rmtree(DEST)
for d in ('','analysis','figures','code','logs','raw','input'): (DEST/d).mkdir(parents=True,exist_ok=True)
for f in ('p8_main_results.csv','p8_speedup.csv','p8_profile_prep.csv','p8_summary.json','p8_report.md'):
    cp(BASE/'analysis'/f,DEST/'analysis'/f)
for f in (BASE/'figures').glob('*'):
    if f.is_file(): cp(f,DEST/'figures'/f.name)
for f in (Path(__file__).parent).glob('*.py'): cp(f,DEST/'code'/f.name)
d=json.load(open(BASE/'P8'/'results'/'P8.json'))
cp(BASE/'P8'/'results'/'P8.json',DEST/'raw'/'P8.json')
with open(DEST/'task_runs.jsonl','w') as f:
    for x in d['records']: x['run_id']='P8'; f.write(json.dumps(x)+'\n')
with open(DEST/'stage_events.jsonl','w') as f:
    for x in d['events']: x['run_id']='P8'; f.write(json.dumps(x)+'\n')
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
with open(DEST/'correctness.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','task_id','profile_id','valid','view_hit','attach_ms','test_ms'])
    for x in d['records']: w.writerow(['P8',x['task_id'],x['profile_id'],x['valid'],x['view_hit'],x['attach_ms'],x['test_ms']])
with open(DEST/'run_summary.jsonl','w') as f:
    f.write(json.dumps({k:d[k] for k in ('run_id','prep_s','full_cost_s','makespan_s','ttfe_s','view_prepare_s','attach_s','wait_s','test_s','attempted','valid','view_hits','view_misses','bg_wall_s','overlap_s','cas_bytes','proxy')})+'\n')
json.dump({'fresh_state':True,'packages_reused':False,'method':'one-pass caching registry proxy','proxy':'127.0.0.1','tasks':30,'profiles':8,'seed':20261126},open(DEST/'run_config.json','w'),indent=1)
json.dump({'hostname':__import__('platform').node(),'cpu_count':__import__('os').cpu_count()},open(DEST/'hardware.json','w'),indent=1)
(DEST/'README.md').write_text('# P8：下载到 CAS + 安装 view 一遍完成\n\n严格空状态；本地 caching registry proxy，install 时首次拉公网并写 CAS，同一次 install 生成 view。\n\n- 主报告：[p8_report.md](analysis/p8_report.md)\n- Full：P8 251.6 s；P2-R 246.9 s（P2 快 1.9%）；P0-R 358.8 s；P7 384.2 s；P6 549.2 s。\n- P8 是当前最好的 CTDP 变体，但仍未超过 P2-R。\n')
json.dump({'status':'PARTIAL','reason':'Pilot only; 8/30/1 seed; P5/Full not run'},open(DEST/'acceptance.json','w'),indent=1)
files=[]
for p in sorted(DEST.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(DEST).as_posix(),sha(p)))
with open(DEST/'SHA256SUMS','w') as f:
    for n,dg in files: f.write(f"{dg}  {n}\n")
print('exported',len(files))
