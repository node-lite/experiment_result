import hashlib, json, shutil, subprocess, time
from pathlib import Path
import rg_lib as L
BASE=L.BASE; OUT=BASE/'views'; BUILD=BASE/'work'/'viewbuild2'
OUT.mkdir(exist_ok=True); BUILD.mkdir(parents=True,exist_ok=True)
bin_dir=L.make_bin(); profiles=L.load_profiles()
regs={}
def registry(name):
    if name not in regs:
        out=BASE/'ctdp-async-out' if name=='async' else L.CDP/'ctdp-out'
        regs[name]=L.Registry(out)
    return regs[name]
def snap(root):
    out={}
    for f in root.rglob('*'):
        if not f.is_file(): continue
        if any(x in f.parts for x in ('node_modules','.git')): continue
        try: out[str(f.relative_to(root))]=hashlib.sha256(f.read_bytes()).hexdigest()
        except Exception: pass
    return out
records=[]
for p in profiles:
    safe=p['safe_profile_id']; reg=registry(p['ctdp_out'])
    ws=BUILD/safe
    if ws.exists(): shutil.rmtree(ws)
    shutil.copytree(L.SOURCES/safe,ws)
    before=snap(ws)
    for root in p['roots']:
        rec=reg.resolution.get((p['profile_id'],root['dependency_root']),{})
        if not rec.get('source_lockfile') and rec.get('resolved_lockfile'):
            src=reg.out/'projects'/safe/rec['resolved_lockfile']
            if src.exists():
                target=ws if root['dependency_root']=='.' else ws/root['dependency_root']
                target.mkdir(parents=True,exist_ok=True); shutil.copy(src,target/Path(rec['resolved_lockfile']).name)
    reg.rewrite(ws)
    if any((not reg.resolution.get((p['profile_id'],r['dependency_root']),{}).get('source_lockfile')) for r in p['roots']):
        for r in p['roots']:
            d=ws if r['dependency_root']=='.' else ws/r['dependency_root']
            d.mkdir(parents=True,exist_ok=True)
            with open(d/'.npmrc','a') as f: f.write("\npackage-lock=true\n")
    t0=time.perf_counter(); ok=True; cmds=[]
    for root in p['roots']:
        cache=reg.cache_root(root); cache.mkdir(parents=True,exist_ok=True)
        env=L.env_for(p,root,reg,cache,bin_dir)
        for cmd in root['install_commands']:
            try: proc=L.run(cmd,ws,env,timeout=1800); rc=proc.returncode
            except Exception: rc=124
            cmds.append({'root':root['dependency_root'],'command':cmd,'rc':rc})
            if rc!=0: ok=False; break
        if not ok: break
    install_ms=(time.perf_counter()-t0)*1000
    if ok:
        for root in p['roots']:
            r=root['dependency_root']; rd=ws if r=='.' else ws/r
            nm=rd/'node_modules'
            if nm.exists():
                dst=OUT/safe/('node_modules' if r=='.' else Path(r)/'node_modules')
                if dst.exists(): shutil.rmtree(dst)
                dst.parent.mkdir(parents=True,exist_ok=True)
                subprocess.run(['cp','-al',str(nm),str(dst)],check=True)
        after=snap(ws)
        overlay=OUT/safe/'overlay'
        if overlay.exists(): shutil.rmtree(overlay)
        changed=[k for k,v in after.items() if before.get(k)!=v]
        for rel in changed:
            src=ws/rel; dst=overlay/rel; dst.parent.mkdir(parents=True,exist_ok=True)
            try: shutil.copy2(src,dst)
            except Exception: pass
        records.append({'profile_id':p['profile_id'],'safe_profile_id':safe,'ok':True,'install_ms':install_ms,
                        'commands':cmds,'overlay_files':len(changed),'view_bytes':L.du(OUT/safe)})
    else:
        records.append({'profile_id':p['profile_id'],'safe_profile_id':safe,'ok':False,'install_ms':install_ms,'commands':cmds})
    print(json.dumps(records[-1]),flush=True)
    shutil.rmtree(ws,ignore_errors=True)
json.dump(records,open(BASE/'state'/'view_prep.json','w'),indent=1)
for r in regs.values(): r.close()
print('DONE')
