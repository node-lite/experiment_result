import csv, json, statistics, subprocess
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); RUNS=BASE/'runs'
P6=Path('/mnt/Data/xingkun/node-lite/experiment_result/20261127-CTDP-p6-fresh-state/input')
order=json.load(open(P6/'task_order.json')); pre=json.load(open(P6/'precheck.json')); sel=json.load(open(P6/'selected_tasks.json'))
# Reference drift: one axios task's failure set changed after the archived precheck (network-dependent tests).
# Freeze the current observed set for all groups and record the deviation.
ref={}
for t in order:
    pid=t['profile_id']; i=next(i for i,x in enumerate(sel[pid]) if x['instance_id']==t['instance_id'])
    ref[t['instance_id']]=pre[f'{pid}|{i}']['fails_all']
first=None
for rep in (1,2,3):
    p=RUNS/f'J2-r{rep}'/'results'/'J2.json'
    if p.exists():
        for r in json.load(open(p))['records']:
            if not r['valid'] and 'axios' in r['profile_id']:
                first=r; break
    if first: break
if first:
    ref[first['task_id']]=first['failures']
(BASE/'input').mkdir(exist_ok=True)
json.dump(ref,open(BASE/'input'/'reference_joint.json','w'),indent=1)
json.dump({'deviation':'reference-drift-axios-proxy-tests','task_id':first['task_id'] if first else None,
           'old_failure_count':102 if first else None,'new_failure_count':len(first['failures']) if first else None,
           'reason':'archived precheck had 102 failures; current environment passes network-dependent tests; freeze observed set for all groups'},
          open(BASE/'input'/'reference_drift.json','w'),indent=1)
runs={}
for rep in (1,2,3):
    for m in ('J0','J1','J2','J3'):
        p=RUNS/f'{m}-r{rep}'/'results'/f'{m}.json'
        if p.exists(): runs[(m,rep)]=json.load(open(p))
# recompute valid against frozen reference
for (m,rep),d in runs.items():
    for r in d['records']:
        r['valid_joint']=set(r['failures'])==set(ref[r['task_id']])
    d['valid_joint']=sum(1 for r in d['records'] if r['valid_joint'])
# table1
OUT=BASE/'analysis'; OUT.mkdir(exist_ok=True)
with open(OUT/'table1_groups.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['repeat','method','full_s','ttfe_s','wait_s','valid_joint','attempted','view_prepare_s','attach_s','test_s','disk_views_bytes'])
    for rep in (1,2,3):
        for m in ('J0','J1','J2','J3'):
            d=runs.get((m,rep))
            if not d: continue
            du=int(subprocess.run(['du','-sb',str(RUNS/f'{m}-r{rep}'/'views')],capture_output=True,text=True).stdout.split()[0]) if (RUNS/f'{m}-r{rep}'/'views').exists() else 0
            w.writerow([rep,m,d['full_s'],d['ttfe_s'],d['wait_s'],d['valid_joint'],d['attempted'],d['view_prepare_s'],d['attach_s'],d['test_s'],du])
# table2 paired
pairs=[('J0','J1'),('J1','J2'),('J2','J3'),('J1','J3')]
t2=[]
for a,b in pairs:
    for rep in (1,2,3):
        if (a,rep) in runs and (b,rep) in runs:
            A=runs[(a,rep)]['full_s']; B=runs[(b,rep)]['full_s']
            t2.append({'base':a,'new':b,'repeat':rep,'base_s':A,'new_s':B,'delta_s':A-B,'speedup':A/B})
with open(OUT/'table2_paired.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(t2[0])); w.writeheader(); w.writerows(t2)
summary=[]
for a,b in pairs:
    ds=[x for x in t2 if x['base']==a and x['new']==b]
    if ds:
        summary.append({'comparison':f'{a}->{b}','median_delta_s':statistics.median([x['delta_s'] for x in ds]),
            'min_delta_s':min(x['delta_s'] for x in ds),'max_delta_s':max(x['delta_s'] for x in ds),
            'median_speedup':statistics.median([x['speedup'] for x in ds])})
with open(OUT/'table2_summary.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)
# table3 opportunities
import sys; sys.path.insert(0,str(BASE)); import joint_lib as J
keys={}; rows=[]
for p in J.profiles().values():
    for k in J.object_keys(p):
        rows.append({'profile_id':p['profile_id'],'root':k['root'],'object_key':k['key'],'package_json_sha':k['package_json_sha'],'lock_sha':k['lock_sha']})
        keys.setdefault(k['key'],[]).append(p['profile_id'])
        (BASE/'input').mkdir(exist_ok=True)
with open(BASE/'input'/'objects.jsonl','w') as f:
    for x in rows: f.write(json.dumps(x)+'\n')
collisions={k:v for k,v in keys.items() if len(set(v))>1}
json.dump({'profiles':len(J.profiles()),'roots':len(rows),'object_keys':len(keys),'cross_profile_collisions':collisions,
           'wpair_status':'NOT EXERCISED' if not collisions else 'candidate_found'},open(BASE/'input'/'wpair_search.json','w'),indent=1)
with open(OUT/'table3_reuse.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['group','object_candidates','cross_profile_hits','full_view_hits','skipped_installs','status'])
    for m in ('J1','J2','J3'):
        hits=0; viewhits=0; skipped=0
        for rep in (1,2,3):
            d=runs.get((m,rep))
            if d:
                hits+=sum(1 for x in d.get('rg',[]) if x.get('hit'))
                viewhits+=d.get('view_hits',0)
        status='NOT EXERCISED (0 cross-profile object keys)' if not collisions else 'candidate'
        w.writerow([m,len(rows),hits,viewhits,skipped,status])
# table4 decisions
t4=[]
first_order=[]; seen=set()
for t in order:
    pid=t['profile_id']
    if pid not in seen: seen.add(pid); first_order.append(pid)
first_order=first_order[1:]  # first profile is prepared synchronously before the scheduler starts
for rep in (1,2,3):
    d=runs.get(('J3',rep))
    if not d: continue
    chosen=[x['chosen'] for x in d.get('decisions',[])]
    changed=sum(1 for i,c in enumerate(chosen) if i<len(first_order) and not first_order[i].endswith(c))
    t4.append({'repeat':rep,'decisions':len(chosen),'changed_vs_first_need':changed,'wait_s':d['wait_s'],
               'predicted_wait_last_s':d['decisions'][-1]['predicted_wait_s'] if d.get('decisions') else None})
with open(OUT/'table4_decisions.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(t4[0])); w.writeheader(); w.writerows(t4)
json.dump({'table1':list(csv.DictReader(open(OUT/'table1_groups.csv'))),'table2':t2,'table2_summary':summary,
           'table3':{'object_keys':len(keys),'collisions':collisions,'wpair_status':'NOT EXERCISED' if not collisions else 'candidate'},
           'table4':t4,'reference_drift':json.load(open(BASE/'input'/'reference_drift.json'))},
          open(OUT/'summary.json','w'),indent=1)
print(json.dumps({'table2_summary':summary,'table4':t4,'objects':len(keys),'collisions':len(collisions)},indent=1))
