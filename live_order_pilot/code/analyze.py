import json, statistics
from pathlib import Path
RES=Path('results'); OUT=Path('analysis'); OUT.mkdir(exist_ok=True)

batches=[]
for r in (1,2,3):
    for p in 'ABC':
        f=RES/f"round{r}_{p}.json"
        if not f.exists(): continue
        d=json.load(open(f)); d['wall_s']=d['batch_wall_ms']/1000
        batches.append(d)
by={(b['round'],b['policy']):b for b in batches}

rows=[]
for b in sorted(batches,key=lambda x:(x['round'],'ABC'.index(x['policy']))):
    recs=b['records']; n=len(recs)
    adj=sum(1 for a,c in zip(recs,recs[1:]) if a['profile_id']==c['profile_id'])
    rows.append({
        "round":b['round'],"policy":b['policy'],"batch_wall_s":b['wall_s'],
        "prep_s":b['sum_prepare_ms']/1000,"test_s":b['sum_test_ms']/1000,
        "cleanup_s":b['sum_cleanup_ms']/1000,"decision_s":b['sum_decision_ms']/1000,
        "cold_installs":b['cold_installs'],"warm_attaches":b['warm_attaches'],
        "same_profile_adjacency":adj/(n-1),
        "correct":b['correct_count'],"n":n,
    })
with open(OUT/'batches.csv','w') as f:
    f.write(','.join(rows[0])+'\n')
    for r in rows: f.write(','.join(str(r[k]) for k in r)+'\n')

pair_rows=[]
for r in (1,2,3):
    A=by.get((r,'A')); B=by.get((r,'B')); C=by.get((r,'C'))
    if not (A and B and C): continue
    a,b,c=A['wall_s'],B['wall_s'],C['wall_s']
    pair_rows.append({"round":r,"A_s":round(a,3),"B_s":round(b,3),"C_s":round(c,3),
        "A_minus_B_s":round(a-b,3),"B_minus_C_s":round(b-c,3),
        "A_minus_B_net_pct":round((a-b)/a*100,3) if a else None,
        "C_vs_B_net_pct":round((b-c)/b*100,3) if b else None,
        "C_vs_A_net_pct":round((a-c)/a*100,3) if a else None})
with open(OUT/'pairing.csv','w') as f:
    f.write(','.join(pair_rows[0])+'\n')
    for r in pair_rows: f.write(','.join(str(r[k]) for k in r)+'\n')

summary={"batches":rows,"pairing":pair_rows}
if pair_rows:
    med=lambda k: statistics.median([p[k] for p in pair_rows])
    summary["median_C_vs_B_net_pct"]=med("C_vs_B_net_pct")
    summary["median_C_vs_A_net_pct"]=med("C_vs_A_net_pct")
    summary["median_A_minus_B_s"]=med("A_minus_B_s")
    summary["median_A_minus_B_pct"]=med("A_minus_B_net_pct")
    summary["median_B_minus_C_s"]=med("B_minus_C_s")
    def rng(p,k):
        vals=[x[k] for x in rows if x['policy']==p]
        return max(vals)-min(vals)
    summary["noise_range_s"]={p:rng(p,'batch_wall_s') for p in 'ABC'}
    summary["noise_threshold_A_B_s"]=max(rng('A','batch_wall_s'),rng('B','batch_wall_s'))
    summary["noise_threshold_B_C_s"]=max(rng('B','batch_wall_s'),rng('C','batch_wall_s'))
    summary["all_correct"]=all(r['correct']==r['n'] for r in rows)
    summary["b_beats_a_all"]=all(p['A_minus_B_s']>0 for p in pair_rows)
    summary["c_beats_b_all"]=all(p['B_minus_C_s']>0 for p in pair_rows)
    summary["c_beats_a_all"]=all(p['C_vs_A_net_pct']>0 for p in pair_rows)
# per-mode phase statistics
def q95(v):
    return statistics.quantiles(v,n=20)[18] if len(v)>=2 else (v[0] if v else 0)
per_mode={}
for p in 'ABC':
    recs=[x for r in (1,2,3) for x in by[(r,p)]['records']]
    cold=[x['dependency_ms'] for x in recs if x['dependency_mode']=='cold_install']
    warm=[x['dependency_ms'] for x in recs if x['dependency_mode']=='warm_attach']
    tests=[x['test_ms'] for x in recs]
    per_mode[p]={"cold_installs":len(cold),"warm_attaches":len(warm),
        "cold_median_ms":statistics.median(cold) if cold else None,"cold_p95_ms":q95(cold) if cold else None,
        "warm_median_ms":statistics.median(warm) if warm else None,"warm_p95_ms":q95(warm) if warm else None,
        "test_median_ms":statistics.median(tests),"test_p95_ms":q95(tests),
        "dependency_total_s":sum(x['dependency_ms'] for x in recs)/1000}
summary["per_mode"]=per_mode

# first divergence between B and C (orders/decisions)
divergence=[]
for r in (1,2,3):
    bo=[x['request_id'] for x in by[(r,'B')]['records']]
    co=[x['request_id'] for x in by[(r,'C')]['records']]
    idx=next((i for i,(a,b) in enumerate(zip(bo,co)) if a!=b), None)
    if idx is not None:
        bd=by[(r,'B')]['decisions'][idx]; cd=by[(r,'C')]['decisions'][idx]
        divergence.append({"round":r,"step":idx+1,"window_profiles":cd['window_profiles'],
            "last_profile":cd['last_profile'],
            "B_choice":bd['chosen_profile'],"B_reason":bd['reason'],
            "C_choice":cd['chosen_profile'],"C_reason":cd['reason'],"C_score_ms":cd['score'],
            "B_task_dependency_ms":by[(r,'B')]['records'][idx]['dependency_ms'],
            "C_task_dependency_ms":by[(r,'C')]['records'][idx]['dependency_ms']})
summary["divergence"]=divergence
json.dump(summary,open(OUT/'analysis.json','w'),indent=1)
print(json.dumps({k:v for k,v in summary.items() if k not in ('batches','pairing')},indent=1))
