from __future__ import annotations
import argparse, json, shutil, statistics, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import joint_lib as J

BASE=J.BASE; RUNS=J.ROOT
def now(): return time.monotonic_ns()
def first_need(tasks):
    out=[]
    for t in tasks:
        p=t['profile']
        if p['profile_id'] not in {x['profile_id'] for x in out}: out.append(p)
    return out

def calibration():
    p=Path('/mnt/Data/xingkun/node-lite/pip_reuse_clean/P2-R/results/P2-R.json')
    d=json.load(open(p)); prep={}; attach=[]; test=[]
    for e in d['events']:
        if e['event']=='view_prepare_end': prep[e['profile']]=e['ms']/1000
    for r in d['records']:
        attach.append(r['attach_ms']/1000); test.append(r['test_ms']/1000)
    cal={'source':str(p),'prep_s':prep,'attach_s':statistics.median(attach),'test_s':statistics.median(test),
         'prep_global_s':statistics.median(list(prep.values()))}
    out=BASE/'calibration'; out.mkdir(exist_ok=True); json.dump(cal,open(out/'costdb.json','w'),indent=1)
    return cal

class Scheduler:
    def __init__(self, pending, prep_est, first_pos, tasks, attach, test, prepare, t0):
        self.pending=list(pending); self.byid={p['profile_id']:p for p in pending}; self.prep_est=prep_est; self.first_pos=first_pos; self.tasks=tasks
        self.attach=attach; self.test=test; self.prepare=prepare; self.t0=t0
        self.views={}; self.futures={}; self.starts={}; self.decisions=[]; self.lock=threading.Condition(); self.stop=False
        self.ex=ThreadPoolExecutor(max_workers=2); self.thread=threading.Thread(target=self.loop,daemon=True); self.thread.start()
    def estimate(self,profile):
        return self.prep_est.get(profile['safe_profile_id'],self.prep_est.get('__global__',30.0))
    def choose(self):
        now=time.monotonic()
        # running remaining
        fin=[]
        for pid,f in self.futures.items():
            rem=max(0.0,self.estimate(self.byid[pid])-(now-self.starts[pid]))
            fin.append(now+rem)
        fin=sorted(fin)
        cands=[p for p in self.pending]
        best=None
        for cand in cands:
            order=[cand]+[p for p in self.pending if p['profile_id']!=cand['profile_id']]
            workers=sorted(fin)
            while len(workers)<2: workers.append(now)
            workers=workers[:2]
            ready={}
            for p in order:
                i=0 if workers[0]<=workers[1] else 1
                ready[p['profile_id']]=workers[i]+self.estimate(p)
                workers[i]=ready[p['profile_id']]
            t=now; wait=0.0
            for task in self.tasks:
                pid=task['profile']['profile_id']
                st=max(t,ready.get(pid,now))
                wait+=max(0.0,st-t); t=st+self.attach+self.test
            item=(wait,self.first_pos.get(cand['profile_id'],999),cand['profile_id'],cand)
            if best is None or item[:3]<best[:3]: best=item
        return best
    def loop(self):
        while True:
            with self.lock:
                while len(self.futures)>=2 and self.pending and not self.stop: self.lock.wait(0.05)
                if self.stop or not self.pending: break
                wait,pos,pid,cand=self.choose()
                self.pending=[p for p in self.pending if p['profile_id']!=pid]
                if self.stop: break
                f=self.ex.submit(self.prepare,cand,True)
                self.futures[pid]=f; self.starts[pid]=time.monotonic()
                self.decisions.append({'ts_s':(time.monotonic_ns()-self.t0)/1e9,'chosen':cand['safe_profile_id'],
                    'predicted_wait_s':wait,'candidates':[p['safe_profile_id'] for p in self.pending]+[cand['safe_profile_id']]})
                f.add_done_callback(lambda fut,pid=pid: self.done(pid,fut))
            time.sleep(0.01)
    def done(self,pid,fut):
        with self.lock:
            try: self.views[pid]=fut.result()[0]
            except Exception: self.views[pid]=None
            self.futures.pop(pid,None); self.lock.notify_all()
    def wait(self,profile):
        pid=profile['profile_id']
        with self.lock:
            while pid not in self.views:
                if pid in self.futures or any(p['profile_id']==pid for p in self.pending):
                    self.lock.wait(0.1)
                else: break
            return self.views.get(pid)
    def close(self):
        with self.lock:
            self.stop=True; self.pending=[]; self.lock.notify_all()
        self.thread.join(timeout=5)
        self.ex.shutdown(wait=True)

