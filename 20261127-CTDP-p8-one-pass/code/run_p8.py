from __future__ import annotations
import argparse, json, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import view_lib as V
import rg_lib as L
from proxy_registry import ProxyRegistry
sys.path.insert(0,str(Path('/mnt/Data/xingkun/node-lite/rg_cdb/code')))
import task_runner as T

BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p8'); BASE.mkdir(exist_ok=True)
def now(): return time.monotonic_ns()

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--tasks',type=int,default=0); a=ap.parse_args()
    tasks=V.tasks(a.tasks); root=BASE/'P8'
    if root.exists(): shutil.rmtree(root)
    root.mkdir(parents=True)
    cache_root=root/'cache'/'native'; cache_root.mkdir(parents=True)
    views_root=root/'views'; views_root.mkdir(parents=True)
    proxy=ProxyRegistry(root/'proxy')
    events=[]; records=[]; futures={}; views={}; pool=ThreadPoolExecutor(max_workers=2); t0=now()
    def ev(kind,**kw): events.append({'ts_ns':now()-t0,'event':kind,**kw})
    def prep(profile,bg):
        if profile['profile_id'] in views: return views[profile['profile_id']],{'ok':True,'cached':True}
        ev('profile_prepare_start',profile=profile['safe_profile_id'],bg=bg)
        t=now(); view,meta=V.prepare(profile,'P8',proxy,L.make_bin(),cache_root,views_root,canon_out=L.CDP/'ctdp-out')
        ev('profile_prepare_end',profile=profile['safe_profile_id'],bg=bg,ms=(now()-t)/1e6,**{k:meta.get(k) for k in ('ok','key','view_bytes')})
        vp=(views_root/meta['key'] if view is not None else None)
        if vp is not None: views[profile['profile_id']]=vp
        return vp,meta
    def start_bg(p):
        if p['profile_id'] in futures or p['profile_id'] in views: return
        futures[p['profile_id']]=pool.submit(prep,p,True)
    def ensure(p):
        if p['profile_id'] in views: return views[p['profile_id']],{'ok':True}
        if p['profile_id'] in futures:
            a=now(); ev('wait_start',profile=p['safe_profile_id'])
            v,m=futures.pop(p['profile_id']).result(); ev('wait_end',profile=p['safe_profile_id'],wait_ms=(now()-a)/1e6)
            return v,m
        return prep(p,False)
    def execute(task,view,hit,idx):
        prof=task['profile']; ws=root/'work'/f'{idx:02d}-{prof["safe_profile_id"]}'; ws.parent.mkdir(parents=True,exist_ok=True)
        if ws.exists(): shutil.rmtree(ws)
        shutil.copytree(V.SOURCE/prof['safe_profile_id'],ws)
        attach,ac=V.attach(prof,ws,view) if view else (0,0)
        ap=T.apply_patch(ws,task['patch']); ready=ap.returncode==0
        test=0; valid=False; fails=[]; rc=None; ex=None
        if ready:
            ex=now()-t0; ev('exec_start',idx=idx,profile=prof['safe_profile_id'])
            test,rc,fails,passes,stderr=T.run_tests(prof,task,ws)
            ev('exec_end',idx=idx,profile=prof['safe_profile_id'],ms=test)
            valid=set(task['reference_failures'])==set(fails)
        shutil.rmtree(ws,ignore_errors=True)
        return {'run_id':'P8','task_id':task['instance_id'],'profile_id':prof['profile_id'],'index':idx,'view_hit':hit,
                'attach_ms':attach,'test_ms':test,'valid':valid,'ready':ready,'rc':rc,'failures':fails[:20],
                'exec_start_ns':ex,'finished_ns':now()-t0}
    ev('run_start')
    first=tasks[0]; v,m=ensure(first['profile'])
    others=list({t['profile']['profile_id']:t['profile'] for t in tasks[1:]}.values())
    for p in others: start_bg(p)
    records.append(execute(first,v,False,0))
    for idx,task in enumerate(tasks[1:],1):
        v,m=ensure(task['profile']); records.append(execute(task,v,True,idx))
    for f in list(futures.values()): f.result()
    pool.shutdown(); end=now(); ev('run_end')
    execs=[(r['exec_start_ns'],r['exec_start_ns']+r['test_ms']*1e6) for r in records if r['exec_start_ns']]
    bgs=[]
    for e in events:
        if e['event']=='profile_prepare_start' and e.get('bg'):
            endev=next((x for x in events if x['event']=='profile_prepare_end' and x.get('bg') and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
            if endev: bgs.append((e['ts_ns'],endev['ts_ns']))
    overlap=sum(max(0,min(b,d)-max(a,c)) for a,b in execs for c,d in bgs)
    first_exec=min((r['exec_start_ns'] for r in records if r['exec_start_ns']),default=None)
    summary={'run_id':'P8','provider':'ctdp-proxy','policy':'one-pass-pipeline','prep_s':0.0,
             'ttfe_s':first_exec/1e9 if first_exec else None,'makespan_s':max(r['finished_ns'] for r in records)/1e9,
             'full_s':(end-t0)/1e9,'full_cost_s':(end-t0)/1e9,
             'view_prepare_s':sum(e.get('ms',0) for e in events if e['event']=='profile_prepare_end')/1000,
             'attach_s':sum(r['attach_ms'] for r in records)/1000,'wait_s':sum(e.get('wait_ms',0) for e in events if e['event']=='wait_end')/1000,
             'test_s':sum(r['test_ms'] for r in records)/1000,'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
             'view_hits':sum(1 for r in records if r['view_hit']),'view_misses':sum(1 for r in records if not r['view_hit']),
             'bg_wall_s':sum(b-a for a,b in bgs)/1e9,'overlap_s':overlap/1e9,
             'overlap_ratio':overlap/1e9/(sum(b-a for a,b in bgs)/1e9) if bgs else 0,
             'storage_bytes':L.du(views_root),'cas_bytes':L.du(root/'proxy'/'cas'),
             'proxy':{'tarballs':proxy.stats.tarballs,'metadata':proxy.stats.metadata,'bytes':proxy.stats.bytes,'hits':proxy.stats.hits},
             'records':records,'events':events}
    (root/'results').mkdir(exist_ok=True); json.dump(summary,open(root/'results'/'P8.json','w'),indent=1)
    print('P8 ttfe',round(summary['ttfe_s'],1),'makespan',round(summary['makespan_s'],1),'FULL',round(summary['full_cost_s'],1),'valid',summary['valid'],'cas',summary['cas_bytes'],flush=True)
    proxy.close()
if __name__=='__main__': main()
