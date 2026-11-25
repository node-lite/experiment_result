"""Filter SWE-smith JS/TS instances to the 64 CTDP profiles (writes data/smith_js_ts_profiles.jsonl)."""
import json
from pathlib import Path
import pyarrow.parquet as pq
profiles=[l.strip() for l in open('/mnt/Data/xingkun/node-lite/CTDP/swe_smith_64_project_ids.txt') if l.strip()]
known={p.split('/',1)[1] for p in profiles}
rows=[]
for lang,path in (('js','data/smith_js/train.parquet'),('ts','data/smith_ts/train.parquet')):
    d=pq.read_table(path).to_pydict()
    for i,iid in enumerate(d['instance_id']):
        repo=d['repo'][i] or ''
        slug=repo[len('swesmith/'):] if repo.startswith('swesmith/') else None
        if slug not in known: continue
        rows.append({"instance_id":iid,"repo":repo,"profile_id":'swesmith/'+slug,"slug":slug,
                     "patch":d['patch'][i],"problem_statement":d['problem_statement'][i],
                     "FAIL_TO_PASS":d['FAIL_TO_PASS'][i],"PASS_TO_PASS":d['PASS_TO_PASS'][i],"lang":lang})
Path('data').mkdir(exist_ok=True)
with open('data/smith_js_ts_profiles.jsonl','w') as f:
    for r in rows: f.write(json.dumps(r,ensure_ascii=False)+'\n')
print('matched',len(rows),'profiles',len({r['slug'] for r in rows}))
