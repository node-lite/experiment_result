import json, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb'); SOURCES=Path('/mnt/Data/xingkun/node-lite/ctdp_only/sources'); VIEWS=BASE/'views'
profiles={p['profile_id']:p for p in map(json.loads,open(BASE/'profile_manifest.jsonl'))}
selected=json.load(open(BASE/'state'/'selected_tasks.json'))
NODE=Path('/mnt/Data/xingkun/node-lite/pilot/toolchain/node-v18.20.8-linux-x64/bin')

def env_for():
    e=dict(__import__('os').environ); e['PATH']=f"{NODE}:{e.get('PATH','')}"; e['CI']='1'; e['NO_COLOR']='1'; e['TERM']='dumb'
    return e

def attach(safe,ws,profile):
    for root in profile['roots']:
        r=root['dependency_root']
        src=(VIEWS/safe/'node_modules') if r=='.' else (VIEWS/safe/r/'node_modules')
        dst=(ws/'node_modules') if r=='.' else (ws/r/'node_modules')
        dst.parent.mkdir(parents=True,exist_ok=True)
        if src.exists() and not dst.exists():
            subprocess.run(['cp','-al',str(src),str(dst)],check=True)
    overlay=VIEWS/safe/'overlay'
    if overlay.exists():
        for f in overlay.rglob('*'):
            if not f.is_file(): continue
            dst=ws/f.relative_to(overlay); dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(f,dst)

def run_task(pid,task_idx,task):
    safe=profiles[pid]['safe_profile_id']; p=profiles[pid]
    ws=BASE/'work'/'precheck'/f"{safe}-{task_idx}"; result_path=BASE/'work'/'precheck'/f"{safe}-{task_idx}.json"
    if ws.exists(): shutil.rmtree(ws)
    ws.parent.mkdir(parents=True,exist_ok=True); shutil.copytree(SOURCES/safe,ws)
    try:
        attach(safe,ws,p)
        patch=BASE/'work'/'precheck'/f"{safe}-{task_idx}.patch"; patch.parent.mkdir(parents=True,exist_ok=True); patch.write_text(task['patch'])
        ap=subprocess.run(['git','apply','--whitespace=nowarn',str(patch)],cwd=ws,capture_output=True,text=True)
        if ap.returncode!=0: return pid,task_idx,{'applied':False,'err':ap.stderr[-300:]}
        runner=p['test_runner']; files=task['files']; t0=time.perf_counter()
        if runner=='mocha':
            mocha=(ws/'node_modules/.bin/mocha')
            fallback=(ws/'node_modules/mocha/bin/mocha.js')
            cmd=([str(mocha)] if mocha.exists() else ([str(NODE/'node'),str(fallback)] if fallback.exists() else [str(NODE/'node'),'node_modules/mocha/bin/mocha']))+[*files,'--reporter','json','--timeout','30000','--exit']
            proc=subprocess.run(cmd,cwd=ws,env=env_for(),capture_output=True,text=True,timeout=180)
            dur=(time.perf_counter()-t0)*1000
            try: data=json.loads(proc.stdout[proc.stdout.index('{'):])
            except Exception: data={}
            fails=[t.get('fullTitle','') for t in data.get('failures',[])]; passes=len(data.get('passes',[]))
        else:
            jest=(ws/'node_modules/.bin/jest')
            cmd=([str(jest)] if jest.exists() else [str(NODE/'node'),'node_modules/jest/bin/jest.js'])+[*files,'--json',f"--outputFile={result_path}",'--ci','--runInBand','--silent']
            proc=subprocess.run(cmd,cwd=ws,env=env_for(),capture_output=True,text=True,timeout=240)
            dur=(time.perf_counter()-t0)*1000
            fails=[]; passes=0
            if result_path.exists():
                data=json.load(open(result_path))
                for tr in data.get('testResults',[]):
                    for a in tr.get('assertionResults',[]):
                        if a.get('status')=='failed': fails.append(a.get('fullName') or a.get('title'))
                        elif a.get('status')=='passed': passes+=1
        matched=[any(n==x or x.endswith(n) or n in x for x in fails) for n in task['f2p']]
        return pid,task_idx,{'applied':True,'runner':runner,'rc':proc.returncode,'dur_ms':round(dur),
            'passes':passes,'fails':len(fails),'f2p_failed':matched,'expected_ok':all(matched),
            'sample':fails[:2],'fails_all':fails[:200],'stderr':proc.stderr[-300:]}
    except Exception as e:
        return pid,task_idx,{'error':str(e)[-400:]}
    finally:
        shutil.rmtree(ws,ignore_errors=True)

jobs=[]
for pid,tasks in selected.items():
    for i,t in enumerate(tasks): jobs.append((pid,i,t))
out={}
with ThreadPoolExecutor(max_workers=3) as ex:
    futs={ex.submit(run_task,*j):j[:2] for j in jobs}
    for f in as_completed(futs):
        pid,i,res=f.result(); out[f"{pid}|{i}"]=res
        print(pid.split('/')[1],i,{k:res.get(k) for k in ('applied','rc','dur_ms','passes','fails','expected_ok','error')},flush=True)
json.dump(out,open(BASE/'state'/'precheck.json','w'),indent=1)
import collections
print('expected_ok',sum(1 for r in out.values() if r.get('expected_ok')),'/',len(out))
