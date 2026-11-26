import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/pip_work'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
def load(n): return json.load(open(BASE/'results'/f'{n}.json'))
# timeline P3/P4
fig,axes=plt.subplots(2,1,figsize=(10,5.5),sharex=True)
colors={'install':'#1f77b4','exec':'#d62728','bg':'#ff7f0e','wait':'#7f7f7f'}
for ax,name in zip(axes,['P3','P4']):
    d=load(name); ev=d['events']; t0=min(e['ts_ns'] for e in ev if e['event']=='run_start')
    # foreground per task
    ws={}; inst={}
    for e in ev:
        t=e['ts_ns']/1e9
        if e['event']=='workspace_start': ws[e.get('idx')]=t
        if e['event']=='install_end' and e.get('idx') in ws: ax.barh(0,t-ws[e['idx']],left=ws[e['idx']],height=0.28,color=colors['install'],alpha=.8)
        if e['event']=='exec_start': inst[e.get('idx')]=t
        if e['event']=='exec_end' and e.get('idx') in inst: ax.barh(-0.35,t-inst[e['idx']],left=inst[e['idx']],height=0.28,color=colors['exec'],alpha=.9)
    for e in ev:
        if e['event']=='bg_start':
            prof=e.get('profile'); end=next((x['ts_ns']/1e9 for x in ev if x['event']=='bg_end' and x.get('profile')==prof and x['ts_ns']>=e['ts_ns']),None)
            if end: ax.barh(0.35,end-e['ts_ns']/1e9,left=e['ts_ns']/1e9,height=0.22,color=colors['bg'],alpha=.8)
    ax.set_title(f'{name}: foreground install/exec and background preparation'); ax.set_yticks([-0.35,0,0.35]); ax.set_yticklabels(['exec','install','background'])
    ax.set_xlim(0,min(max(e['ts_ns'] for e in ev)/1e9,120)); ax.grid(axis='x',alpha=.3)
axes[-1].set_xlabel('seconds from run start'); fig.tight_layout(); fig.savefig(OUT/'timeline.png',dpi=180); fig.savefig(OUT/'timeline.svg'); plt.close(fig)
# cumulative tasks
fig,ax=plt.subplots(figsize=(6.4,4))
for n in ('P0','P1','P2','P3','P4'):
    p=BASE/'results'/f'{n}.json'
    if not p.exists(): continue
    d=json.load(open(p)); recs=sorted(d['records'],key=lambda x:x['finished_ns'])
    xs=[0]+[r['finished_ns']/1e9 for r in recs]; ys=list(range(len(xs)))
    ax.step(xs,ys,where='post',label=n)
ax.set_xlabel('elapsed real seconds from run start'); ax.set_ylabel('cumulative completed tasks'); ax.legend(); ax.grid(alpha=.3)
ax.set_title('Cumulative completed real tasks')
fig.tight_layout(); fig.savefig(OUT/'cumulative_tasks.png',dpi=180); fig.savefig(OUT/'cumulative_tasks.svg'); plt.close(fig)
print('figures ok')
