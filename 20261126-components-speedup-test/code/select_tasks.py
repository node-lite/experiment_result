import json,re,collections
from pathlib import Path
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb')
SOURCES=Path('/mnt/Data/xingkun/node-lite/ctdp_only/sources')
TASKS=Path('/mnt/Data/xingkun/node-lite/pilot/data/smith_js_ts_profiles.jsonl')
profiles=[json.loads(l) for l in open(BASE/'profile_manifest.jsonl')]
prof_ids={p['profile_id']:p for p in profiles}
MAXF=3
rows=collections.defaultdict(list)
for line in open(TASKS):
    r=json.loads(line)
    if r['profile_id'] in prof_ids: rows[r['profile_id']].append(r)

def find_files(repo, names):
    exts={'.js','.ts','.jsx','.tsx','.mjs','.cjs'}
    files=[]
    for f in repo.rglob('*'):
        if not f.is_file() or f.suffix not in exts: continue
        parts=f.parts
        if any(x in parts for x in ('node_modules','.git','dist','build','coverage','docs','doc','examples','benchmark')): continue
        files.append(f)
    texts={}
    for f in files:
        try: texts[f]=f.read_text(errors='ignore')
        except Exception: pass
    hit=set()
    for n in names:
        found=[f for f,t in texts.items() if n in t]
        if not found or len(found)>MAXF: return None
        hit.update(found)
    return sorted(hit)

selected={}
for pid in prof_ids:
    repo=SOURCES/prof_ids[pid]['safe_profile_id']
    cands=[]
    for r in rows.get(pid,[]):
        names=r['FAIL_TO_PASS']
        if not (1<=len(names)<=4): continue
        patch_files=re.findall(r'^(?:diff --git a/|--- a/)\s*(\S+)',r['patch'],re.M)
        if any(('/test' in x or '.test.' in x or '.spec.' in x or x.startswith('tests/') or '/__tests__' in x) for x in patch_files): continue
        files=find_files(repo,names) if repo.exists() else None
        if not files: continue
        if len(files)>3: continue
        cands.append((r,files))
    # prefer fewer files, then smaller patch
    cands.sort(key=lambda x:(len(x[1]),len(x[0]['patch'])))
    picked=cands[:8] if 'async' in pid else cands[:4]
    selected[pid]=[{'instance_id':r['instance_id'],'profile_id':pid,'files':[str(f.relative_to(repo)) for f in files],
                    'f2p':r['FAIL_TO_PASS'],'patch':r['patch']} for r,files in picked]
    print(pid.split('/')[1], 'candidates',len(cands),'picked',len(picked))
json.dump(selected,open(BASE/'state'/'selected_tasks.json','w'),indent=1)
print('total',sum(len(v) for v in selected.values()))
