from __future__ import annotations
import argparse, json, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import view_lib as V
import rg_lib as L
sys.path.insert(0,str(Path('/mnt/Data/xingkun/node-lite/rg_cdb/code')))
import task_runner as T

BASE=V.BASE; RESULTS=BASE/'results'; RESULTS.mkdir(exist_ok=True)
PROFILES=V.profiles(); REGS={}
def registry(profile):
    name='async' if profile.get('ctdp_out')=='async' else 'main'
    if name not in REGS:
        REGS[name]=L.Registry(V.RG/'ctdp-async-out' if name=='async' else L.CDP/'ctdp-out')
    return REGS[name]
def now(): return time.monotonic_ns()

class Cache:
    def __init__(self,root,capacity=8): self.root=root; self.capacity=capacity; self.d={}; self.events=[]
    def get(self,profile): return self.d.get(profile['profile_id'])
    def put(self,profile,view):
        self.d[profile['profile_id']]=view
        while len(self.d)>self.capacity:
            k=next(iter(self.d)); v=self.d.pop(k); shutil.rmtree(v,ignore_errors=True); self.events.append({'event':'evict','profile':k})

def run_method(name, provider, policy, tasks, seed, root=None, registry_obj=None, canon_out=None):
    root=Path(root) if root else BASE
    run_dir=root/'work'; shutil.rmtree(run_dir,ignore_errors=True); run_dir.mkdir(parents=True)
    cache_root=root/'cache'/'native'; shutil.rmtree(root/'cache',ignore_errors=True); cache_root.mkdir(parents=True)
    views_root=root/'views'; views_root.mkdir(parents=True)
    cache=Cache(views_root); events=[]; records=[]; futures={}; pool=ThreadPoolExecutor(max_workers=2); t0=now()
    def ev(kind,**kw): events.append({'ts_ns':now()-t0,'event':kind,**kw})
    def prepare(profile,bg):
        ev('view_prepare_start',profile=profile['safe_profile_id'],bg=bg)
        t=now(); view,meta=V.prepare(profile,name,registry_obj if provider=='ctdp' else None,L.make_bin(),cache_root,views_root,canon_out=canon_out)
        ev('view_prepare_end',profile=profile['safe_profile_id'],bg=bg,ms=(now()-t)/1e6,ok=meta.get('ok'),key=meta.get('key'),bytes=meta.get('view_bytes'))
        if view is not None: cache.put(profile,views_root/meta['key'])
        return view,meta
    def start_bg(profile):
        if cache.get(profile) is not None or profile['profile_id'] in futures: return
        futures[profile['profile_id']]=pool.submit(prepare,profile,True)
    def ensure(profile):
        v=cache.get(profile)
        if v is not None: return v,True
        f=futures.get(profile['profile_id'])
        if f:
            a=now(); ev('wait_start',profile=profile['safe_profile_id'])
            v,meta=f.result(); ev('wait_end',profile=profile['safe_profile_id'],wait_ms=(now()-a)/1e6)
            futures.pop(profile['profile_id'],None)
            return cache.get(profile) or (views_root/meta['key']),True
        v,meta=prepare(profile,False)
        return (views_root/meta['key'] if v else None),False
    def execute(task, view, hit, idx):
        profile=task['profile']; ws=run_dir/'ws'/f"{idx:02d}-{profile['safe_profile_id']}"; ws.parent.mkdir(parents=True,exist_ok=True)
        if ws.exists(): shutil.rmtree(ws)
        shutil.copytree(V.SOURCE/profile['safe_profile_id'],ws)
        ev('task_start',idx=idx,profile=profile['safe_profile_id'],hit=hit)
        attach_ms,files=V.attach(profile,ws,view) if view else (0,0)
        ev('view_attach',idx=idx,profile=profile['safe_profile_id'],ms=attach_ms,hit=hit,files=files)
        ap=T.apply_patch(ws,task['patch']); ready=ap.returncode==0
        test_ms=0; rc=None; fails=[]; valid=False; exec_start=None
        if ready:
            exec_start=now()-t0; ev('exec_start',idx=idx,profile=profile['safe_profile_id'])
            test_ms,rc,fails,passes,stderr=T.run_tests(profile,task,ws)
            ev('exec_end',idx=idx,profile=profile['safe_profile_id'],ms=test_ms)
            valid=set(task['reference_failures'])==set(fails)
        c=now(); shutil.rmtree(ws,ignore_errors=True); ev('cleanup_end',idx=idx,ms=(now()-c)/1e6)
        return {'run_id':name,'provider':provider,'policy':policy,'task_id':task['instance_id'],
            'profile_id':profile['profile_id'],'index':idx,'view_hit':hit,'attach_ms':attach_ms,
            'test_ms':test_ms,'valid':valid,'ready':ready,'rc':rc,'failures':fails[:20],
            'exec_start_ns':exec_start,'finished_ns':now()-t0}
    ev('run_start')
    if policy=='eager':
        for p in {t['profile']['profile_id']:t['profile'] for t in tasks}.values(): start_bg(p)
        for f in list(futures.values()): f.result()
        futures.clear()
        for idx,task in enumerate(tasks):
            v=cache.get(task['profile']); records.append(execute(task,v,True,idx))
    elif policy=='pipeline':
        first=tasks[0]; v,_=ensure(first['profile'])
        others=list({t['profile']['profile_id']:t['profile'] for t in tasks[1:]}.values())
        for p in others: start_bg(p)
        records.append(execute(first,v,False,0))
        for idx,task in enumerate(tasks[1:],1):
            v,hit=ensure(task['profile']); records.append(execute(task,v,hit,idx))
    else:
        for idx,task in enumerate(tasks):
            v,hit=ensure(task['profile']); records.append(execute(task,v,hit,idx))
    for f in list(futures.values()): f.result()
    pool.shutdown(); end=now(); ev('run_end')
    execs=[(r['exec_start_ns'],r['exec_start_ns']+r['test_ms']*1e6) for r in records if r['exec_start_ns']]
    bgs=[]
    for e in events:
        if e['event']=='view_prepare_start' and e.get('bg'):
            endev=next((x for x in events if x['event']=='view_prepare_end' and x.get('bg') and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
            if endev: bgs.append((e['ts_ns'],endev['ts_ns']))
    overlap=0
    for a,b in execs:
        for c,d in bgs: overlap+=max(0,min(b,d)-max(a,c))
    first_exec=min((r['exec_start_ns'] for r in records if r['exec_start_ns']),default=None)
    summary={'run_id':name,'provider':provider,'policy':policy,'ttfe_s':first_exec/1e9 if first_exec else None,
        'makespan_s':max((r['finished_ns'] for r in records),default=0)/1e9,'full_s':(end-t0)/1e9,
        'view_prepare_total_s':sum(e.get('ms',0) for e in events if e['event']=='view_prepare_end')/1000,
        'attach_total_s':sum(r['attach_ms'] for r in records)/1000,
        'wait_total_s':sum(e.get('wait_ms',0) for e in events if e['event']=='wait_end')/1000,
        'test_total_s':sum(r['test_ms'] for r in records)/1000,
        'bg_wall_s':sum(b-a for a,b in bgs)/1e9,'overlap_s':overlap/1e9,
        'overlap_ratio':overlap/1e9/(sum(b-a for a,b in bgs)/1e9) if bgs else 0,
        'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
        'view_hits':sum(1 for r in records if r['view_hit']),'view_misses':sum(1 for r in records if not r['view_hit']),
        'views':len(cache.d),'storage_bytes':L.du(views_root),'records':records,'events':events}
    out_results=root/'results'; out_results.mkdir(exist_ok=True)
    json.dump(summary,open(out_results/f'{name}.json','w'),indent=1)
    print(name,'ttfe',round(summary['ttfe_s'] or 0,1),'makespan',round(summary['makespan_s'],1),'full',round(summary['full_s'],1),'valid',summary['valid'],'hits',summary['view_hits'],flush=True)
    return summary

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--methods',default='P0-R,P2-R,P3-R,P6'); ap.add_argument('--tasks',type=int,default=0); ap.add_argument('--seed',type=int,default=20261126)
    a=ap.parse_args(); tasks=V.tasks(a.tasks)
    specs={'P0-R':('native','demand'),'P2-R':('native','pipeline'),'P3-R':('ctdp','eager'),'P6':('ctdp','pipeline')}
    out=[]
    try:
        for m in a.methods.split(','):
            provider,policy=specs[m]; print('===',m,provider,policy,flush=True)
            out.append(run_method(m,provider,policy,tasks,a.seed))
    finally:
        for r in REGS.values(): r.close()
    (BASE/'state').mkdir(exist_ok=True)
    json.dump([{k:v for k,v in x.items() if k not in ('records','events')} for x in out],open(BASE/'state'/'runs.json','w'),indent=1)
    print('DONE')
if __name__=='__main__': main()
