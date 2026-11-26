from __future__ import annotations
import json, os, random, shutil, subprocess, time
from pathlib import Path
import rg_lib as L

BASE=L.BASE; WORK=BASE/'work'; VIEWS=BASE/'views'; SOURCES=L.SOURCES
B2=L.CDP/'caches'/'B2'

class Cache:
    def __init__(self, root: Path, capacity: int):
        self.root=root; self.capacity=capacity; self._lru=[]; self.events=[]
        self.root.mkdir(parents=True,exist_ok=True)
    def entry(self,key): return self.root/key
    def hit(self,key):
        if key in self._lru:
            self._lru.remove(key); self._lru.append(key); return True
        return False
    def touch(self,key):
        if key in self._lru: self._lru.remove(key)
        self._lru.append(key)
        while len(self._lru)>self.capacity:
            old=self._lru.pop(0); shutil.rmtree(self.entry(old),ignore_errors=True)
            self.events.append({'event':'evict','key':old})

def key_for(profile, mode):
    if mode=='rg1': return profile['safe_profile_id']
    lock=profile.get('lock_hash') or profile.get('package_manager_version','') or ''
    return f"{profile['package_manager']}-{profile['node_version']}-{profile['safe_profile_id']}"

def env_base(profile):
    e=dict(os.environ); nb=L.node_bin(profile)
    e['PATH']=f"{nb}:{e.get('PATH','')}"; e['CI']='1'; e['NO_COLOR']='1'; e['TERM']='dumb'
    return e

def copy_source(profile, ws):
    shutil.copytree(SOURCES/profile['safe_profile_id'],ws)

def apply_patch(ws, patch):
    p=ws.parent/f"{ws.name}.patch"; p.write_text(patch)
    return subprocess.run(['git','apply','--whitespace=nowarn',str(p)],cwd=ws,capture_output=True,text=True)

def rewrite_all(ws, reg):
    reg.rewrite(ws)

def install(profile, ws, registry, bin_dir):
    for root in profile['roots']:
        rec=registry.resolution.get((profile['profile_id'],root['dependency_root']),{})
        if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
            src=registry.out/'projects'/profile['safe_profile_id']/rec['resolved_lockfile']
            if src.exists():
                target=ws if root['dependency_root']=='.' else ws/root['dependency_root']
                target.mkdir(parents=True,exist_ok=True); shutil.copy(src,target/Path(rec['resolved_lockfile']).name)
    registry.rewrite(ws)
    if any((not registry.resolution.get((profile['profile_id'],r['dependency_root']),{}).get('source_lockfile')) for r in profile['roots']):
        for r in profile['roots']:
            d=ws if r['dependency_root']=='.' else ws/r['dependency_root']
            d.mkdir(parents=True,exist_ok=True)
            with open(d/'.npmrc','a') as f: f.write("\npackage-lock=true\n")
    out=[]
    for root in profile['roots']:
        cache=registry.cache_root(root); cache.mkdir(parents=True,exist_ok=True)
        env=L.env_for(profile,root,registry,cache,bin_dir)
        for cmd in root['install_commands']:
            t0=time.perf_counter()
            try: proc=L.run(cmd,ws,env,timeout=1800); rc=proc.returncode
            except Exception: rc=124
            out.append({'root':root['dependency_root'],'command':cmd,'rc':rc,'ms':(time.perf_counter()-t0)*1000})
            if rc!=0: return False,out
    return True,out

def install_native(profile, ws, bin_dir, registry):
    for root in profile['roots']:
        rec=registry.resolution.get((profile['profile_id'],root['dependency_root']),{})
        if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
            src=registry.out/'projects'/profile['safe_profile_id']/rec['resolved_lockfile']
            if src.exists():
                target=ws if root['dependency_root']=='.' else ws/root['dependency_root']
                target.mkdir(parents=True,exist_ok=True); shutil.copy(src,target/Path(rec['resolved_lockfile']).name)
                with open(target/'.npmrc','a') as f: f.write("\npackage-lock=true\n")
    out=[]
    for root in profile['roots']:
        pm=root['package_manager']; var=root.get('package_manager_variant'); ver=root.get('package_manager_version')
        cache=B2/f"{pm}-{var or 'default'}-{ver or 'default'}"
        cache.mkdir(parents=True,exist_ok=True)
        env=env_base(profile)
        pb=L.pmbin(root,bin_dir)
        env['PATH']=f"{L.node_bin(profile)}:{pb}:{env.get('PATH','')}"
        env.update({'npm_config_cache':str(cache),'YARN_CACHE_FOLDER':str(cache),'YARN_ENABLE_GLOBAL_CACHE':'false',
                    'BUN_INSTALL_CACHE_DIR':str(cache),'npm_config_registry':'https://registry.npmjs.org'})
        if pm=='pnpm':
            with open((ws if root['dependency_root']=='.' else ws/root['dependency_root'])/'.npmrc','a') as f:
                f.write(f"\nstore-dir={cache}\n")
        for cmd in root['install_commands']:
            t0=time.perf_counter()
            try: proc=L.run(cmd,ws,env,timeout=1800); rc=proc.returncode
            except Exception: rc=124
            out.append({'root':root['dependency_root'],'command':cmd,'rc':rc,'ms':(time.perf_counter()-t0)*1000})
            if rc!=0: return False,out
    return True,out

def store_cache(profile, ws, dest:Path):
    for root in profile['roots']:
        r=root['dependency_root']; rd=ws if r=='.' else ws/r
        nm=rd/'node_modules'
        if nm.exists():
            dst=dest/('node_modules' if r=='.' else Path(r)/'node_modules')
            dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists(): shutil.rmtree(dst)
            subprocess.run(['cp','-al',str(nm),str(dst)],check=True)
    overlay_src=VIEWS/profile['safe_profile_id']/'overlay'
    if overlay_src.exists():
        for f in overlay_src.rglob('*'):
            if not f.is_file(): continue
            rel=f.relative_to(overlay_src); src=ws/rel
            if src.exists():
                dst=dest/'overlay'/rel; dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(src,dst)

