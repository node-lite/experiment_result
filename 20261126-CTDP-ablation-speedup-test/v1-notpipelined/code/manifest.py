from __future__ import annotations
import json, csv
from pathlib import Path

ROOT=Path('/mnt/Data/xingkun/node-lite')
inv={p['profile_id']:p for p in json.load(open(ROOT/'experiment_result/phase1/ctdp/inventory.json'))['profiles']}
ids=[l.strip() for l in open(Path(__file__).parent/'pilot_profiles.txt') if l.strip()]
rows=[]
for pid in ids:
    p=inv[pid]
    roots=[]
    for r in p['dependency_roots']:
        roots.append({
            'dependency_root': r['dependency_root'],
            'package_manager': r['package_manager'],
            'package_manager_variant': r.get('package_manager_variant'),
            'package_manager_version': r.get('package_manager_version') or p.get('package_manager_version'),
            'install_commands': r.get('install_commands', []),
            'lockfiles': r.get('lockfiles', []),
            'manifest_files': r.get('manifest_files', []),
        })
    rows.append({
        'profile_id': pid,
        'safe_profile_id': p['safe_profile_id'],
        'owner': p['owner'],
        'repo': p['repo'],
        'commit': p['commit'],
        'git_url': f"https://github.com/{p['owner']}/{p['repo']}.git",
        'language': p['language'],
        'node_version': p['node_version'],
        'package_manager': p['package_manager'],
        'package_manager_version': p.get('package_manager_version'),
        'install_commands': p['install_commands'],
        'roots': roots,
    })
out=Path(__file__).parent
with open(out/'profile_manifest.jsonl','w') as f:
    for r in rows: f.write(json.dumps(r)+'\n')
with open(out/'profile_coverage.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['profile_id','node','pm','variant','pm_version','roots','source'])
    for r in rows:
        w.writerow([r['profile_id'],r['node_version'],r['package_manager'],
                    '|'.join(str(x['package_manager_variant']) for x in r['roots']),
                    '|'.join(str(x['package_manager_version']) for x in r['roots']),
                    '|'.join(x['dependency_root'] for x in r['roots']), r['git_url']])
print('wrote',len(rows),'profiles')
for r in rows: print(r['safe_profile_id'], r['node_version'], r['package_manager'], [x['dependency_root'] for x in r['roots']], [x['install_commands'] for x in r['roots']])
