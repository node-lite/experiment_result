import csv, json, math, statistics
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_work'); OUT=BASE/'analysis'; OUT.mkdir(exist_ok=True)
OLD=Path('/mnt/Data/xingkun/node-lite/pip_work/results')
def load(n): return json.load(open(BASE/'results'/f'{n}.json'))
def q(v,p):
    if not v: return 0
    v=sorted(v); k=(len(v)-1)*p; lo=int(k); hi=math.ceil(k)
    return v[lo]+(v[hi]-v[lo])*(k-lo)
runs={n:load(n) for n in ('P0-R','P2-R','P3-R','P6') if (BASE/'results'/f'{n}.json').exists()}
rows={}
for n,r in runs.items():
    rows[n]={'run':n,'provider':r['provider'],'policy':r['policy'],'ttfe_s':r['ttfe_s'],
        'view_prepare_s':r['view_prepare_total_s'],'attach_s':r['attach_total_s'],'wait_s':r['wait_total_s'],
        'test_s':r['test_total_s'],'makespan_s':r['makespan_s'],'full_s':r['full_s'],
        'throughput':r['valid']/(r['full_s']/3600) if r['full_s'] else 0,'valid':r['valid'],'attempted':r['attempted'],
        'hits':r['view_hits'],'misses':r['view_misses'],'views':r['views'],
        'bg_wall_s':r['bg_wall_s'],'overlap_s':r['overlap_s'],'overlap_ratio':r['overlap_ratio'],
        'storage_bytes':r['storage_bytes']}
with open(OUT/'main_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows['P0-R'])); w.writeheader()
    for n in rows: w.writerow(rows[n])
with open(OUT/'overlap_summary.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','bg_wall_s','overlap_s','overlap_ratio','view_prepare_s','wait_s','hits','misses'])
    for n,r in rows.items(): w.writerow([n,r['bg_wall_s'],r['overlap_s'],r['overlap_ratio'],r['view_prepare_s'],r['wait_s'],r['hits'],r['misses']])
def ratio(a,b,field): return rows[a][field]/rows[b][field] if rows.get(b,{}).get(field) else None
speed=[]
for label,a,b in [('P6 vs P3-R (pipeline, same CTDP+reuse)','P3-R','P6'),
                  ('P6 vs P2-R (CTDP vs native, both reuse+pipeline)','P2-R','P6'),
                  ('P6 vs P0-R (pipeline+CTDP vs demand+native)','P0-R','P6')]:
    if a in rows and b in rows:
        speed.append({'comparison':label,'ttfe_speedup':ratio(a,b,'ttfe_s'),'makespan_speedup':ratio(a,b,'makespan_s'),
                      'full_speedup':ratio(a,b,'full_s'),'throughput_ratio':ratio(b,a,'throughput') if rows[a]['throughput'] else None})
with open(OUT/'speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(speed[0])); w.writeheader(); w.writerows(speed)
# view prep breakdown
with open(OUT/'view_prep_breakdown.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','profile','prepare_ms','ok','bytes'])
    for n,r in runs.items():
        for e in r['events']:
            if e['event']=='view_prepare_end': w.writerow([n,e.get('profile'),e.get('ms'),e.get('ok'),e.get('bytes')])
# old vs new reuse effect
old={}
for n in ('P3','P4'):
    p=OLD/f'{n}.json'
    if p.exists():
        d=json.load(open(p)); old[n]={'makespan_s':d['makespan_s'],'ttfe_s':d['ttfe_s']}
reuse_effect=[]
if old.get('P3') and 'P3-R' in rows:
    reuse_effect.append({'comparison':'P3 (old, no reuse) -> P3-R','old_makespan_s':old['P3']['makespan_s'],
        'new_makespan_s':rows['P3-R']['makespan_s'],'speedup':old['P3']['makespan_s']/rows['P3-R']['makespan_s']})
if old.get('P4') and 'P6' in rows:
    reuse_effect.append({'comparison':'P4 (old, no reuse) -> P6 (reuse)','old_makespan_s':old['P4']['makespan_s'],
        'new_makespan_s':rows['P6']['makespan_s'],'speedup':old['P4']['makespan_s']/rows['P6']['makespan_s']})
if reuse_effect:
    with open(OUT/'reuse_effect.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(reuse_effect[0])); w.writeheader(); w.writerows(reuse_effect)
# per PM
pm={}
for n,r in runs.items():
    for rec in r['records']:
        pm.setdefault((n,rec['profile_id']),[]).append(rec)
with open(OUT/'per_profile.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','profile_id','tasks','attach_p50_ms','test_p50_ms','valid'])
    for (n,pid),rs in pm.items():
        w.writerow([n,pid,len(rs),statistics.median([x['attach_ms'] for x in rs]),statistics.median([x['test_ms'] for x in rs]),sum(1 for x in rs if x['valid'])])
json.dump({'rows':rows,'speedup':speed,'reuse_effect':reuse_effect},open(OUT/'summary.json','w'),indent=1)
print(json.dumps({'rows':rows,'speedup':speed,'reuse_effect':reuse_effect},indent=1))
