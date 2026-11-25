import json, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0,'lib')
from executor import ROOT, REPOS, run

REPO_NAME={"axios__axios.ef36347f":"axios","caolan__async.23dbf76a":"async","websockets__ws.726c3732":"ws"}
inst={json.loads(l)['instance_id']:json.loads(l) for l in open('data/smith_js_ts_profiles.jsonl')}
cands=[c for c in json.load(open('data/task_precheck_all.json'))
       if c['precheck'].get('expected_ok') and c['precheck'].get('dur_ms',9e9)<=6000]

def once(i,c,run_idx):
    repo=REPO_NAME[c['slug']]; ws=ROOT/'work'/'refall'/f"t{i:03d}_{run_idx}"
    try:
        ws.mkdir(parents=True)
        with open(ws/'src.tar','wb') as fh:
            subprocess.run(['git','-C',str(REPOS/repo),'archive','--format=tar','HEAD'],stdout=fh,check=True)
        subprocess.run(['tar','-xf',str(ws/'src.tar'),'-C',str(ws)],check=True)
        (ws/'src.tar').unlink()
        subprocess.run(['git','init','-q','.'],cwd=str(ws),check=True)
        (ws/'p.patch').write_text(inst[c['instance_id']]['patch'])
        subprocess.run(['git','apply','--whitespace=nowarn','p.patch'],cwd=str(ws),check=True,capture_output=True)
        subprocess.run(['cp','-al',str(REPOS/repo/'node_modules'),str(ws/'node_modules')],check=True)
        t0=time.perf_counter()
        p=run(['./node_modules/.bin/mocha',*c['files'],'--reporter','json','--timeout','30000','--exit'],ws,timeout=60)
        dur=time.perf_counter()-t0
        try: data=json.loads(p.stdout[p.stdout.index('{'):])
        except Exception: data={}
        fails=sorted(t.get('fullTitle','') for t in data.get('failures',[]))
        passes=len(data.get('passes',[]))
        return {"dur_ms":round(dur*1000),"failures":fails,"passes":passes,"rc":p.returncode}
    except Exception as e:
        return {"error":str(e)[-200:]}
    finally:
        shutil.rmtree(ws,ignore_errors=True)

results={}
with ThreadPoolExecutor(max_workers=10) as ex:
    jobs=[]
    for i,c in enumerate(cands):
        for ri in (1,2):
            jobs.append((i,c,ri,ex.submit(once,i,c,ri)))
    done=0
    for i,c,ri,f in [(a,b,c_,d) for a,b,c_,d in jobs]:
        r=f.result(); results.setdefault(c['instance_id'],{})[f"run{ri}"]=r
        done+=1
        if done%20==0: print('done',done,'/',len(jobs))

out=[]
for c in cands:
    rr=results.get(c['instance_id'],{})
    a=rr.get('run1',{}); b=rr.get('run2',{})
    ok=(not a.get('error') and not b.get('error')
        and a.get('failures')==b.get('failures')
        and all(any(n==x or x.endswith(n) or n in x for x in a.get('failures',[])) for n in c['f2p'])
        and max(a.get('dur_ms',9e9),b.get('dur_ms',9e9))<3000)
    out.append({**c,"reference":{"run1":a,"run2":b,"stable":bool(ok)}})
json.dump(out,open('data/task_reference_all.json','w'),indent=1)
from collections import Counter
print('stable by profile',Counter(c['slug'] for c in out if c['reference']['stable']))
