import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_p8'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
S=json.load(open(BASE/'analysis'/'p8_summary.json')); R=S['rows']
names=['P0-R','P2-R','P3-R','P6','P7','P8']; prep=[R[n]['prep_s'] for n in names]; online=[R[n]['online_s'] for n in names]
fig,ax=plt.subplots(figsize=(7.2,4)); ax.bar(names,prep,label='prep',color='#ff7f0e',alpha=.85); ax.bar(names,online,bottom=prep,label='online',color='#1f77b4',alpha=.85)
for i,n in enumerate(names): ax.text(i,R[n]['full_s']+8,f"{R[n]['full_s']:.1f}",ha='center',fontsize=8)
ax.set_ylabel('full wall time (s)'); ax.set_title('P8 one-pass proxy vs baselines (fresh state)'); ax.legend(fontsize=8); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'p8_full_cost.png',dpi=180); fig.savefig(OUT/'p8_full_cost.svg'); plt.close(fig)
rows=[]
for e in json.load(open(BASE/'P8'/'results'/'P8.json'))['events']:
    if e['event']=='profile_prepare_end': rows.append((e['profile'][:18],e['ms']/1000))
fig,ax=plt.subplots(figsize=(7,4)); ax.barh([x[0] for x in rows],[x[1] for x in rows],color='#1f77b4',alpha=.85)
ax.set_xlabel('seconds'); ax.set_title('P8 per-profile one-pass prep (download+install+view)'); ax.grid(axis='x',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'p8_profile_prep.png',dpi=180); fig.savefig(OUT/'p8_profile_prep.svg'); plt.close(fig)
print('ok')
