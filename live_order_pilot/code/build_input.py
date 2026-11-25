import json, random, csv
from pathlib import Path
inv={p['profile_id']:p for p in json.load(open('/mnt/Data/xingkun/node-lite/experiment_result/phase1/ctdp/inventory.json'))['profiles']}
REPO_NAME={"axios__axios.ef36347f":"axios","caolan__async.23dbf76a":"async","websockets__ws.726c3732":"ws"}
PLAN={"axios__axios.ef36347f":8,"caolan__async.23dbf76a":8,"websockets__ws.726c3732":8}
import os
allc=json.load(open('data/task_reference_all.json' if os.path.exists('data/task_reference_all.json') else 'input/task_stability.json'))
usable=[c for c in allc if c['reference']['stable'] and 'test/unit/adapters/http.js' not in c['files'] and 'test/unit/adapters/fetch.js' not in c['files'] and len(c['reference']['run1']['failures'])<=20]

def pick(slug,n):
    rs=[c for c in usable if c['slug']==slug]
    rs.sort(key=lambda c:(max(c['reference']['run1']['dur_ms'],c['reference']['run2']['dur_ms']), c['patch_bytes']))
    groups={}
    for c in rs: groups.setdefault(tuple(c['files']),[]).append(c)
    keys=sorted(groups, key=lambda k:min(max(x['reference']['run1']['dur_ms'],x['reference']['run2']['dur_ms']) for x in groups[k]))
    order=[]
    while len(order)<n:
        progressed=False
        for k in keys:
            if groups[k] and len(order)<n:
                order.append(groups[k].pop(0)); progressed=True
        if not progressed: break
    return order
inst={json.loads(l)['instance_id']:json.loads(l) for l in open('data/smith_js_ts_profiles.jsonl')}
tasks=[]
for slug,n in PLAN.items():
    chosen=pick(slug,n); assert len(chosen)==n,(slug,len(chosen))
    commit=inv[chosen[0]['profile_id']]['commit']
    for i,c in enumerate(chosen):
        r=inst[c['instance_id']]
        ref=c['reference']['run1']['failures']
        tasks.append({
            "task_id": f"t{i:02d}-{slug.split('__')[0]}",
            "request_id": f"req-{len(tasks)+1:02d}",
            "instance_id": c['instance_id'], "profile_id": c['profile_id'], "slug": slug,
            "repo_name": REPO_NAME[slug], "commit": commit,
            "test_files": c['files'], "f2p": c['f2p'], "patch": r['patch'],
            "reference_failures": ref,
            "reference_test_ms": c['reference']['run1']['dur_ms'],
        })
json.dump({"schema_version":1,"tasks":tasks}, open('input_tasks.json','w'), indent=1)
rng=random.Random(20261125)
stream=list(tasks)
for _ in range(10000):
    rng.shuffle(stream); run=1; ok=True
    for a,b in zip(stream,stream[1:]):
        run=run+1 if a['profile_id']==b['profile_id'] else 1
        if run>3: ok=False; break
    if ok: break
for i,t in enumerate(stream): t['arrival_index']=i+1
json.dump({"schema_version":1,
  "generator":"constructed stream: seeded shuffle (seed=20261125, max same-profile run=3) over fixed profile frequencies; no production queue log was available",
  "profile_counts":PLAN,
  "requests":[{k:t[k] for k in ('request_id','task_id','instance_id','profile_id','arrival_index')} for t in stream]},
  open('input_arrival_stream.json','w'), indent=1)
want={t["profile_id"] for t in tasks}; pairs={}
for r in csv.DictReader(open('/mnt/Data/xingkun/node-lite/experiment_result/phase4/all_pair_predictions.csv')):
    s,t=r['source_profile_id'],r['target_profile_id']
    if s in want and t in want:
        pairs[f"{s}|{t}"]={"predicted_ms":float(r['predicted_ms']),"measured_ms":float(r['measured_ms']),"shared_object_count":int(r['shared_object_count'])}
for p in want: pairs[f"{p}|{p}"]={"predicted_ms":0.0,"measured_ms":0.0,"shared_object_count":999}
json.dump({"schema_version":1,"source":"experiment_result/phase4/all_pair_predictions.csv","note":"existing cost-aware prior (oracle replay); same-profile transition = 0","pairs":pairs},open('input_cost_table.json','w'),indent=1)
from collections import Counter
print('tasks',len(tasks),Counter(t['profile_id'].split('/')[1][:12] for t in tasks))
print('max ref test ms',max(t['reference_test_ms'] for t in tasks))
print('stream switches',sum(1 for a,b in zip(stream,stream[1:]) if a['profile_id']!=b['profile_id']),'of',len(stream)-1)
