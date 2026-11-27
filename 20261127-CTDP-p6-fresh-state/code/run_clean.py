from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path
import view_lib as V
import rg_lib as L
import run_reuse as R

BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean'); BASE.mkdir(exist_ok=True)
CTDP=Path('/mnt/Data/xingkun/node-lite/CTDP')
IDS=Path('/mnt/Data/xingkun/node-lite/ctdp_p6_prep8_ids.txt')
LOCK_FIXTURE=L.CDP/'ctdp-out'  # metadata only: resolution.json + project lockfiles; never packages

def net():
    rx=tx=0
    for line in open('/proc/net/dev'):
        if ':' not in line: continue
        iface,rest=line.split(':',1)
        if iface.strip()=='lo': continue
        parts=rest.split(); rx+=int(parts[0]); tx+=int(parts[8])
    return rx,tx

def prep_env(root):
    env=dict(os.environ)
    home=root/'home'; cache=root/'pm-cache'
    for d in (home,home/'xdg-cache',home/'xdg-data',cache,cache/'npm',cache/'yarn',cache/'pnpm',cache/'bun'):
        d.mkdir(parents=True,exist_ok=True)
    env.update({'HOME':str(home),'XDG_CACHE_HOME':str(home/'xdg-cache'),'XDG_DATA_HOME':str(home/'xdg-data'),
        'PYTHONPATH':'/home/xingkun/.local/lib/python3.12/site-packages'+(':'+env['PYTHONPATH'] if env.get('PYTHONPATH') else ''),
        'npm_config_cache':str(cache/'npm'),'YARN_CACHE_FOLDER':str(cache/'yarn'),'YARN_ENABLE_GLOBAL_CACHE':'false',
        'BUN_INSTALL_CACHE_DIR':str(cache/'bun'),'PNPM_HOME':str(cache/'pnpm'),'npm_config_userconfig':'/dev/null',
        'CI':'1','NO_COLOR':'1','TERM':'dumb'})
    return env

def run_ctdp_prep(root):
    out=root/'ctdp-out'; out.mkdir(parents=True,exist_ok=True)
    log=root/'prep_logs'; log.mkdir(exist_ok=True)
    env=prep_env(root); stages=[]
    cmds=[('discover',['discover','--ids',str(IDS)]),('resolve',['resolve']),('normalize',['normalize']),
          ('aggregate',['aggregate']),('prefetch',['prefetch','--jobs','8']),('warm-cache',['warm-cache']),('validate',['validate'])]
    for name,args in cmds:
        rx0,tx0=net(); t0=time.perf_counter()
        p=subprocess.run([str(CTDP/'nodelite-deps'),*args,'--out',str(out)],env=env,cwd=str(CTDP),
                         stdout=open(log/f'{name}.stdout.log','w'),stderr=open(log/f'{name}.stderr.log','w'))
        ms=(time.perf_counter()-t0)*1000; rx1,tx1=net()
        stages.append({'stage':name,'rc':p.returncode,'wall_ms':ms,'rx_bytes':rx1-rx0,'tx_bytes':tx1-tx0})
        print(name,'rc',p.returncode,'wall',round(ms/1000,1),flush=True)
        if p.returncode!=0: return None,stages
    (root/'prep_stages.jsonl').write_text(''.join(json.dumps(s)+'\n' for s in stages))
    return out,stages

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--methods',default='P0-R,P2-R,P3-R,P6'); ap.add_argument('--tasks',type=int,default=0)
    a=ap.parse_args(); tasks=V.tasks(a.tasks)
    specs={'P0-R':('native','demand'),'P2-R':('native','pipeline'),'P3-R':('ctdp','eager'),'P6':('ctdp','pipeline')}
    out=[]
    for m in a.methods.split(','):
        provider,policy=specs[m]; root=BASE/m
        if root.exists(): shutil.rmtree(root)
        root.mkdir(parents=True)
        prep_s=0.0; stages=[]; outdir=None; reg=None
        print('===',m,provider,policy,'fresh state',flush=True)
        if provider=='ctdp':
            outdir,stages=run_ctdp_prep(root)
            if outdir is None: raise SystemExit(f'{m} CTDP prep failed')
            prep_s=sum(s['wall_ms'] for s in stages)/1000
        canon=outdir if provider=='ctdp' else LOCK_FIXTURE
        if provider=='ctdp': reg=L.Registry(outdir)
        try:
            summary=R.run_method(m,provider,policy,tasks,20261126,root=root,registry_obj=reg,canon_out=canon)
        finally:
            if reg is not None: reg.close()
        summary['prep_s']=prep_s; summary['full_cost_s']=prep_s+summary['full_s']
        summary['prep_stages']=stages
        summary['fresh_state']={'ctdp_out':str(outdir) if outdir else None,'native_cache':str(root/'cache'),
                                'views':str(root/'views'),'home':str(root/'home'),'external_packages_reused':False}
        json.dump(summary,open(root/'results'/f'{m}.json','w'),indent=1)
        out.append({k:v for k,v in summary.items() if k not in ('records','events','prep_stages')})
        print(m,'prep',round(prep_s,1),'online',round(summary['makespan_s'],1),'FULL',round(summary['full_cost_s'],1),'valid',summary['valid'],flush=True)
    json.dump(out,open(BASE/'all_methods.json','w'),indent=1)
    print('DONE')
if __name__=='__main__': main()
