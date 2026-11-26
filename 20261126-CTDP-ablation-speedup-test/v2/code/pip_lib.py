from __future__ import annotations
import json, os, shutil, subprocess, sys, time
from pathlib import Path
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
sys.path.insert(0,str(RG/'code'))
import rg_lib as L
BASE=Path('/mnt/Data/xingkun/node-lite/pip_work'); BASE.mkdir(exist_ok=True)
SOURCES=L.SOURCES; VIEWS=RG/'views'

def profiles(): return {p['profile_id']:p for p in map(json.loads,open(RG/'profile_manifest.jsonl'))}

def tasks():
    sel=json.load(open(RG/'state'/'selected_tasks.json')); pre=json.load(open(RG/'state'/'precheck.json')); order=json.load(open(RG/'state'/'task_order.json')); profs=profiles()
    out=[]
    for x in order:
        pid=x['profile_id']; p=profs[pid]; ent=None; ref=None
        for i,t in enumerate(sel[pid]):
            if t['instance_id']==x['instance_id']: ent=t; ref=pre.get(f"{pid}|{i}"); break
        out.append({'instance_id':x['instance_id'],'profile':p,'files':x['files'],'patch':ent['patch'],
                    'reference_failures':(ref or {}).get('fails_all',[])})
    return out

def cache_dir(run, profile):
    d=BASE/'cache'/run/profile['safe_profile_id']; d.mkdir(parents=True,exist_ok=True); return d

def env(profile, root, cache, registry=None):
    e=dict(os.environ); nb=L.node_bin(profile); pb=L.pmbin(root,L.make_bin())
    e['PATH']=f"{nb}:{pb}:{e.get('PATH','')}"
    e.update({'npm_config_cache':str(cache),'YARN_CACHE_FOLDER':str(cache),'YARN_ENABLE_GLOBAL_CACHE':'false',
              'BUN_INSTALL_CACHE_DIR':str(cache),'npm_config_userconfig':'/dev/null','CI':'1','NO_COLOR':'1','TERM':'dumb',
              'NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost'})
    if registry:
        e['npm_config_registry']=registry.url
    else:
        e['npm_config_registry']='https://registry.npmjs.org'
    return e

def install(profile, ws, cache_root, registry, bin_dir):
    # Always use the same canonical lock for profiles without a source lock (e.g. websockets/ws),
    # otherwise the repo's `.npmrc package-lock=false` silently installs only top-level deps.
    canon_out = L.CDP / "ctdp-out"
    try:
        res = { (r.get("profile_id"), r.get("dependency_root")): r
                for r in json.load(open(canon_out / "resolution.json")).get("profiles", []) }
    except Exception:
        res = {}
    for root in profile['roots']:
        rec = res.get((profile['profile_id'], root['dependency_root']), {})
        if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
            src = canon_out / 'projects' / profile['safe_profile_id'] / rec['resolved_lockfile']
            if src.exists():
                target = ws if root['dependency_root'] == '.' else ws / root['dependency_root']
                target.mkdir(parents=True, exist_ok=True)
                shutil.copy(src, target / Path(rec['resolved_lockfile']).name)
                with open(target / '.npmrc', 'a') as fh:
                    fh.write('\npackage-lock=true\n')
    if registry:
        for root in profile['roots']:
            rec=registry.resolution.get((profile['profile_id'],root['dependency_root']),{})
            if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
                src=registry.out/'projects'/profile['safe_profile_id']/rec['resolved_lockfile']
                if src.exists():
                    target=ws if root['dependency_root']=='.' else ws/root['dependency_root']
                    target.mkdir(parents=True,exist_ok=True); shutil.copy(src,target/Path(rec['resolved_lockfile']).name)
                    with open(target/'.npmrc','a') as f: f.write('\npackage-lock=true\n')
        registry.rewrite(ws)
    out=[]
    for root in profile['roots']:
        cache=cache_root/'native'/root['package_manager']; cache.mkdir(parents=True,exist_ok=True)
        e=env(profile,root,cache,registry)
        if root['package_manager']=='pnpm':
            with open((ws if root['dependency_root']=='.' else ws/root['dependency_root'])/'.npmrc','a') as f:
                f.write(f"\nstore-dir={cache}\n")
        for cmd in root['install_commands']:
            t0=time.perf_counter()
            try: p=L.run(cmd,ws,e,timeout=1800); rc=p.returncode
            except Exception: rc=124
            out.append({'root':root['dependency_root'],'command':cmd,'rc':rc,'ms':(time.perf_counter()-t0)*1000})
            if rc!=0: return False,out
    return True,out

def prewarm(profile, cache_root, registry, bin_dir, run_id):
    ws=BASE/'work'/run_id/'prewarm'/profile['safe_profile_id']
    if ws.exists(): shutil.rmtree(ws)
    shutil.copytree(SOURCES/profile['safe_profile_id'],ws)
    ok,cmds=install(profile,ws,cache_root,registry,bin_dir)
    shutil.rmtree(ws,ignore_errors=True)
    return ok,cmds
