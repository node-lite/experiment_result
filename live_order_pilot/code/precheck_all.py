import json, subprocess, sys, time, shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, "lib")
from executor import ROOT, REPOS, run

REPO_NAME = {"axios__axios.ef36347f": "axios", "caolan__async.23dbf76a": "async", "websockets__ws.726c3732": "ws"}
BAD_PREFIX = ("test/", "support/", "docs/", "examples/", "benchmark/", "bench/", "karma", "browser")
cands = json.load(open("data/task_candidates.json"))
inst = {json.loads(l)["instance_id"]: json.loads(l) for l in open("data/smith_js_ts_profiles.jsonl")}
sel = []
for c in cands:
    if c["slug"] not in REPO_NAME: continue
    if any(p.startswith(BAD_PREFIX) for p in c["patch_files"]): continue
    if len(c["files"]) > 2: continue
    sel.append(c)
print("precheck", len(sel))

def one(i, c):
    slug=c["slug"]; repo=REPO_NAME[slug]; ws=ROOT/"work"/"precheck"/f"p{i:03d}"
    try:
        if ws.exists(): shutil.rmtree(ws)
        ws.mkdir(parents=True)
        with open(ws/"src.tar","wb") as fh:
            subprocess.run(["git","-C",str(REPOS/repo),"archive","--format=tar","HEAD"],stdout=fh,check=True)
        subprocess.run(["tar","-xf",str(ws/"src.tar"),"-C",str(ws)],check=True)
        (ws/"src.tar").unlink()
        subprocess.run(["git","init","-q","."],cwd=str(ws),check=True)
        (ws/"p.patch").write_text(inst[c["instance_id"]]["patch"])
        ap=subprocess.run(["git","apply","--whitespace=nowarn","p.patch"],cwd=str(ws),capture_output=True,text=True)
        if ap.returncode!=0:
            return c["instance_id"], {"applied":False,"err":ap.stderr[-200:]}
        subprocess.run(["cp","-al",str(REPOS/repo/"node_modules"),str(ws/"node_modules")],check=True)
        cmd=["./node_modules/.bin/mocha",*c["files"],"--reporter","json","--timeout","30000","--exit"]
        t0=time.perf_counter(); p=run(cmd,ws,timeout=20); dur=time.perf_counter()-t0
        data=None
        try: data=json.loads(p.stdout[p.stdout.index("{"):])
        except Exception: pass
        failures=[t.get("fullTitle","") for t in (data or {}).get("failures",[])]
        matched=[any(n==t or t.endswith(n) or n in t for t in failures) for n in c["f2p"]]
        return c["instance_id"], {"applied":True,"dur_ms":round(dur*1000),
            "passes":len((data or {}).get("passes",[])),"fails":len(failures),
            "f2p_failed":matched,"expected_ok":bool(matched) and all(matched),
            "sample_failure":failures[:1],"rc":p.returncode}
    except subprocess.TimeoutExpired:
        return c["instance_id"], {"applied":True,"timeout":True,"expected_ok":False}
    except Exception as e:
        return c["instance_id"], {"error":str(e)[-200:]}
    finally:
        shutil.rmtree(ws, ignore_errors=True)

res={}
with ThreadPoolExecutor(max_workers=8) as ex:
    futs={ex.submit(one,i,c):c for i,c in enumerate(sel)}
    for f in as_completed(futs):
        iid,r=f.result(); res[iid]=r
        print(iid[-28:], r.get("dur_ms"), r.get("passes"), r.get("fails"), r.get("expected_ok"), r.get("error") or r.get("err") or "")
for c in sel: c["precheck"]=res[c["instance_id"]]
json.dump(sel, open("data/task_precheck_all.json","w"), indent=1)
ok=[c for c in sel if c["precheck"].get("expected_ok") and c["precheck"].get("dur_ms",999999)<6000]
from collections import Counter
print("usable by profile:", Counter(c["slug"] for c in ok))
