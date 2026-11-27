from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import view_lib as V
import rg_lib as L
sys.path.insert(0,str(Path('/mnt/Data/xingkun/node-lite/rg_cdb/code')))
import task_runner as T

BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p7'); BASE.mkdir(exist_ok=True)
CTDP=Path('/mnt/Data/xingkun/node-lite/CTDP'); IDS=Path('/mnt/Data/xingkun/node-lite/ctdp_p6_prep8_ids.txt')
def now(): return time.monotonic_ns()
def net():
    rx=tx=0
    for line in open('/proc/net/dev'):
        if ':' not in line: continue
        iface,rest=line.split(':',1)
        if iface.strip()=='lo': continue
        p=rest.split(); rx+=int(p[0]); tx+=int(p[8])
    return rx,tx
def env(root):
    home=root/'home'; cache=root/'pm-cache'; e=dict(os.environ)
    for d in (home,home/'xdg-cache',home/'xdg-data',cache,cache/'npm',cache/'yarn',cache/'pnpm',cache/'bun'):
        d.mkdir(parents=True,exist_ok=True)
    e.update({'HOME':str(home),'XDG_CACHE_HOME':str(home/'xdg-cache'),'XDG_DATA_HOME':str(home/'xdg-data'),
        'npm_config_cache':str(cache/'npm'),'YARN_CACHE_FOLDER':str(cache/'yarn'),'YARN_ENABLE_GLOBAL_CACHE':'false',
        'BUN_INSTALL_CACHE_DIR':str(cache/'bun'),'PNPM_HOME':str(cache/'pnpm'),'npm_config_userconfig':'/dev/null',
        'PYTHONPATH':'/home/xingkun/.local/lib/python3.12/site-packages'+(':'+e['PYTHONPATH'] if e.get('PYTHONPATH') else ''),
        'CI':'1','NO_COLOR':'1','TERM':'dumb'})
    return e

