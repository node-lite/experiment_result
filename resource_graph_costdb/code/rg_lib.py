from __future__ import annotations
import json, os, shutil, subprocess, sys, time
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
NODE_LITE=Path('/mnt/Data/xingkun/node-lite')
CTDP=NODE_LITE/'CTDP'
sys.path.insert(0,str(CTDP/'src'))
CDP=NODE_LITE/'ctdp_only'
SOURCES=CDP/'sources'
TOOLS=CDP/'tools'/'pm'
NODE_BINS={'18':NODE_LITE/'pilot'/'toolchain'/'node-v18.20.8-linux-x64'/'bin',
 '20':NODE_LITE/'pilot'/'toolchain'/'node-v20.19.5-linux-x64'/'bin',
 '22':Path('/home/xingkun/.local/bin')}
PM_PREFIX={('pnpm',None,'9.15.0'):TOOLS/'pnpm',('yarn','classic','1.22.22'):TOOLS/'yarn-classic',
 ('yarn','berry','3.2.3'):TOOLS/'yarn-berry-3',('yarn','berry','4.10.3'):TOOLS/'yarn-berry-4',
 ('bun',None,'1.3.7'):TOOLS/'bun-1.3',('bun',None,'1.2.18'):TOOLS/'bun-1.2'}

def load_profiles():
    return [json.loads(l) for l in open(BASE/'profile_manifest.jsonl')]

def node_bin(p):
    return NODE_BINS.get(str(p.get('node_version')) or '20',NODE_BINS['20'])

def pm_key(root):
    return (root['package_manager'],root.get('package_manager_variant'),root.get('package_manager_version'))

def make_bin():
    b=BASE/'bin'; b.mkdir(exist_ok=True)
    for (pm,var,ver),prefix in PM_PREFIX.items():
        target=prefix/'node_modules'/'.bin'/pm
        if target.exists():
            w=b/f"{pm}-{var or 'default'}-{ver}"; w.write_text(f'#!/bin/sh\nexec "{target}" "$@"\n'); w.chmod(0o755)
    return b

def pmbin(root,bin_dir):
    name=f"{root['package_manager']}-{root.get('package_manager_variant') or 'default'}-{root.get('package_manager_version')}"
    d=BASE/'pmbin'/name; d.mkdir(parents=True,exist_ok=True)
    link=d/root['package_manager']
    if link.exists() or link.is_symlink(): link.unlink()
    target=bin_dir/name
    if target.exists(): link.symlink_to(target)
    return d

class Registry:
    def __init__(self,out:Path):
        from nodelite_deps.registry import LocalArtifactRegistry, load_prefetched_artifacts
        from nodelite_deps.validation import _artifact_maps,_rewrite_package_json,_rewrite_json_lock,_rewrite_text_lock
        self.out=out; self.artifacts=load_prefetched_artifacts(out)
        self.registry=LocalArtifactRegistry(out,self.artifacts)
        self.by_source,self.by_package=_artifact_maps(self.artifacts)
        self._pj=_rewrite_package_json; self._jl=_rewrite_json_lock; self._tl=_rewrite_text_lock
        self.warm=json.load(open(out/'warm-cache.json')) if (out/'warm-cache.json').exists() else {'managers':[]}
        self.resolution={}
        if (out/'resolution.json').exists():
            for r in json.load(open(out/'resolution.json')).get('profiles',[]):
                self.resolution[(r.get('profile_id'),r.get('dependency_root'))]=r
    @property
    def url(self): return self.registry.base_url
    def cache_root(self,root):
        pm,var,ver=pm_key(root)
        for m in self.warm.get('managers',[]):
            if m.get('manager')==pm and m.get('variant')==var and (not ver or m.get('version')==ver) and m.get('cache_root'):
                return Path(m['cache_root'])
        d=f"yarn-{var}" if pm=='yarn' and var else pm
        return self.out/'native-cache'/d/(ver or 'unknown')
    def rewrite(self,ws):
        for p in ws.rglob('package.json'):
            if 'node_modules' in p.parts or '.git' in p.parts: continue
            self._pj(p,self.registry,self.by_source,self.by_package)
        for name,kind in (('package-lock.json','json'),('npm-shrinkwrap.json','json'),('pnpm-lock.yaml','text'),('yarn.lock','text'),('bun.lock','text')):
            for p in ws.rglob(name):
                if 'node_modules' in p.parts or '.git' in p.parts: continue
                (self._jl if kind=='json' else self._tl)(p,self.registry,self.by_source,self.by_package)
    def close(self): self.registry.close()

def env_for(profile,root,registry:Registry,cache:Path,bin_dir:Path):
    env=dict(os.environ); nb=node_bin(profile); pb=pmbin(root,bin_dir)
    env['PATH']=f"{nb}:{pb}:{env.get('PATH','')}"
    env.update({'npm_config_cache':str(cache),'npm_config_registry':registry.url,'npm_config_userconfig':'/dev/null',
        'npm_config_fund':'false','npm_config_audit':'false','npm_config_offline':'false','npm_config_prefer_offline':'false',
        'PNPM_CONFIG_OFFLINE':'false','YARN_CACHE_FOLDER':str(cache),'YARN_ENABLE_GLOBAL_CACHE':'false',
        'BUN_INSTALL_CACHE_DIR':str(cache),'CI':'1','NO_COLOR':'1','TERM':'dumb','GIT_TERMINAL_PROMPT':'0',
        'NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost'})
    return env

def run(cmd,cwd,env,timeout=1800):
    return subprocess.run(['sh','-lc',cmd],cwd=str(cwd),env=env,capture_output=True,text=True,timeout=timeout)

def du(p): 
    if not p.exists(): return 0
    out=subprocess.run(['du','-sb',str(p)],capture_output=True,text=True).stdout.strip()
    return int(out.split()[0]) if out else 0
