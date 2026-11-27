from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
PIPE=Path('/mnt/Data/xingkun/node-lite/CTDP/experiments/ctdp_pipelined')
sys.path.insert(0,str(PIPE))
import pip_lib as P
import rg_lib as L
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_work'); BASE.mkdir(exist_ok=True)
RG=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
SOURCE=P.SOURCES

def profiles(): return {p['profile_id']:p for p in map(json.loads,open(RG/'profile_manifest.jsonl'))}
def tasks(limit=0):
    t=P.tasks()
    return t[:limit] if limit else t

def view_key(profile):
    raw=f"{profile['profile_id']}|{profile['commit']}|{profile['node_version']}|{profile['package_manager']}|{profile.get('package_manager_version')}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def snap(root:Path):
    out={}
    for f in root.rglob('*'):
        if not f.is_file(): continue
        if any(x in f.parts for x in ('node_modules','.git')): continue
        try: out[str(f.relative_to(root))]=hashlib.sha256(f.read_bytes()).hexdigest()
        except Exception: pass
    return out

EXCLUDE={'package-lock.json','pnpm-lock.yaml','yarn.lock','bun.lock','.npmrc','.yarnrc','.yarnrc.yml','package.json'}
def root_name(r): return 'root' if r=='.' else r.replace('/','__')

def prepare(profile, run_id, registry, bin_dir, cache_root, views_root, canon_out=None):
    key=view_key(profile)
    view=views_root/key
    build=BASE/'work'/run_id/'viewbuild'/profile['safe_profile_id']
    if build.exists(): shutil.rmtree(build)
    shutil.copytree(SOURCE/profile['safe_profile_id'],build)
    before=snap(build)
    t0=time.perf_counter()
    ok,cmds=P.install(profile,build,cache_root,registry,bin_dir,canon_out=canon_out)
    install_ms=(time.perf_counter()-t0)*1000
    if not ok:
        shutil.rmtree(build,ignore_errors=True)
        return None,{'ok':False,'install_ms':install_ms,'commands':cmds,'key':key}
    if view.exists(): shutil.rmtree(view)
    (view/'roots').mkdir(parents=True,exist_ok=True)
    roots=[]
    for root in profile['roots']:
        r=root['dependency_root']; rd=build if r=='.' else build/r
        nm=rd/'node_modules'
        if nm.exists():
            dst=view/'roots'/root_name(r)/'node_modules'; dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-al',str(nm),str(dst)],check=True)
            roots.append({'root':r,'node_modules_bytes':P.L.du(nm)})
        else:
            roots.append({'root':r,'node_modules_bytes':0})
    after=snap(build); changed=sorted(k for k,v in after.items() if before.get(k)!=v)
    overlay=[]
    for rel in changed:
        if Path(rel).name in EXCLUDE: continue
        src=build/rel
        if not src.is_file(): continue
        dst=view/'overlay'/rel; dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
        overlay.append({'path':rel,'sha256':after[rel],'bytes':src.stat().st_size})
    manifest={'schema_version':1,'view_key':key,'profile_id':profile['profile_id'],
        'safe_profile_id':profile['safe_profile_id'],'commit':profile['commit'],
        'node_version':profile['node_version'],'package_manager':profile['package_manager'],
        'package_manager_version':profile.get('package_manager_version'),
        'install_commands':[c for root in profile['roots'] for c in root['install_commands']],
        'install_ms':install_ms,'roots':roots,'overlay':overlay,'total_bytes':P.L.du(view)}
    (view/'manifest.json').write_text(json.dumps(manifest,indent=1))
    shutil.rmtree(build,ignore_errors=True)
    return manifest,{'ok':True,'install_ms':install_ms,'commands':cmds,'key':key,'view_bytes':manifest['total_bytes']}

def attach(profile, ws, view:Path):
    t0=time.perf_counter(); files=0
    for root in profile['roots']:
        r=root['dependency_root']; src=view/'roots'/root_name(r)/'node_modules'
        dst=(ws/'node_modules') if r=='.' else (ws/r/'node_modules')
        dst.parent.mkdir(parents=True,exist_ok=True)
        if src.exists() and not dst.exists():
            subprocess.run(['cp','-al',str(src),str(dst)],check=True)
            files+=1
    ov=view/'overlay'
    if ov.exists():
        for f in ov.rglob('*'):
            if not f.is_file(): continue
            dst=ws/f.relative_to(ov); dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,dst); files+=1
    return (time.perf_counter()-t0)*1000, files
