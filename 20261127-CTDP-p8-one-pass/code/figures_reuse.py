import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/pip_reuse_work'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
OLD=Path('/mnt/Data/xingkun/node-lite/pip_work/results')
def load(n): return json.load(open(BASE/'results'/f'{n}.json'))
# timeline
fig,axes=plt.subplots(2,1,figsize=(10,5.5),sharex=True)
for ax,name in zip(axes,['P3-R','P6']):
    d=load(name); ev=d['events']
    for e in ev:
        t=e['ts_ns']/1e9
        if e['event']=='view_prepare_start' and not e.get('bg'): ax.barh(0.0,0,left=t,height=0.25)
        if e['event']=='view_prepare_end' and not e.get('bg'):
            st=next((x['ts_ns']/1e9 for x in ev if x['event']=='view_prepare_start' and not x.get('bg') and x.get('profile')==e.get('profile')),t)
            ax.barh(0.0,t-st,left=st,height=0.25,color='#1f77b4',alpha=.8)
        if e['event']=='exec_start':
            st=t; ax.barh(-0.3,0,left=st)
        if e['event']=='exec_end':
            st=next((x['ts_ns']/1e9 for x in ev if x['event']=='exec_start' and x.get('profile')==e.get('profile')),t)
            ax.barh(-0.3,t-st,left=st,height=0.25,color='#d62728',alpha=.9)
        if e['event']=='view_prepare_start' and e.get('bg'):
            st=t; ax.barh(0.3,0,left=st)
        if e['event']=='view_prepare_end' and e.get('bg'):
            st=next((x['ts_ns']/1e9 for x in ev if x['event']=='view_prepare_start' and x.get('bg') and x.get('profile')==e.get('profile')),t)
            ax.barh(0.3,t-st,left=st,height=0.2,color='#ff7f0e',alpha=.8)
    ax.set_title(f'{name}: view prepare / task exec / background')
    ax.set_yticks([-0.3,0,0.3]); ax.set_yticklabels(['exec','view prep','bg prep'])
    ax.set_xlim(0,min(max(e['ts_ns'] for e in ev)/1e9,180)); ax.grid(axis='x',alpha=.3)
axes[-1].set_xlabel('seconds from run start'); fig.tight_layout(); fig.savefig(OUT/'timeline.png',dpi=180); fig.savefig(OUT/'timeline.svg'); plt.close(fig)
# cumulative
fig,ax=plt.subplots(figsize=(6.4,4))
for n in ('P0-R','P2-R','P3-R','P6'):
    p=BASE/'results'/f'{n}.json'
    if not p.exists(): continue
    d=json.load(open(p)); recs=sorted(d['records'],key=lambda x:x['finished_ns'])
    xs=[0]+[r['finished_ns']/1e9 for r in recs]; ys=list(range(len(xs)))
    ax.step(xs,ys,where='post',label=n)
ax.set_xlabel('elapsed real seconds'); ax.set_ylabel('cumulative completed tasks'); ax.legend(); ax.grid(alpha=.3)
ax.set_title('Cumulative tasks (view reuse)'); fig.tight_layout(); fig.savefig(OUT/'cumulative_tasks.png',dpi=180); fig.savefig(OUT/'cumulative_tasks.svg'); plt.close(fig)
# old vs new
fig,ax=plt.subplots(figsize=(6.4,4))
labels=[]; vals=[]
for lab,oldfile,newfile in [('P3 old',OLD/'P3.json',None),('P3-R',None,BASE/'results'/'P3-R.json'),('P4 old',OLD/'P4.json',None),('P6',None,BASE/'results'/'P6.json')]:
    if oldfile and oldfile.exists(): labels.append(lab); vals.append(json.load(open(oldfile))['makespan_s'])
    if newfile and newfile.exists(): labels.append(lab); vals.append(json.load(open(newfile))['makespan_s'])
ax.bar(labels,vals,color=['#9e9e9e','#1f77b4','#9e9e9e','#d62728'])
ax.set_ylabel('batch makespan (s)'); ax.set_title('View reuse effect (same 30 tasks)'); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'reuse_effect.png',dpi=180); fig.savefig(OUT/'reuse_effect.svg'); plt.close(fig)
print('figures ok')