def run(method, repeat, tasks, cal):
    root=RUNS/f'{method}-r{repeat}'
    if root.exists(): shutil.rmtree(root)
    root.mkdir(parents=True)
    prep_est={p['safe_profile_id']:cal['prep_s'].get(p['safe_profile_id'],cal['prep_global_s']) for p in J.profiles().values()}
    prep_est['__global__']=cal['prep_global_s']
    t0=now(); events=[]; records=[]; views={}; futures={}; starts={}; decisions=[]; rg=[]; executed=set()
    def ev(kind,**kw): events.append({'ts_ns':now()-t0,'event':kind,**kw})
    def prepare(profile,bg):
        ev('profile_prepare_start',profile=profile['safe_profile_id'],bg=bg)
        t=time.perf_counter(); view,meta=J.prepare(profile,root)
        ev('profile_prepare_end',profile=profile['safe_profile_id'],bg=bg,ms=(time.perf_counter()-t)*1000,ok=meta['ok'],key=meta['key'])
        return view,meta
    def exec_task(task,view,idx):
        pid=task['profile']['profile_id']; seen=pid in executed; executed.add(pid)
        r=J.execute(task,view,root,idx,t0); r['run_id']=method; r['view_hit']=seen
        records.append(r)
    ev('run_start'); order=list(tasks)
    if method=='J0':
        for idx,task in enumerate(order):
            pid=task['profile']['profile_id']
            if pid not in views:
                v,m=prepare(task['profile'],False); views[pid]=v
            exec_task(task,views[pid],idx)
    elif method in ('J1','J2'):
        first=order[0]; v,m=prepare(first['profile'],False); views[first['profile']['profile_id']]=v
        rest=[p for p in first_need(order[1:]) if p['profile_id'] not in views]
        ex=ThreadPoolExecutor(max_workers=2)
        if method=='J2':
            for p in rest:
                keys=J.object_keys(p); rg.append({'profile':p['safe_profile_id'],'keys':keys,'hit':False,
                    'reason':'no matching object in store (W30 search)'})
        for p in rest: futures[p['profile_id']]=ex.submit(prepare,p,True)
        for idx,task in enumerate(order):
            pid=task['profile']['profile_id']
            if pid not in views:
                f=futures.get(pid)
                if f:
                    a=now(); ev('wait_start',profile=task['profile']['safe_profile_id'])
                    v,m=f.result(); ev('wait_end',profile=task['profile']['safe_profile_id'],wait_ms=(now()-a)/1e6)
                    views[pid]=v
                else:
                    v,m=prepare(task['profile'],False); views[pid]=v
            exec_task(task,views[pid],idx)
        ex.shutdown(wait=True)
    else:
        first=order[0]; v,m=prepare(first['profile'],False); views[first['profile']['profile_id']]=v
        rest=[p for p in first_need(order[1:]) if p['profile_id'] not in views]; first_pos={p['profile_id']:i for i,p in enumerate(rest)}
        sch=Scheduler(rest,prep_est,first_pos,order,cal['attach_s'],cal['test_s'],prepare,t0)
        for idx,task in enumerate(order):
            pid=task['profile']['profile_id']
            if pid not in views:
                a=now(); ev('wait_start',profile=task['profile']['safe_profile_id'])
                v=sch.wait(task['profile']); ev('wait_end',profile=task['profile']['safe_profile_id'],wait_ms=(now()-a)/1e6)
                if v is None:
                    v,m=prepare(task['profile'],False)
                views[pid]=v
            exec_task(task,views[pid],idx)
        sch.close(); decisions=sch.decisions
    end=now(); ev('run_end')
    first_exec=min((r['exec_start_ns'] for r in records if r['exec_start_ns']),default=None)
    wait=sum(e.get('wait_ms',0) for e in events if e['event']=='wait_end')/1000
    summary={'run_id':method,'repeat':repeat,'ttfe_s':first_exec/1e9 if first_exec else None,
             'makespan_s':max(r['finished_ns'] for r in records)/1e9,'full_s':(end-t0)/1e9,
             'full_cost_s':(end-t0)/1e9,'prep_s':0.0,'wait_s':wait,
             'view_prepare_s':sum(e.get('ms',0) for e in events if e['event']=='profile_prepare_end')/1000,
             'attach_s':sum(r['attach_ms'] for r in records)/1000,'test_s':sum(r['test_ms'] for r in records)/1000,
             'attempted':len(records),'valid':sum(1 for r in records if r['valid']),
             'view_hits':sum(1 for r in records if r['view_hit']),'decisions':decisions,'rg':rg,
             'records':records,'events':events}
    (root/'results').mkdir(exist_ok=True); json.dump(summary,open(root/'results'/f'{method}.json','w'),indent=1)
    print(method,'r',repeat,'full',round(summary['full_s'],1),'ttfe',round(summary['ttfe_s'],1),'valid',summary['valid'],'wait',round(wait,1),'decisions',len(decisions),flush=True)
    return summary

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--method',required=True,choices=('J0','J1','J2','J3')); ap.add_argument('--repeat',type=int,default=1); ap.add_argument('--tasks',type=int,default=30)
    a=ap.parse_args(); tasks=J.tasks()[:a.tasks]; cal=calibration()
    run(a.method,a.repeat,tasks,cal)
if __name__=='__main__': main()