def base_prep(root):
    out=root/'ctdp-base'; out.mkdir(parents=True,exist_ok=True)
    e=env(root); stages=[]
    for s,args in [('discover',['discover','--ids',str(IDS)]),('resolve',['resolve']),('normalize',['normalize']),('aggregate',['aggregate'])]:
        rx0,tx0=net(); t0=time.perf_counter()
        p=subprocess.run([str(CTDP/'nodelite-deps'),*args,'--out',str(out)],cwd=str(CTDP),env=e,
                         stdout=open(root/f'{s}.out','w'),stderr=open(root/f'{s}.err','w'))
        ms=(time.perf_counter()-t0)*1000; rx1,tx1=net()
        stages.append({'stage':s,'rc':p.returncode,'wall_ms':ms,'rx_bytes':rx1-rx0,'tx_bytes':tx1-tx0})
        print('base',s,'rc',p.returncode,'wall',round(ms/1000,2),flush=True)
        if p.returncode!=0: raise RuntimeError(s)
    (root/'base_stages.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in stages))
    return out,sum(x['wall_ms'] for x in stages)/1000

def profile_out(root,base,profile):
    safe=profile['safe_profile_id']; op=root/'ctdp-profiles'/safe; op.mkdir(parents=True,exist_ok=True)
    shutil.copy(base/'inventory.json',op/'inventory.json'); shutil.copy(base/'resolution.json',op/'resolution.json')
    if (op/'projects').is_symlink(): (op/'projects').unlink()
    elif (op/'projects').exists(): shutil.rmtree(op/'projects')
    (op/'projects').symlink_to(base/'projects',target_is_directory=True)
    (op/'global').mkdir(exist_ok=True)
    gm=json.load(open(base/'global'/'global_manifest.json'))
    arts=[]
    for a in gm.get('artifacts',[]):
        refs={r.get('profile_id') for r in a.get('referenced_by',[])}
        if profile['profile_id'] in refs: arts.append(a)
    gm2=dict(gm); gm2['artifacts']=arts
    (op/'global'/'global_manifest.json').write_text(json.dumps(gm2,indent=1))
    cs=root/'cas-shared'; cs.mkdir(exist_ok=True)
    if not (op/'cas').exists(): (op/'cas').symlink_to(cs,target_is_directory=True)
    for d in ('logs','reports','state'): (op/d).mkdir(exist_ok=True)
    return op,len(arts)

def prepare_profile(root,base,profile,run_id,cache_root,views_root):
    t0=time.perf_counter(); op,narts=profile_out(root,base,profile)
    e=env(root); rx0,tx0=net()
    p=subprocess.run([str(CTDP/'nodelite-deps'),'prefetch','--out',str(op),'--jobs','8'],cwd=str(CTDP),env=e,
                     stdout=open(root/f"prefetch-{profile['safe_profile_id']}.out",'w'),
                     stderr=open(root/f"prefetch-{profile['safe_profile_id']}.err",'w'))
    pref_ms=(time.perf_counter()-t0)*1000; rx1,tx1=net()
    if p.returncode!=0:
        return None,{'ok':False,'prefetch_ms':pref_ms,'artifacts':narts}
    reg=L.Registry(op)
    try:
        t=time.perf_counter()
        view,meta=V.prepare(profile,run_id,reg,L.make_bin(),cache_root,views_root,canon_out=base)
        view_ms=(time.perf_counter()-t)*1000
    finally:
        reg.close()
    return view,{'ok':meta.get('ok'),'prefetch_ms':pref_ms,'view_ms':view_ms,'artifacts':narts,'rx_bytes':rx1-rx0,'tx_bytes':tx1-tx0,'key':meta.get('key')}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--tasks',type=int,default=0); a=ap.parse_args()
    tasks=V.tasks(a.tasks); root=BASE/'P7'
    if root.exists(): shutil.rmtree(root)
    root.mkdir(parents=True)
    global_out,global_s=base_prep(root)
    cache_root=root/'cache'/'native'; cache_root.mkdir(parents=True)
    views_root=root/'views'; views_root.mkdir(parents=True)
    events=[]; records=[]; futures={}; views={}; pool=ThreadPoolExecutor(max_workers=2); t0=now()
    def ev(kind,**kw): events.append({'ts_ns':now()-t0,'event':kind,**kw})
    def prep(profile,bg):
        if profile['profile_id'] in views: return views[profile['profile_id']],{'ok':True,'cached':True}
        ev('profile_prepare_start',profile=profile['safe_profile_id'],bg=bg)
        t=now(); view,meta=prepare_profile(root,global_out,profile,'P7',cache_root,views_root)
        ev('profile_prepare_end',profile=profile['safe_profile_id'],bg=bg,ms=(now()-t)/1e6,**{k:meta.get(k) for k in ('ok','prefetch_ms','view_ms','artifacts','rx_bytes','tx_bytes','key')})
        vp=(views_root/meta['key'] if view is not None else None)
        if vp is not None: views[profile['profile_id']]=vp
        return vp,meta
    def start_bg(p):
        if p['profile_id'] in futures or p['profile_id'] in views: return
        futures[p['profile_id']]=pool.submit(prep,p,True)
    def ensure(p):
        if p['profile_id'] in views: return views[p['profile_id']],{'ok':True,'cached':True}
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
        return {'run_id':'P7','task_id':task['instance_id'],'profile_id':prof['profile_id'],'index':idx,'view_hit':hit,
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
    # overlap bg vs exec
    execs=[(r['exec_start_ns'],r['exec_start_ns']+r['test_ms']*1e6) for r in records if r['exec_start_ns']]
    bgs=[]
    for e in events:
        if e['event']=='profile_prepare_start' and e.get('bg'):
            endev=next((x for x in events if x['event']=='profile_prepare_end' and x.get('bg') and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
            if endev: bgs.append((e['ts_ns'],endev['ts_ns']))
    overlap=sum(max(0,min(b,d)-max(a,c)) for a,b in execs for c,d in bgs)
    first_exec=min((r['exec_start_ns'] for r in records if r['exec_start_ns']),default=None)
    summary={'run_id':'P7','provider':'ctdp','policy':'per-profile-pipeline','prep_s':global_s,
             'ttfe_s':first_exec/1e9 if first_exec else None,'makespan_s':max(r['finished_ns'] for r in records)/1e9,
             'full_s':(end-t0)/1e9,'full_cost_s':global_s+(end-t0)/1e9,
             'view_prepare_s':sum(e.get('ms',0) for e in events if e['event']=='profile_prepare_end')/1000,
             'attach_s':sum(r['attach_ms'] for r in records)/1000,'wait_s':sum(e.get('wait_ms',0) for e in events if e['event']=='wait_end')/1000,
             'test_s':sum(r['test_ms'] for r in records)/1000,'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
             'view_hits':sum(1 for r in records if r['view_hit']),'view_misses':sum(1 for r in records if not r['view_hit']),
             'bg_wall_s':sum(b-a for a,b in bgs)/1e9,'overlap_s':overlap/1e9,
             'overlap_ratio':overlap/1e9/(sum(b-a for a,b in bgs)/1e9) if bgs else 0,
             'storage_bytes':L.du(views_root),'base_stages':[json.loads(l) for l in open(root/'base_stages.jsonl')],
             'records':records,'events':events}
    (root/'results').mkdir(exist_ok=True); json.dump(summary,open(root/'results'/'P7.json','w'),indent=1)
    print('P7 prep',round(global_s,1),'ttfe',round(summary['ttfe_s'],1),'makespan',round(summary['makespan_s'],1),'FULL',round(summary['full_cost_s'],1),'valid',summary['valid'],flush=True)
if __name__=='__main__': main()
