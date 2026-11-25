import json, sys, time
sys.path.insert(0,'lib')
from executor import Executor, Task, ROOT
tasks=[Task(instance_id=t['instance_id'],profile_id=t['profile_id'],repo_slug=t['slug'],repo_name=t['repo_name'],
            commit=t['commit'],test_files=t['test_files'],f2p=t['f2p'],patch=t['patch']) for t in json.load(open('input_tasks.json'))['tasks']]
ref={t['instance_id']:t['reference_failures'] for t in json.load(open('input_tasks.json'))['tasks']}
ex=Executor(work_root=ROOT/'work'/'smoke'/'ws', hot_root=ROOT/'work'/'smoke'/'hot')
ex.reset()
seq=[tasks[0],tasks[1],next(t for t in tasks if t.repo_name=='async')]
for i,t in enumerate(seq):
    ws=ex.work_root/f"task{i}"
    t0=time.perf_counter()
    src=ex.materialize_source(t,ws)
    dep,mode=ex.materialize_dependency(t,ws)
    dur,res,_=ex.run_tests(t,ws)
    cl=ex.cleanup()
    total=time.perf_counter()-t0
    fails=sorted(k for k,v in res['tests'].items() if v=='failed')
    print(f"{i} {t.instance_id[-24:]} mode={mode} src={src:.2f} dep={dep:.2f} test={dur:.2f} cleanup={cl:.2f} total={total:.2f} match={fails==ref[t.instance_id]} nfail={len(fails)}")
