import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p7'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
S=json.load(open(BASE/'analysis'/'p7_summary.json')); R=S['rows']
fig,ax=plt.subplots(figsize=(7,4))
names=['P0-R','P2-R','P3-R','P6','P7']; prep=[R[n]['prep_s'] for n in names]; online=[R[n]['online_s'] for n in names]
ax.bar(names,prep,label='prep',color='#ff7f0e',alpha=.85)
ax.bar(names,online,bottom=prep,label='online',color='#1f77b4',alpha=.85)
for i,n in enumerate(names): ax.text(i,R[n]['full_s']+8,f"{R[n]['full_s']:.1f}",ha='center',fontsize=8)
ax.set_ylabel('full wall time (s)'); ax.set_title('P7 vs P0/P2/P3/P6 (fresh state, 30 tasks)'); ax.legend(fontsize=8); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'p7_full_cost.png',dpi=180); fig.savefig(OUT/'p7_full_cost.svg'); plt.close(fig)
# profile prep
rows=[]
for e in json.load(open(BASE/'P7'/'results'/'P7.json'))['events']:
    if e['event']=='profile_prepare_end': rows.append((e['profile'][:18],(e.get('prefetch_ms') or 0)/1000,(e.get('view_ms') or 0)/1000))
fig,ax=plt.subplots(figsize=(7,4))
names=[x[0] for x in rows]; pf=[x[1] for x in rows]; vw=[x[2] for x in rows]
ax.barh(names,pf,label='per-profile prefetch',color='#ff7f0e',alpha=.85)
ax.barh(names,vw,left=pf,label='view install',color='#1f77b4',alpha=.85)
ax.set_xlabel('seconds'); ax.set_title('P7 per-profile preparation'); ax.legend(fontsize=8); ax.grid(axis='x',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'p7_profile_prep.png',dpi=180); fig.savefig(OUT/'p7_profile_prep.svg'); plt.close(fig)
print('ok')
