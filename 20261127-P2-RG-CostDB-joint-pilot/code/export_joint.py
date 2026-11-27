import hashlib,json,shutil
from pathlib import Path
B=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); D=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261127-P2-RG-CostDB-joint-pilot')
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def cp(s,d): d.parent.mkdir(parents=True,exist_ok=True); shutil.copy(s,d)
if D.exists(): shutil.rmtree(D)
for x in ('','analysis','figures','code','calibration','inputs','raw','configs','correctness'): (D/x).mkdir(parents=True,exist_ok=True)
for f in ('table1_groups.csv','table2_paired.csv','table2_summary.csv','table3_reuse.csv','table4_decisions.csv','summary.json','final_report.md'):
    cp(B/'analysis'/f,D/'analysis'/f)
for f in (B/'figures').glob('*'):
    if f.is_file(): cp(f,D/'figures'/f.name)
for f in (B/'code').glob('*') if (B/'code').exists() else []:
    cp(f,D/'code'/f.name)
for f in (Path(__file__).parent).glob('*.py'): cp(f,D/'code'/f.name)
P6=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261127-CTDP-p6-fresh-state/input')
for f in ('task_order.json','selected_tasks.json','precheck.json','profile_manifest.jsonl','task_manifest.jsonl'):
    cp(P6/f,D/'inputs'/f)
for f in ('objects.jsonl','wpair_search.json','wpair_search_64.json','reference_joint.json','reference_drift.json','axios_recheck.json'):
    if (B/'input'/f).exists(): cp(B/'input'/f,D/'inputs'/f)
if (B/'calibration'/'costdb.json').exists(): cp(B/'calibration'/'costdb.json',D/'calibration'/'costdb.json')
if (B/'correctness'/'specials.json').exists(): cp(B/'correctness'/'specials.json',D/'correctness'/'specials.json')
for rep in (1,2,3):
    for m in ('J0','J1','J2','J3'):
        p=B/'runs'/f'{m}-r{rep}'/'results'/f'{m}.json'
        if p.exists(): cp(p,D/'raw'/f'{m}-r{rep}.json')
json.dump({'host':__import__('platform').node(),'cpu_count':__import__('os').cpu_count(),'groups':['J0','J1','J2','J3'],
           'repeats':3,'tasks':30,'profiles':8,'fresh_state_per_batch':True,'wpair':'NOT EXERCISED',
           'reference_drift':'one axios task; old 102 failure set -> new 14; frozen for all groups'},
          open(D/'configs'/'experiment.json','w'),indent=1)
json.dump({'CTDP_head':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/CTDP','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),
           'experiment_head':__import__('subprocess').run(['git','-C','/mnt/Data/xingkun/node-lite/experiment_result','rev-parse','HEAD'],capture_output=True,text=True).stdout.strip(),
           'task_order_sha256':sha(P6/'task_order.json'),'reference_sha256':sha(B/'input'/'reference_joint.json')},
          open(D/'provenance.json','w'),indent=1)
(D/'README.md').write_text('''# P2 + RG + CostDB Joint Pilot (W30)
Status: **PASS (Pilot)**. 30 real tasks, 8 profiles, 3 paired cold repeats, 4 groups = 12 batches / 360 task runs.

- J0 demand view reuse; J1 fixed first-need background prep; J2 J1+RG objects (0 cross-profile keys); J3 J2+CostDB dispatch.
- Key: J1 vs J0 median 107.6 s (1.39x); J2 vs J1 -2.7 s (noise, no RG hits); J3 vs J2 -2.3 s (noise); Wpair NOT EXERCISED (64 profiles, 64 repos, no same-repo pair).
- One axios task reference drift (old 102 failure set -> new 14); frozen for all groups and recomputed to 30/30.

Commands: `python3 run_joint.py --method J1 --repeat 1 --tasks 30`; `python3 summarize_joint.py`.
''')
json.dump({'G1':'PARTIAL','G2':'PASS','G3':'NOT EXERCISED','G4':'PASS','G5':'PARTIAL','overall':'PARTIAL - 12/12 done; Wpair not exercised; reference drift'},open(D/'acceptance.json','w'),indent=1)
cp(B/'analysis'/'final_report.md',D/'final_report.md')
files=[]
for p in sorted(D.rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS': files.append((p.relative_to(D).as_posix(),sha(p)))
with open(D/'SHA256SUMS','w') as f:
    for n,d in files: f.write(f"{d}  {n}\n")
print('exported',len(files))
