import json, shutil, time
from pathlib import Path
import rg_lib as L
BASE=L.BASE; OUT=BASE/'views'; BUILD=BASE/'work'/'viewbuild'
OUT.mkdir(exist_ok=True); BUILD.mkdir(parents=True,exist_ok=True)
bin_dir=L.make_bin(); profiles=L.load_profiles()
# registries per ctdp out
regs={}
def registry(name):
    if name not in regs:
        out = BASE/'ctdp-async-out' if name=='async' else L.CDP/'ctdp-out'
        regs[name]=L.Registry(out)
    return regs[name]
records=[]
for p in profiles:
    if p['ctdp_out']=='async' and not (BASE/'ctdp-async-out'/'warm-cache.json').exists():
        print('SKIP async (prep not ready)',flush=True); continue
    safe=p['safe_profile_id']; reg=registry(p['ctdp_out'])
    ws=BUILD/safe
    if ws.exists(): shutil.rmtree(ws)
    ws.mkdir(parents=True)
    shutil.copytree(L.SOURCES/safe,ws,dirs_exist_ok=True)
    # canonical lock for missing source locks
    for root in p['roots']:
        rec=reg.resolution.get((p['profile_id'],root['dependency_root']),{})
        if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
            src=reg.out/'projects'/safe/rec['resolved_lockfile']
            if src.exists():
                target=ws if root['dependency_root']=='.' else ws/root['dependency_root']
                target.mkdir(parents=True,exist_ok=True); shutil.copy(src,target/Path(rec['resolved_lockfile']).name)
    reg.rewrite(ws)
    t0=time.perf_counter(); ok=True; cmds=[]
    for root in p['roots']:
        cache=reg.cache_root(root); cache.mkdir(parents=True,exist_ok=True)
        env=L.env_for(p,root,reg,cache,bin_dir)
        for cmd in root['install_commands']:
            try:
                proc=L.run(cmd,ws,env,timeout=1800); rc=proc.returncode
            except Exception as e:
                rc=124; proc=None
            cmds.append({'root':root['dependency_root'],'command':cmd,'rc':rc})
            if rc!=0: ok=False; break
        if not ok: break
    install_ms=(time.perf_counter()-t0)*1000
    if ok:
        for root in p['roots']:
            rd=ws if root['dependency_root']=='.' else ws/root['dependency_root']
            nm=rd/'node_modules'
            if nm.exists():
                dst=OUT/safe/root['dependency_root'].replace('/','__')/'node_modules'
                if dst.exists(): shutil.rmtree(dst)
                dst.parent.mkdir(parents=True,exist_ok=True)
                subprocess_cp=['cp','-al',str(nm),str(dst)]
                import subprocess; subprocess.run(subprocess_cp,check=True)
        # generated outputs (audiobookshelf client)
        for rel in ('client/.nuxt','client/.output','.nuxt','.output'):
            src=ws/rel
            if src.exists():
                dst=OUT/safe/rel.replace('/','__')
                if dst.exists(): shutil.rmtree(dst)
                import subprocess; subprocess.run(['cp','-al',str(src),str(dst)],check=True)
    rec={'profile_id':p['profile_id'],'safe_profile_id':safe,'ok':ok,'install_ms':install_ms,
         'commands':cmds,'view_bytes':L.du(OUT/safe)}
    records.append(rec); print(json.dumps(rec),flush=True)
    shutil.rmtree(ws,ignore_errors=True)
json.dump(records,open(BASE/'state'/'view_prep.json','w'),indent=1)
for r in regs.values(): r.close()
print('DONE',len(records))
