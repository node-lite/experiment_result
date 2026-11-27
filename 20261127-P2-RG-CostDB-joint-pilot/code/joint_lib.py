from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,'/mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined_reuse')
import view_lib as V
import rg_lib as L
sys.path.insert(0,'/mnt/Data/xingkun/node-lite/rg_cdb/code')
import task_runner as T
BASE=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); ROOT=BASE/'runs'
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
LOCK=Path('/mnt/Data/xingkun/node-lite/ctdp_only/ctdp-out')
def tasks(): return V.tasks()
def profiles(): return V.profiles()
def task_profile(t): return t['profile']
def object_keys(profile):
    out=[]
    for root in profile['roots']:
        d=V.SOURCE/profile['safe_profile_id']/root['dependency_root']
        pj=hashlib.sha256((d/'package.json').read_bytes()).hexdigest() if (d/'package.json').exists() else ''
        lk=''
        for fn in root.get('lockfiles',[]):
            f=d/fn
            if f.exists(): lk=hashlib.sha256(f.read_bytes()).hexdigest(); break
        raw='|'.join([profile['package_manager'],str(profile.get('package_manager_version')),profile['node_version'],root['dependency_root'],pj,lk,';'.join(root.get('install_commands',[]))])
        out.append({'root':root['dependency_root'],'key':hashlib.sha256(raw.encode()).hexdigest()[:16],'package_json_sha':pj,'lock_sha':lk})
    return out
def prepare(profile, root:Path):
    cache=root/'cache'/'native'; views=root/'views'; cache.mkdir(parents=True,exist_ok=True); views.mkdir(parents=True,exist_ok=True)
    t=time.perf_counter(); manifest,meta=V.prepare(profile,'joint',None,L.make_bin(),cache,views,canon_out=LOCK); ms=(time.perf_counter()-t)*1000
    view=(views/meta['key']) if manifest is not None else None
    return view,{'ms':ms,'key':meta.get('key'),'ok':meta.get('ok'),'bytes':meta.get('view_bytes')}
def execute(task, view, root:Path, idx:int, t0:int):
    prof=task['profile']; ws=root/'work'/f'{idx:02d}-{prof["safe_profile_id"]}'; ws.parent.mkdir(parents=True,exist_ok=True)
    if ws.exists(): shutil.rmtree(ws)
    shutil.copytree(V.SOURCE/prof['safe_profile_id'],ws)
    attach,_=V.attach(prof,ws,view) if view else (0,0)
    ap=T.apply_patch(ws,task['patch']); ready=ap.returncode==0
    test=0; valid=False; fails=[]; rc=None; ex=None
    if ready:
        ex=time.monotonic_ns()-t0
        test,rc,fails,passes,stderr=T.run_tests(prof,task,ws)
        valid=set(task['reference_failures'])==set(fails)
    shutil.rmtree(ws,ignore_errors=True)
    return {'run_id':'','task_id':task['instance_id'],'profile_id':prof['profile_id'],'index':idx,
            'view_hit':False,'attach_ms':attach,'test_ms':test,'valid':valid,'ready':ready,'rc':rc,
            'failures':fails[:20],'exec_start_ns':ex,'finished_ns':time.monotonic_ns()-t0}
