import csv, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/mnt/Data/xingkun/node-lite/rg_cdb'); OUT=BASE/'figures'; OUT.mkdir(exist_ok=True)
S=json.load(open(BASE/'analysis'/'summary.json'))
runs=S['runs']
# Fig1 env latency by RG method
fig,ax=plt.subplots(figsize=(6.4,4))
data=[runs[m]['env_p50_ms'] for m in ('rg0','rg1','rg2')]
p95=[runs[m]['env_p95_ms'] for m in ('rg0','rg1','rg2')]
ax.bar(['RG0 Fresh','RG1 Whole-env','RG2 Resource Graph'],data,color=['#9e9e9e','#1f77b4','#d62728'],alpha=0.7,label='P50')
ax.errorbar(range(3),data,yerr=[[max(0,x-y) for x,y in zip(data,p95)],[0,0,0]],fmt='none',ecolor='black',capsize=4,label='to P95')
ax.set_ylabel('Environment transition (ms)'); ax.set_title('RG environment latency (30 tasks)'); ax.legend(); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'fig1_rg_latency.png',dpi=180); fig.savefig(OUT/'fig1_rg_latency.svg'); plt.close(fig)
# Fig2 pred vs actual
pva=list(csv.DictReader(open(BASE/'analysis'/'predicted_vs_actual.csv'))) if (BASE/'analysis'/'predicted_vs_actual.csv').exists() else []
if pva:
    x=[float(r['predicted_ms'])/1000 for r in pva]; y=[float(r['actual_env_ms'])/1000 for r in pva]
    fig,ax=plt.subplots(figsize=(5.2,5))
    ax.scatter(x,y,s=18,alpha=.7,color='#d62728')
    lim=[0,max(max(x),max(y))*1.05]
    ax.plot(lim,lim,'k--',linewidth=1,label='y=x')
    ax.set_xlabel('Predicted transition (s)'); ax.set_ylabel('Actual env transition (s)')
    ax.set_title('CostDB predicted vs actual (live transitions)'); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(OUT/'fig2_pred_vs_actual.png',dpi=180); fig.savefig(OUT/'fig2_pred_vs_actual.svg'); plt.close(fig)
# Fig3 ablation bars
abl=S['ablation']
fig,ax=plt.subplots(figsize=(6.4,4))
names=[a['method'] for a in abl]; online=[a['makespan_s'] for a in abl]; total=[a['total_s'] for a in abl]
idx=range(len(abl)); w=0.38
ax.bar([i-w/2 for i in idx],online,w,label='online makespan',color='#1f77b4',alpha=.8)
ax.bar([i+w/2 for i in idx],total,w,label='incl. offline prep',color='#ff7f0e',alpha=.8)
ax.set_xticks(list(idx)); ax.set_xticklabels(names); ax.set_ylabel('seconds'); ax.set_title('Cumulative ablation A0-A3'); ax.legend(); ax.grid(axis='y',alpha=.3)
fig.tight_layout(); fig.savefig(OUT/'fig3_ablation.png',dpi=180); fig.savefig(OUT/'fig3_ablation.svg'); plt.close(fig)
print('figures ok')
