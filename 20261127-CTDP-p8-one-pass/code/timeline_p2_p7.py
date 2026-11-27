import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
BASE=Path('/mnt/Data/xingkun/node-lite'); OUT=BASE/'experiment_result/20261127-CTDP-p7-per-profile/figures'; OUT.mkdir(parents=True,exist_ok=True)
P2=json.load(open(BASE/'pip_reuse_clean/P2-R/results/P2-R.json'))
P7=json.load(open(BASE/'pip_reuse_p7/P7/results/P7.json'))
C={'prep':'#1f77b4','bg':'#ff7f0e','exec':'#d62728','attach':'#2ca02c','wait':'#7f7f7f','other':'#9467bd'}

def prep_intervals(d, p7=False):
    ev=d['events']; out=[]
    if p7:
        for e in ev:
            if e['event']=='profile_prepare_start':
                end=next((x for x in ev if x['event']=='profile_prepare_end' and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
                if end:
                    pf=(end.get('prefetch_ms') or 0)/1000; vw=(end.get('view_ms') or 0)/1000
                    out.append({'profile':e['profile'],'start':e['ts_ns']/1e9,'prefetch':pf,'view':vw,'bg':e.get('bg',False)})
    else:
        for e in ev:
            if e['event']=='view_prepare_start':
                end=next((x for x in ev if x['event']=='view_prepare_end' and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
                if end: out.append({'profile':e['profile'],'start':e['ts_ns']/1e9,'prefetch':0,'view':end.get('ms',0)/1000,'bg':e.get('bg',False)})
    return out

def waits(d):
    ev=d['events']; out=[]
    for e in ev:
        if e['event']=='wait_start':
            end=next((x for x in ev if x['event']=='wait_end' and x.get('profile')==e.get('profile') and x['ts_ns']>=e['ts_ns']),None)
            if end: out.append({'profile':e['profile'],'start':e['ts_ns']/1e9,'end':end['ts_ns']/1e9})
    return out

def draw(d,title,filename,p7=False):
    recs=sorted(d['records'],key=lambda x:x['index'])
    preps=prep_intervals(d,p7); ws=waits(d)
    profiles=[]
    for r in recs:
        if r['profile_id'] not in profiles: profiles.append(r['profile_id'])
    fig=plt.figure(figsize=(13,10))
    gs=fig.add_gridspec(2,1,height_ratios=[2.2,8],hspace=0.08)
    ax0=fig.add_subplot(gs[0]); ax1=fig.add_subplot(gs[1],sharex=ax0)
    # prep lanes
    for i,p in enumerate(profiles):
        ax0.axhline(i,color='#eeeeee',linewidth=6,zorder=0)
    def pidx(name):
        for i,p in enumerate(profiles):
            if p==name or p.endswith(name) or name in p: return i
        return None
    for b in preps:
        y=pidx(b['profile'])
        if y is None: continue
        if p7:
            ax0.barh(y,b['prefetch'],left=b['start'],height=0.55,color=C['bg'],alpha=.9)
            ax0.barh(y,b['view'],left=b['start']+b['prefetch'],height=0.55,color=C['prep'],alpha=.9)
        else:
            ax0.barh(y,b['view'],left=b['start'],height=0.55,color=C['bg'] if b['bg'] else C['prep'],alpha=.9)
    ax0.set_yticks(range(len(profiles))); ax0.set_yticklabels([p.split('/')[-1][:28] for p in profiles],fontsize=7)
    ax0.set_title(title,fontsize=13)
    ax0.grid(axis='x',alpha=.25)
    # task lanes: y from -1 down
    ys={r['index']:-r['index'] for r in recs}
    for r in recs:
        y=ys[r['index']]
        ex=r.get('exec_start_ns')
        if ex:
            ex=ex/1e9; ax1.barh(y,r['attach_ms']/1000,left=ex-r['attach_ms']/1000,height=0.62,color=C['attach'],alpha=.9)
            ax1.barh(y,r['test_ms']/1000,left=ex,height=0.62,color=C['exec'],alpha=.9)
        ax1.text(-2.0,y,f"{r['index']:02d} {r['profile_id'].split('/')[-1][:15]}",ha='right',va='center',fontsize=6)
    # waits on task rows (profile match, nearest task)
    for w in ws:
        cand=[r for r in recs if (r['profile_id']==w['profile'] or r['profile_id'].endswith(w['profile'])) and r['exec_start_ns'] and r['exec_start_ns']/1e9>=w['end']]
        if cand:
            r=min(cand,key=lambda x:x['exec_start_ns']); y=ys[r['index']]
            ax1.barh(y,w['end']-w['start'],left=w['start'],height=0.2,color=C['wait'],alpha=.8)
    ax1.set_yticks([-i for i in range(len(recs))]); ax1.set_yticklabels([])
    ax1.set_xlabel('seconds from run start (t=0)')
    ax1.grid(axis='x',alpha=.25)
    ax1.set_xlim(0,max(d['full_s'],max([r['finished_ns']/1e9 for r in recs]))+5)
    handles=[Patch(color=C['prep'],label='view prepare (foreground/blue, bg/orange)' if not p7 else 'view install (foreground/blue, bg/orange)'),
             Patch(color=C['bg'],label='prefetch (P7)' if p7 else 'view prepare background'),
             Patch(color=C['attach'],label='attach'),Patch(color=C['exec'],label='test exec'),Patch(color=C['wait'],label='task wait')]
    ax0.legend(handles=handles,loc='upper right',fontsize=7,ncol=3)
    fig.text(0.01,0.005,f"full={d['full_cost_s']:.1f}s  online={d['makespan_s']:.1f}s  ttfe={d['ttfe_s']:.1f}s  valid={d['valid']}/{d['attempted']}",fontsize=8)
    fig.savefig(OUT/filename,dpi=200,bbox_inches='tight'); fig.savefig(OUT/filename.replace('.png','.svg'),bbox_inches='tight'); plt.close(fig)

draw(P2,'P2-R Native Pipeline + View Reuse — all 30 tasks','timeline_P2_all_tasks.png',p7=False)
draw(P7,'P7 CTDP per-profile prefetch + View Reuse — all 30 tasks','timeline_P7_all_tasks.png',p7=True)
print('done')
