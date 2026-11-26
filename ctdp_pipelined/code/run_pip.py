from __future__ import annotations
import argparse, json, shutil, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pip_lib as P
sys.path.insert(0,str(P.RG/'code'))
import task_runner as T
BASE=P.BASE; RESULTS=BASE/'results'; RESULTS.mkdir(exist_ok=True); LOGS=BASE/'logs'; LOGS.mkdir(exist_ok=True)

def now(): return time.monotonic_ns()

def run_method(name, provider, policy, tasks, seed, registry_map, bin_dir, lookahead=2):
    run_dir=BASE/'work'/name; shutil.rmtree(run_dir,ignore_errors=True); run_dir.mkdir(parents=True)
    cache_root=BASE/'cache'/name; shutil.rmtree(cache_root,ignore_errors=True); cache_root.mkdir(parents=True)
    events=[]; records=[]; warmed=set(); futures={}; t0=now()
    def ev(kind, **kw): events.append({'ts_ns':now()-t0,'event':kind,**kw})
    def do_prewarm(profile):
        ev('bg_start',profile=profile['safe_profile_id'])
        _t=now()
        reg=registry_map['async'] if profile.get('ctdp_out')=='async' else registry_map['main'] if provider=='ctdp' else None
        ok,cmds=P.prewarm(profile,cache_root,reg,bin_dir,name)
        ev('bg_end',profile=profile['safe_profile_id'],ok=ok,ms=(now()-_t)/1e6)
        return ok,cmds
    def start_bg(profile):
        if profile['safe_profile_id'] in warmed or profile['safe_profile_id'] in futures: return
        futures[profile['safe_profile_id']]=pool.submit(do_prewarm,profile)
    def ensure(profile):
        f=futures.get(profile['safe_profile_id'])
        if f:
            a=now(); ev('wait_start',profile=profile['safe_profile_id'])
            f.result(); ev('wait_end',profile=profile['safe_profile_id'],wait_ms=(now()-a)/1e6)
            warmed.add(profile['safe_profile_id']); futures.pop(profile['safe_profile_id'],None)
    def execute(task, idx, after_install=None):
        profile=task['profile']; reg=registry_map['async'] if profile.get('ctdp_out')=='async' else registry_map['main'] if provider=='ctdp' else None
        ws=run_dir/'ws'/f"{idx:02d}-{profile['safe_profile_id']}"; ws.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(P.SOURCES/profile['safe_profile_id'],ws)
        ev('workspace_start',idx=idx,profile=profile['safe_profile_id'])
        t_install=now()
        ok,cmds=P.install(profile,ws,cache_root,reg,bin_dir)
        ev('install_end',idx=idx,profile=profile['safe_profile_id'],ms=(now()-t_install)/1e6,ok=ok)
        if after_install is not None: after_install()
        ap=T.apply_patch(ws,task['patch']); ready=ok and ap.returncode==0
        test_ms=0; rc=None; fails=[]; valid=False
        exec_start=None; exec_end=None
        if ready:
            exec_start=now()-t0; ev('exec_start',idx=idx,profile=profile['safe_profile_id'])
            test_ms,rc,fails,passes,stderr=T.run_tests(profile,task,ws)
            exec_end=now()-t0; ev('exec_end',idx=idx,profile=profile['safe_profile_id'],ms=test_ms)
            valid=set(task['reference_failures'])==set(fails)
        c0=now(); shutil.rmtree(ws,ignore_errors=True); ev('cleanup_end',idx=idx,ms=(now()-c0)/1e6)
        rec={'run_id':name,'provider':provider,'policy':policy,'task_id':task['instance_id'],
             'profile_id':profile['profile_id'],'index':idx,'install_ms':(now()-t_install)/1e6,
             'test_ms':test_ms,'valid':valid,'ready':ready,'rc':rc,'failures':fails[:20],
             'prewarmed':profile['safe_profile_id'] in warmed,'exec_start_ns':exec_start,
             'exec_end_ns':exec_end,'finished_ns':now()-t0}
        return rec
    pool=ThreadPoolExecutor(max_workers=2)
    try:
        if policy=='pipeline':
            first=tasks[0]
            ev('run_start')
            others=list({t['profile']['profile_id']:t['profile'] for t in tasks[1:]}.values())
            rec=execute(first,0,after_install=(lambda: [start_bg(p) for p in others] if lookahead>0 else None)); records.append(rec)
            for idx,task in enumerate(tasks[1:],1):
                ensure(task['profile']); records.append(execute(task,idx))
        else:
            if policy=='eager':
                ev('run_start')
                for profile in {t['profile']['profile_id']:t['profile'] for t in tasks}.values(): start_bg(profile)
                for f in list(futures.values()): f.result()
                for p in list(warmed): pass
                warmed.update(futures.keys()); futures.clear()
            else:
                ev('run_start')
            for idx,task in enumerate(tasks):
                if policy!='eager': ensure(task['profile'])
                records.append(execute(task,idx))
    finally:
        for f in list(futures.values()): f.result()
        pool.shutdown()
    end=now(); ev('run_end')
    # intervals
    execs=[(r['exec_start_ns'],r['exec_end_ns']) for r in records if r['exec_start_ns']]
    bgs=[(e['ts_ns'],next((x['ts_ns'] for x in events if x['event']=='bg_end' and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),end-t0)) for e in events if e['event']=='bg_start']
    def union(iv): 
        iv=sorted(iv); out=[]
        for a,b in iv:
            if out and a<=out[-1][1]: out[-1]=(out[-1][0],max(out[-1][1],b))
            else: out.append((a,b))
        return out
    def dur(iv): return sum(b-a for a,b in union(iv))/1e9
    overlap=0
    for a,b in execs:
        for c,d in bgs: overlap+=max(0,min(b,d)-max(a,c))
    first_exec=min((r['exec_start_ns'] for r in records if r['exec_start_ns']),default=None)
    makespan=(max((r['finished_ns'] for r in records),default=0))/1e9
    summary={'run_id':name,'provider':provider,'policy':policy,'ts_ns_start':t0,'ts_ns_end':end,
             'ttfe_s':(first_exec)/1e9 if first_exec else None,'makespan_s':makespan,'full_s':(end-t0)/1e9,
             'exec_wall_s':dur(execs),'bg_wall_s':dur(bgs),'overlap_s':overlap/1e9,
             'overlap_ratio':(overlap/1e9/dur(bgs)) if dur(bgs)>0 else None,
             'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
             'prep_install_s':sum(r['install_ms'] for r in records)/1000,
             'records':records,'events':events}
    json.dump(summary,open(RESULTS/f'{name}.json','w'),indent=1)
    print(name,'makespan',round(makespan,1),'ttfe',round(summary['ttfe_s'] or 0,1),'overlap',round(overlap/1e9,1),'valid',summary['valid'],flush=True)
    return summary

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--methods',default='P0,P1,P2,P3,P4'); ap.add_argument('--seed',type=int,default=20261126); ap.add_argument('--tasks',type=int,default=0)
    args=ap.parse_args()
    tasks=P.tasks();
    if args.tasks: tasks=tasks[:args.tasks]
    if args.tasks: tasks=tasks[:args.tasks]
    bin_dir=P.L.make_bin()
    regs={'main':P.L.Registry(P.L.CDP/'ctdp-out'),'async':P.L.Registry(P.BASE.parent/'rg_cdb'/'ctdp-async-out')}
    specs={'P0':(None,'demand'),'P1':('native','eager'),'P2':('native','pipeline'),'P3':('ctdp','eager'),'P4':('ctdp','pipeline')}
    out=[]
    try:
        for m in args.methods.split(','):
            provider,policy=specs[m]; print('===',m,provider,policy,flush=True)
            out.append(run_method(m,provider or 'native',policy,tasks,args.seed,regs,bin_dir))
    finally:
        for r in regs.values(): r.close()
    (BASE/'state').mkdir(exist_ok=True)
    json.dump([{k:v for k,v in x.items() if k not in ('records','events')} for x in out],open(BASE/'state'/'runs.json','w'),indent=1)
    print('DONE')
if __name__=='__main__': main()
