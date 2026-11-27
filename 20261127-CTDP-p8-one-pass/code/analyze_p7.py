import csv, json
from pathlib import Path
P7=json.load(open('/mnt/Data/xingkun/node-lite/pip_reuse_p7/P7/results/P7.json'))
CLEAN=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean')
def load(n): return json.load(open(CLEAN/n/'results'/f'{n}.json'))
rows={'P0-R':load('P0-R'),'P2-R':load('P2-R'),'P3-R':load('P3-R'),'P6':load('P6'),'P7':P7}
tab={}
for n,d in rows.items():
    tab[n]={'run':n,'prep_s':d.get('prep_s',0.0),'online_s':d.get('makespan_s',d.get('full_s')),
            'full_s':d.get('full_cost_s',d.get('full_s')),'ttfe_s':d.get('ttfe_s'),
            'view_prepare_s':d.get('view_prepare_total_s',d.get('view_prepare_s')),
            'attach_s':d.get('attach_total_s',d.get('attach_s')),'wait_s':d.get('wait_total_s',d.get('wait_s')),
            'test_s':d.get('test_total_s',d.get('test_s')),'valid':d['valid'],'attempted':d['attempted'],
            'hits':d.get('view_hits'),'misses':d.get('view_misses'),'bg_wall_s':d.get('bg_wall_s'),
            'overlap_s':d.get('overlap_s'),'overlap_ratio':d.get('overlap_ratio'),'storage_bytes':d.get('storage_bytes')}
OUT=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p7/analysis'); OUT.mkdir(exist_ok=True,parents=True)
with open(OUT/'p7_main_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(tab['P0-R'])); w.writeheader()
    for n in tab: w.writerow(tab[n])
def r(a,b): return tab[a]['full_s']/tab[b]['full_s']
speed=[]
for lab,a,b in [('P7 vs P6','P6','P7'),('P7 vs P3-R','P3-R','P7'),('P7 vs P2-R','P2-R','P7'),('P7 vs P0-R','P0-R','P7')]:
    speed.append({'comparison':lab,'full_speedup':r(a,b),'full_delta_s':tab[a]['full_s']-tab[b]['full_s'],
                  'online_speedup':tab[a]['online_s']/tab[b]['online_s'],'ttfe_speedup':tab[a]['ttfe_s']/tab[b]['ttfe_s']})
with open(OUT/'p7_speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(speed[0])); w.writeheader(); w.writerows(speed)
# profile prep breakdown
with open(OUT/'p7_profile_prep.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['profile','total_s','prefetch_s','view_s','artifacts'])
    for e in P7['events']:
        if e['event']=='profile_prepare_end':
            w.writerow([e['profile'],e['ms']/1000,(e.get('prefetch_ms') or 0)/1000,(e.get('view_ms') or 0)/1000,e.get('artifacts')])
json.dump({'rows':tab,'speedup':speed},open(OUT/'p7_summary.json','w'),indent=1)
print(json.dumps({'rows':tab,'speedup':speed},indent=1))
