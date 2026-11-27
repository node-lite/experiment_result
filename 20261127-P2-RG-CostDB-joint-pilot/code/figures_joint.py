import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
B=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); OUT=B/'figures'; OUT.mkdir(exist_ok=True)
def load(m,r): return json.load(open(B/'runs'/f'{m}-r{r}'/'results'/f'{m}.json'))
fig,axes=plt.subplots(2,1,figsize=(10,5.5),sharex=True)
for ax,m in zip(axes,['J2','J3']):
    d=load(m,1); ev=d['events']; t0=min(e['ts_ns'] for e in ev if e['event']=='run_start')
    starts={}; ends={}
    for e in ev:
        t=e['ts_ns']/1e9
        if e['event']=='exec_start': starts[e.get('idx')]=t
        if e['event']=='exec_end' and e.get('idx') in starts:
            ax.barh(-0.3,t-starts[e['idx']],left=starts[e['idx']],height=0.22,color='#d62728',alpha=.9)
        if e['event']=='profile_prepare_start' and e.get('bg'):
            p=e['profile']; st=t
            end=next((x['ts_ns']/1e9 for x in ev if x['event']=='profile_prepare_end' and x.get('bg') and x.get('profile')==p and x['ts_ns']>=e['ts_ns']),None)
            if end: ax.barh(0.3,end-st,left=st,height=0.20,color='#ff7f0e',alpha=.8)
        if e['event']=='wait_end':
            pass
    ax.set_title(f'{m} repeat 1: foreground exec and background prep'); ax.set_yticks([-0.3,0.3]); ax.set_yticklabels(['exec','background'])
    ax.set_xlim(0,min(max(e['ts_ns'] for e in ev)/1e9,400)); ax.grid(axis='x',alpha=.3)
axes[-1].set_xlabel('seconds from run start'); fig.tight_layout(); fig.savefig(OUT/'joint_timeline.png',dpi=180); fig.savefig(OUT/'joint_timeline.svg'); plt.close(fig)
print('ok')