def attach(profile, ws, src:Path):
    for root in profile['roots']:
        r=root['dependency_root']
        s=src/('node_modules' if r=='.' else Path(r)/'node_modules')
        d=ws/('node_modules' if r=='.' else Path(r)/'node_modules')
        d.parent.mkdir(parents=True,exist_ok=True)
        if s.exists() and not d.exists(): subprocess.run(['cp','-al',str(s),str(d)],check=True)
    ov=src/'overlay'
    if ov.exists():
        for f in ov.rglob('*'):
            if not f.is_file(): continue
            d=ws/f.relative_to(ov); d.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,d)

def run_tests(profile, task, ws):
    files=task['files']; t0=time.perf_counter()
    if profile['test_runner']=='mocha':
        mocha=ws/'node_modules/.bin/mocha'; fb=ws/'node_modules/mocha/bin/mocha.js'
        cmd=([str(mocha)] if mocha.exists() else ([str(L.node_bin(profile)/'node'),str(fb)] if fb.exists() else [str(L.node_bin(profile)/'node'),'node_modules/mocha/bin/mocha']))+[*files,'--reporter','json','--timeout','30000','--exit']
        proc=subprocess.run(cmd,cwd=ws,env=env_base(profile),capture_output=True,text=True,timeout=300)
        try: data=json.loads(proc.stdout[proc.stdout.index('{'):])
        except Exception: data={}
        fails=[t.get('fullTitle','') for t in data.get('failures',[])]; passes=len(data.get('passes',[]))
    else:
        res=ws.parent/f"{ws.name}.jest.json"
        jest=ws/'node_modules/.bin/jest'
        cmd=([str(jest)] if jest.exists() else [str(L.node_bin(profile)/'node'),'node_modules/jest/bin/jest.js'])+[*files,'--json',f"--outputFile={res}",'--ci','--runInBand','--silent']
        proc=subprocess.run(cmd,cwd=ws,env=env_base(profile),capture_output=True,text=True,timeout=300)
        fails=[]; passes=0
        if res.exists():
            data=json.load(open(res))
            for tr in data.get('testResults',[]):
                for a in tr.get('assertionResults',[]):
                    if a.get('status')=='failed': fails.append(a.get('fullName') or a.get('title'))
                    elif a.get('status')=='passed': passes+=1
    return (time.perf_counter()-t0)*1000, proc.returncode, fails, passes, proc.stderr[-300:]

def run_task(run_id, profile, task, mode, registry, bin_dir, cache:Cache|None, log_dir:Path, idx:int):
    ws=WORK/run_id/'ws'/f"{idx:02d}-{profile['safe_profile_id']}"; ws.parent.mkdir(parents=True,exist_ok=True)
    if ws.exists(): shutil.rmtree(ws)
    t_start=time.perf_counter(); copy_source(profile,ws)
    hit=False; key=None; install_ok=True; cmds=[]
    if mode in ('rg1','rg2'):
        key=key_for(profile,mode)
        if cache and cache.hit(key):
            attach(profile,ws,cache.entry(key)); hit=True
        else:
            install_ok,cmds=install(profile,ws,registry,bin_dir)
            if install_ok and cache: store_cache(profile,ws,cache.entry(key)); cache.touch(key)
    elif mode=='native_fresh':
        install_ok,cmds=install_native(profile,ws,bin_dir,registry)
    else:
        install_ok,cmds=install(profile,ws,registry,bin_dir)
    env_ms=(time.perf_counter()-t_start)*1000
    ap=apply_patch(ws,task['patch']); patch_ok=ap.returncode==0
    ready=install_ok and patch_ok
    test_ms=0; rc=None; fails=[]; passes=0; stderr=''
    if ready:
        test_ms,rc,fails,passes,stderr=run_tests(profile,task,ws)
    ref=set(task.get('reference_failures',[]))
    valid=ready and ref==set(fails)
    cleanup0=time.perf_counter(); shutil.rmtree(ws,ignore_errors=True); cleanup_ms=(time.perf_counter()-cleanup0)*1000
    rec={'run_id':run_id,'task_id':task['instance_id'],'profile_id':profile['profile_id'],
         'mode':mode,'index':idx,'cache_key':key,'cache_hit':hit,'install_ok':install_ok,'patch_ok':patch_ok,
         'ready':ready,'valid':valid,'env_ms':env_ms,'patch_ms':0,'test_ms':test_ms,'cleanup_ms':cleanup_ms,
         'task_ms':env_ms+test_ms+cleanup_ms,'rc':rc,'passes':passes,'failures':fails,'stderr':stderr,
         'commands':cmds,'log':str(log_dir)}
    return rec

def choose(policy,pending,current,seed,pairs,shared=None):
    rng=random.Random(f"{seed}:{len(pending)}:{current}")
    if policy=='fifo': return pending[0]
    if policy=='random': return rng.choice(pending)
    if policy=='same_profile':
        same=[t for t in pending if t['profile']['profile_id']==current]
        return same[0] if same else pending[0]
    if policy=='similarity':
        shared=shared or {}
        return max(pending,key=lambda t:(shared.get((current,t['profile']['profile_id']),0),-pending.index(t)))
    if policy=='costdb':
        def cost(t):
            if t['profile']['profile_id']==current: return 0.0
            return pairs.get((current,t['profile']['profile_id']),1e9)
        return min(pending,key=lambda t:(cost(t),pending.index(t)))
    return pending[0]
