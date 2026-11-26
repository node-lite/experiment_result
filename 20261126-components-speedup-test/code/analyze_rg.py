import csv, json, math, statistics
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb'); RES=BASE/'results'; OUT=BASE/'analysis'; OUT.mkdir(exist_ok=True)
def load(n): return json.load(open(RES/f"{n}.json"))
def q(v,p):
    if not v: return 0.0
    v=sorted(v); k=(len(v)-1)*p; lo=int(k); hi=math.ceil(k)
    return v[lo]+(v[hi]-v[lo])*(k-lo)
def du(p):
    import subprocess
    if not p.exists(): return 0
    return int(subprocess.run(['du','-sb',str(p)],capture_output=True,text=True).stdout.split()[0])
def spearman(x,y):
    def rank(a):
        order=sorted(range(len(a)),key=lambda i:a[i]); r=[0]*len(a)
        for pos,i in enumerate(order): r[i]=pos
        return r
    if len(x)<2: return None
    rx,ry=rank(x),rank(y)
    mx,my=statistics.mean(rx),statistics.mean(ry)
    num=sum((a-mx)*(b-my) for a,b in zip(rx,ry))
    den=math.sqrt(sum((a-mx)**2 for a in rx)*sum((b-my)**2 for b in ry))
    return num/den if den else None

runs={n:load(n) for n in ('rg0','rg1','rg2','a0','c1','c2','c3','c4')}
def summary(n):
    r=runs[n]; recs=r['records']
    env=[x['env_ms'] for x in recs]; test=[x['test_ms'] for x in recs]; total=[x['task_ms'] for x in recs]
    same=[t['actual_env_ms'] for t in r['transitions'] if t['source_profile_id'] and t['source_profile_id']==t['target_profile_id']]
    cross=[t['actual_env_ms'] for t in r['transitions'] if t['source_profile_id'] and t['source_profile_id']!=t['target_profile_id']]
    return {'run':n,'mode':r['mode'],'policy':r['policy'],'makespan_s':r['makespan_ms']/1000,
        'env_total_s':sum(env)/1000,'test_total_s':sum(test)/1000,'cleanup_total_s':r['cleanup_total_ms']/1000,
        'decision_total_s':r['decision_total_ms']/1000,'env_p50_ms':statistics.median(env),'env_p95_ms':q(env,0.95),
        'task_p50_ms':statistics.median(total),'task_p95_ms':q(total,0.95),
        'attempted':r['attempted'],'valid':r['valid'],'tasks_per_h':r['valid']/(r['makespan_ms']/3.6e6) if r['makespan_ms'] else 0,
        'cache_hits':r['cache_hits'],'cache_misses':r['cache_misses'],'evictions':r['evictions'],
        'same_n':len(same),'same_p50_ms':statistics.median(same) if same else 0,'same_p95_ms':q(same,0.95) if same else 0,
        'cross_n':len(cross),'cross_p50_ms':statistics.median(cross) if cross else 0,'cross_p95_ms':q(cross,0.95) if cross else 0,
        'storage_bytes':du(BASE/'state'/'cache'/n) if n in ('rg1','rg2','c1','c2','c3','c4') else 0}
