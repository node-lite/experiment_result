from __future__ import annotations
import argparse, csv, json, random, shutil, time
from pathlib import Path
import rg_lib as L
import task_runner as T

BASE=L.BASE; RESULTS=BASE/'results'; RESULTS.mkdir(exist_ok=True)
profiles={p['profile_id']:p for p in map(json.loads,open(BASE/'profile_manifest.jsonl'))}
selected=json.load(open(BASE/'state'/'selected_tasks.json'))
pre=json.load(open(BASE/'state'/'precheck.json'))
pairs={}; shared={}
for r in csv.DictReader(open('/mnt/Data/xingkun/node-lite/experiment_result/phase4/all_pair_predictions.csv')):
    s,t=r['source_profile_id'],r['target_profile_id']
    if s in profiles and t in profiles:
        pairs[(s,t)]=float(r['predicted_ms']); shared[(s,t)]=int(r['shared_object_count'])

def build_tasks():
    out=[]
    for pid,ts in selected.items():
        p=profiles[pid]; good=[]
        for i,t in enumerate(ts):
            ref=pre.get(f"{pid}|{i}",{})
            if not ref.get('expected_ok'): continue
            good.append({'instance_id':t['instance_id'],'profile':p,'files':t['files'],'f2p':t['f2p'],
                         'patch':t['patch'],'reference_failures':ref.get('fails_all',[])})
            if len(good)>=4: break
        out.extend(good)
    return out

def run(name,mode,policy,tasks,seed,capacity,registry_map):
    run_id=name; cache_dir=BASE/'state'/'cache'/run_id
    if cache_dir.exists(): shutil.rmtree(cache_dir)
    cache=T.Cache(cache_dir,capacity) if mode in ('rg1','rg2') else None
    log_dir=BASE/'logs'/run_id; log_dir.mkdir(parents=True,exist_ok=True)
    pending=list(tasks); current=None; records=[]; transitions=[]; decisions=[]
    t0=time.perf_counter()
    idx=0
    while pending:
        d0=time.perf_counter()
        task=T.choose(policy,pending,current,seed,pairs,shared)
        dec_ms=(time.perf_counter()-d0)*1000
        pending.remove(task)
        profile=task['profile']; reg=registry_map['async'] if profile.get('ctdp_out')=='async' else registry_map['main']
        pred=pairs.get((current,profile['profile_id']),None) if current else None
        if current==profile['profile_id']: pred=0.0
        rec=T.run_task(run_id,profile,task,mode,reg,L.make_bin(),cache,log_dir,idx)
        rec['policy']=policy; rec['decision_ms']=dec_ms; rec['predicted_ms']=pred
        records.append(rec)
        transitions.append({'run_id':run_id,'policy':policy,'source_profile_id':current,'target_profile_id':profile['profile_id'],
            'predicted_ms':pred,'actual_env_ms':rec['env_ms'],'cache_hit':rec['cache_hit'],'valid':rec['valid']})
        decisions.append({'run_id':run_id,'decision_id':idx,'policy':policy,'pending':len(pending)+1,
            'chosen_task_id':task['instance_id'],'chosen_profile':profile['profile_id'],
            'predicted_ms':pred,'decision_ms':dec_ms,'cache_hit':rec['cache_hit']})
        current=profile['profile_id']; idx+=1
        print(f"{name} {idx:02d}/{len(tasks)} {profile['safe_profile_id'][:22]} {mode} hit={rec['cache_hit']} env={rec['env_ms']:.0f}ms test={rec['test_ms']:.0f}ms valid={rec['valid']}",flush=True)
    makespan=(time.perf_counter()-t0)*1000
    batch={'run_id':name,'mode':mode,'policy':policy,'seed':seed,'capacity':capacity,
           'makespan_ms':makespan,'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
           'env_total_ms':sum(r['env_ms'] for r in records),'test_total_ms':sum(r['test_ms'] for r in records),
           'cleanup_total_ms':sum(r['cleanup_ms'] for r in records),'decision_total_ms':sum(r['decision_ms'] for r in records),
           'cache_hits':sum(1 for r in records if r['cache_hit']),'cache_misses':sum(1 for r in records if not r['cache_hit']),
           'evictions':len(cache.events) if cache else 0,'records':records,'transitions':transitions,'decisions':decisions}
    json.dump(batch,open(RESULTS/f"{name}.json",'w'),indent=1)
    return batch

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--seed',type=int,default=20261126); ap.add_argument('--capacity',type=int,default=2)
    ap.add_argument('--only',default=''); args=ap.parse_args()
    tasks=build_tasks()
    rng=random.Random(args.seed); rng.shuffle(tasks)
    print('tasks',len(tasks),'profiles',len({t['profile']['profile_id'] for t in tasks}),flush=True)
    json.dump([{'instance_id':t['instance_id'],'profile_id':t['profile']['profile_id'],'files':t['files']} for t in tasks],
              open(BASE/'state'/'task_order.json','w'),indent=1)
    regs={'main':L.Registry(L.CDP/'ctdp-out'),'async':L.Registry(BASE/'ctdp-async-out')}
    specs=[('rg0','ctpd_fresh','fifo'),('rg1','rg1','fifo'),('rg2','rg2','fifo'),
           ('a0','native_fresh','fifo'),('c1','rg2','random'),('c2','rg2','similarity'),
           ('c3','rg2','same_profile'),('c4','rg2','costdb')]
    only={x for x in args.only.split(',') if x}
    batches=[]
    try:
        for name,mode,policy in specs:
            if only and name not in only: continue
            print('===',name,mode,policy,flush=True)
            batches.append(run(name,mode,policy,tasks,args.seed,args.capacity,regs))
    finally:
        for r in regs.values(): r.close()
    json.dump([{k:v for k,v in b.items() if k not in ('records','transitions','decisions')} for b in batches],
              open(BASE/'state'/'batches.json','w'),indent=1)
    print('DONE',len(batches))

if __name__=='__main__': main()
