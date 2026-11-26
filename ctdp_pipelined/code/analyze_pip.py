import csv, json, math, statistics, subprocess
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/pip_work'); RES=BASE/'results'; OUT=BASE/'analysis'; OUT.mkdir(exist_ok=True)
def load(n): return json.load(open(RES/f'{n}.json'))
def du(p):
    if not p.exists(): return 0
    return int(subprocess.run(['du','-sb',str(p)],capture_output=True,text=True).stdout.split()[0])
def q(v,p):
    if not v: return 0
    v=sorted(v); k=(len(v)-1)*p; lo=int(k); hi=math.ceil(k)
    return v[lo]+(v[hi]-v[lo])*(k-lo)
runs={n:load(n) for n in ('P0','P1','P2','P3','P4') if (RES/f'{n}.json').exists()}
rows={}
for n,r in runs.items():
    dep_wait=sum(e.get('wait_ms',0) for e in r['events'] if e['event']=='wait_end')/1000
    bg_work=sum(e.get('ms',0) for e in r['events'] if e['event']=='bg_end')/1000
    recs=r['records']; tests=[x['test_ms'] for x in recs]
    rows[n]={'run':n,'ttfe_s':r['ttfe_s'],'dep_wait_s':dep_wait,'makespan_s':r['makespan_s'],'full_s':r['full_s'],
        'throughput_tasks_h':r['valid']/(r['full_s']/3600) if r['full_s'] else 0,
        'valid':r['valid'],'attempted':r['attempted'],
        'install_total_s':sum(x['install_ms'] for x in recs)/1000,'exec_total_s':sum(tests)/1000,
        'exec_p50_s':statistics.median(tests)/1000,'exec_p95_s':q(tests,0.95)/1000,
        'bg_wall_s':r['bg_wall_s'],'bg_work_s':bg_work,'overlap_s':r['overlap_s'],'overlap_ratio':r['overlap_ratio'],
        'prewarmed_tasks':sum(1 for x in recs if x.get('prewarmed')),'storage_bytes':du(BASE/'cache'/n)}
with open(OUT/'pilot_main_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows['P0'])); w.writeheader()
    for n in rows: w.writerow(rows[n])
with open(OUT/'overlap_summary.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','bg_wall_s','overlap_s','overlap_ratio','exec_wall_s','bg_work_s'])
    for n,r in rows.items(): w.writerow([n,r['bg_wall_s'],r['overlap_s'],r['overlap_ratio'],runs[n]['exec_wall_s'],r['bg_work_s']])
def sp(a,b,field): return rows[a][field]/rows[b][field] if rows.get(b,{}).get(field) else None
speed=[]
for label,a,b in [('P4 vs P3 (pipeline)','P3','P4'),('P4 vs P2 (native pipelined)','P2','P4'),('P4 vs P0 (native demand)','P0','P4'),('P2 vs P1 (native pipeline)','P1','P2')]:
    if a in rows and b in rows:
        speed.append({'comparison':label,'ttfe_speedup':sp(a,b,'ttfe_s'),'makespan_speedup':sp(a,b,'makespan_s'),
                      'full_speedup':sp(a,b,'full_s'),'throughput_ratio':sp(b,a,'throughput_tasks_h') if rows.get(a,{}).get('throughput_tasks_h') else None})
with open(OUT/'speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(speed[0])); w.writeheader(); w.writerows(speed)
# per PM
pm={}
for n,r in runs.items():
    for rec in r['records']:
        pid=rec['profile_id']
        # pm from profile id map
        pm.setdefault((n,pid),[]).append(rec)
with open(OUT/'per_pm_results.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','profile_id','n','install_p50_s','exec_p50_s','valid'])
    for (n,pid),rs in pm.items():
        w.writerow([n,pid,len(rs),statistics.median([x['install_ms'] for x in rs])/1000,statistics.median([x['test_ms'] for x in rs])/1000,sum(1 for x in rs if x['valid'])])
json.dump({'rows':rows,'speedup':speed},open(OUT/'summary.json','w'),indent=1)
print(json.dumps({'rows':rows,'speedup':speed},indent=1))