rows={n:summary(n) for n in runs}
# RG table
with open(OUT/'rg_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows['rg0'])); w.writeheader()
    for n in ('rg0','rg1','rg2'): w.writerow(rows[n])
# scheduler table
with open(OUT/'scheduler_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows['rg2'])); w.writeheader()
    for n in ('rg2','c1','c2','c3','c4'): w.writerow(rows[n])
# speeds
def ratio(a,b): return rows[a]['makespan_s']/rows[b]['makespan_s'] if rows[b]['makespan_s'] else None
rg_speed=[{'comparison':f'RG0/RG{i}','env_speedup':rows['rg0']['env_total_s']/rows[f'rg{i}']['env_total_s'],'e2e_speedup':ratio('rg0',f'rg{i}')} for i in (1,2)]
with open(OUT/'rg_speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rg_speed[0])); w.writeheader(); w.writerows(rg_speed)
cdb_speed=[{'baseline':n,'e2e_speedup':ratio(n,'c4'),'env_speedup':rows[n]['env_total_s']/rows['c4']['env_total_s']} for n in ('rg2','c1','c2','c3')]
with open(OUT/'costdb_speedup.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(cdb_speed[0])); w.writeheader(); w.writerows(cdb_speed)
# ablation: A0=a0, A1=rg0, A2=rg2, A3=c4
P={'A0':163.8,'A1':869.3,'A2':869.3,'A3':869.3}
A={'A0':rows['a0'],'A1':rows['rg0'],'A2':rows['rg2'],'A3':rows['c4']}
abl=[]
for k in ('A0','A1','A2','A3'):
    r=A[k]; abl.append({'method':k,'offline_prep_s':P[k],'env_s':r['env_total_s'],'makespan_s':r['makespan_s'],
        'total_s':P[k]+r['makespan_s'],'valid':r['valid'],'attempted':r['attempted']})
with open(OUT/'ablation_main_results.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(abl[0])); w.writeheader(); w.writerows(abl)
mods=[]
for label,a,b,pa,pb in (('CTDP','A0','A1','A0','A1'),('RG','A1','A2','A1','A2'),('CostDB','A2','A3','A2','A3')):
    ta,tb=A[a]['makespan_s'],A[b]['makespan_s']
    mods.append({'module':label,'online_speedup':ta/tb if tb else None,'online_saving_pct':(1-tb/ta)*100 if ta else None,
        'delta_online_s':ta-tb,'total_speedup':(P[pa]+ta)/(P[pb]+tb) if tb else None,
        'delta_total_s':(P[pa]+ta)-(P[pb]+tb)})
overall={'module':'Overall','online_speedup':A['A0']['makespan_s']/A['A3']['makespan_s'],'online_saving_pct':(1-A['A3']['makespan_s']/A['A0']['makespan_s'])*100,
    'delta_online_s':A['A0']['makespan_s']-A['A3']['makespan_s'],'total_speedup':(P['A0']+A['A0']['makespan_s'])/(P['A3']+A['A3']['makespan_s']),
    'delta_total_s':(P['A0']+A['A0']['makespan_s'])-(P['A3']+A['A3']['makespan_s'])}
mods.append(overall)
with open(OUT/'module_speedups.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(mods[0])); w.writeheader(); w.writerows(mods)
# predicted vs actual
pva=[]
for n in ('rg2','c1','c2','c3','c4'):
    for t in runs[n]['transitions']:
        if t['predicted_ms'] is not None and t['actual_env_ms'] is not None:
            pva.append({'run':n,'source_profile_id':t['source_profile_id'],'target_profile_id':t['target_profile_id'],
                'predicted_ms':t['predicted_ms'],'actual_env_ms':t['actual_env_ms'],'abs_error':abs(t['predicted_ms']-t['actual_env_ms'])})
with open(OUT/'predicted_vs_actual.csv','w',newline='') as f:
    if pva:
        w=csv.DictWriter(f,fieldnames=list(pva[0])); w.writeheader(); w.writerows(pva)
pred_summary={}
if pva:
    errs=[x['abs_error'] for x in pva]; bias=[x['predicted_ms']-x['actual_env_ms'] for x in pva]
    pred_summary={'n':len(pva),'mae_ms':statistics.mean(errs),'median_abs_ms':statistics.median(errs),'p95_abs_ms':q(errs,0.95),
        'bias_ms':statistics.mean(bias),'spearman':spearman([x['predicted_ms'] for x in pva],[x['actual_env_ms'] for x in pva])}
with open(OUT/'costdb_prediction_summary.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(pred_summary)); w.writeheader(); w.writerow(pred_summary)
# correctness/failures
fails=[]
with open(OUT/'correctness.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['run','task_id','profile_id','valid','ready','cache_hit','env_ms','test_ms'])
    for n,r in runs.items():
        for x in r['records']:
            w.writerow([n,x['task_id'],x['profile_id'],x['valid'],x['ready'],x['cache_hit'],x['env_ms'],x['test_ms']])
            if not x['valid']: fails.append({'run':n,'task_id':x['task_id'],'profile_id':x['profile_id'],'ready':x['ready'],
                'failures':x['failures'][:10],'stderr':x['stderr'][:300]})
with open(OUT/'failures.jsonl','w') as f:
    for x in fails: f.write(json.dumps(x)+'\n')
json.dump({'runs':rows,'rg_speedup':rg_speed,'cdb_speedup':cdb_speed,'ablation':abl,'module_speedups':mods,
    'prediction':pred_summary,'prep':P,'failures':len(fails)},open(OUT/'summary.json','w'),indent=1)
print(json.dumps({'runs':rows,'module_speedups':mods,'prediction':pred_summary,'failures':len(fails)},indent=1))
