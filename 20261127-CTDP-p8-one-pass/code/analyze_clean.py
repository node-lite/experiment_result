import csv, json, shutil, statistics
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean'); OUT=BASE/'analysis'; OUT.mkdir(exist_ok=True)
def load(n): return json.load(open(BASE/n/'results'/f'{n}.json'))
runs={n:load(n) for n in ('P0-R','P2-R','P3-R','P6')}
rows={}
for n,r in runs.items():
    rows[n]={'run':n,'prep_s':r.get('prep_s',0.0),'online_s':r['makespan_s'],'full_s':r.get('full_cost_s',r['makespan_s']),
        'ttfe_s':r['ttfe_s'],'view_prepare_s':r['view_prepare_total_s'],'attach_s':r['attach_total_s'],
        'wait_s':r['wait_total_s'],'test_s':r['test_total_s'],'valid':r['valid'],'attempted':r['attempted'],
        'hits':r['view_hits'],'misses':r['view_misses'],'test_p50_s':statistics.median([x['test_ms'] for x in r['records']])/1000,
        'storage_bytes':r['storage_bytes']}
with open(OUT/'fresh_main_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows['P0-R'])); w.writeheader()
    for n in rows: w.writerow(rows[n])
def ratio(a,b): return rows[a]['full_s']/rows[b]['full_s']
speed=[]
for label,a,b in [('P6 vs P3-R','P3-R','P6'),('P6 vs P2-R','P2-R','P6'),('P6 vs P0-R','P0-R','P6'),('P2-R vs P0-R','P0-R','P2-R')]:
    speed.append({'comparison':label,'full_speedup':ratio(a,b),'online_speedup':rows[a]['online_s']/rows[b]['online_s'],
                  'prep_speedup':(rows[a]['prep_s']/rows[b]['prep_s']) if rows[b]['prep_s'] else None,
                  'full_delta_s':rows[a]['full_s']-rows[b]['full_s']})
with open(OUT/'fresh_speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(speed[0])); w.writeheader(); w.writerows(speed)
with open(OUT/'fresh_prep_stages.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','stage','wall_s','rx_bytes','tx_bytes'])
    for n in ('P3-R','P6'):
        for s in runs[n].get('prep_stages',[]):
            w.writerow([n,s['stage'],s['wall_ms']/1000,s.get('rx_bytes',0),s.get('tx_bytes',0)])
json.dump({'rows':rows,'speedup':speed},open(OUT/'fresh_summary.json','w'),indent=1)
print(json.dumps({'rows':rows,'speedup':speed},indent=1))
