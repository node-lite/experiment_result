import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
S=json.load(open(BASE/'analysis'/'fresh_summary.json')); R=S['rows']
# stacked full cost
fig,ax=plt.subplots(figsize=(6.8,4))
names=list(R); prep=[R[n]['prep_s'] for n in names]; online=[R[n]['online_s'] for n in names]
ax.bar(names,prep,label='CTDP prep (public download/prefetch)',color='#ff7f0e',alpha=.85)
ax.bar(names,online,bottom=prep,label='online view prep + tasks',color='#1f77b4',alpha=.85)
for i,n in enumerate(names): ax.text(i,R[n]['full_s']+6,f"{R[n]['full_s']:.1f}",ha='center',fontsize=8)
ax.set_ylabel('full wall time (s)'); ax.set_title('Fresh-state complete cost (30 tasks, empty caches/CAS)'); ax.legend(fontsize=8); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'full_cost.png',dpi=180); fig.savefig(OUT/'full_cost.svg'); plt.close(fig)
# prep stages P6
fig,ax=plt.subplots(figsize=(6.8,3.6))
st=[s for s in json.load(open(BASE/'P6'/'results'/'P6.json'))['prep_stages']]
ax.bar([s['stage'] for s in st],[s['wall_ms']/1000 for s in st],color='#ff7f0e',alpha=.85)
ax.set_ylabel('seconds'); ax.set_title('P6 CTDP fresh prep stages'); ax.grid(axis='y',alpha=.3); plt.xticks(rotation=20)
fig.tight_layout(); fig.savefig(OUT/'prep_stages.png',dpi=180); fig.savefig(OUT/'prep_stages.svg'); plt.close(fig)
print('figures ok')
