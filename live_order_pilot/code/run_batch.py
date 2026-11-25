import argparse, json, shutil, sys, time
from pathlib import Path
sys.path.insert(0,'lib')
from executor import Executor, Task, ROOT
from policies import choose

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--round',type=int,required=True)
    ap.add_argument('--policy',choices=['A','B','C'],required=True)
    ap.add_argument('--out',default='results')
    ap.add_argument('--warmup',action='store_true')
    args=ap.parse_args()

    doc=json.load(open('input_tasks.json')); tasks={t['task_id']:t for t in doc['tasks']}
    stream=json.load(open('input_arrival_stream.json'))['requests']
    costs=json.load(open('input_cost_table.json'))['pairs']
    ref={t['instance_id']:set(t['reference_failures']) for t in doc['tasks']}

    out=Path(args.out); out.mkdir(exist_ok=True)
    batch_dir=ROOT/'work'/f"round{args.round}"; batch_dir.mkdir(parents=True,exist_ok=True)
    ex=Executor(work_root=batch_dir/'ws',hot_root=batch_dir/'hot')
    ex.reset()

    pending=list(stream); last=None; records=[]; decisions=[]
    batch_start=time.perf_counter()
    step=0
    while pending:
        window=pending[:8]
        chosen_req,dec=choose(args.policy,window,last,costs)
        pending.remove(chosen_req)
        t=tasks[chosen_req['task_id']]
        task=Task(instance_id=t['instance_id'],profile_id=t['profile_id'],repo_slug=t['slug'],
                  repo_name=t['repo_name'],commit=t['commit'],test_files=t['test_files'],
                  f2p=t['f2p'],patch=t['patch'])
        ws=ex.work_root/f"task{step:02d}"
        t0=time.perf_counter()
        src=ex.materialize_source(task,ws)
        dep,mode=ex.materialize_dependency(task,ws)
        build=0.0
        test_ms,tres,stdout=ex.run_tests(task,ws)
        fails=set(k for k,v in tres['tests'].items() if v=='failed')
        cleanup=ex.cleanup()
        total=time.perf_counter()-t0
        raw_dir=out/'raw'/('warmup' if args.warmup else f"round{args.round}_{args.policy}")
        raw_dir.mkdir(parents=True,exist_ok=True)
        test_cmd=" ".join(["./node_modules/.bin/mocha",*t['test_files'],"--reporter","json","--timeout","30000","--exit"])
        import hashlib
        (raw_dir/f"step{step:02d}.stdout.json").write_text(stdout)
        (raw_dir/f"step{step:02d}.stderr.txt").write_text(tres.get('stderr_tail',''))
        rec={
            "round":args.round,"policy":args.policy,"step":step,
            "request_id":chosen_req['request_id'],"task_id":chosen_req['task_id'],
            "instance_id":t['instance_id'],"profile_id":t['profile_id'],
            "arrival_index":chosen_req['arrival_index'],"last_profile":dec['last_profile'],
            "decision_reason":dec['reason'],"decision_ms":dec['decision_ms'],
            "dependency_mode":mode,"hot_profile_before":dec['last_profile'],
            "workspace_ms":src*1000,"dependency_ms":dep*1000,"build_ms":build*1000,
            "test_ms":test_ms*1000,"cleanup_ms":cleanup*1000,"total_ms":total*1000,
            "rc":tres['rc'],"failure_count":len(fails),
            "pass_count":tres.get('counts',{}).get('passes'),"pending_count":tres.get('counts',{}).get('pending'),
            "test_command":test_cmd,"stdout_sha256":hashlib.sha256(stdout.encode()).hexdigest(),
            "test_vector_file":f"raw/{raw_dir.name}/step{step:02d}.stdout.json",
            "correct":fails==ref[t['instance_id']],
            "extra_failures":sorted(fails-ref[t['instance_id']])[:5],
            "missing_failures":sorted(ref[t['instance_id']]-fails)[:5],
        }
        records.append(rec); decisions.append(dec)
        last=chosen_req['profile_id']; step+=1
        print(f"{args.policy} step{step:02d} {chosen_req['request_id']} {t['profile_id'].split('/')[1][:16]:16s} {mode:12s} src={src:.2f} dep={dep:.2f} test={test_ms:.2f} total={total:.2f} correct={rec['correct']}",flush=True)
    batch=time.perf_counter()-batch_start
    tag='warmup' if args.warmup else f"round{args.round}_{args.policy}"
    payload={"schema_version":1,"round":args.round,"policy":args.policy,"warmup":args.warmup,
             "batch_wall_ms":batch*1000,"task_count":len(records),"records":records,
             "decisions":decisions,
             "sum_total_ms":sum(r['total_ms'] for r in records),
             "sum_prepare_ms":sum(r['workspace_ms']+r['dependency_ms']+r['build_ms'] for r in records),
             "sum_decision_ms":sum(r['decision_ms'] for r in records),
             "sum_test_ms":sum(r['test_ms'] for r in records),
             "sum_cleanup_ms":sum(r['cleanup_ms'] for r in records),
             "cold_installs":sum(1 for r in records if r['dependency_mode']=='cold_install'),
             "warm_attaches":sum(1 for r in records if r['dependency_mode']=='warm_attach'),
             "correct_count":sum(1 for r in records if r['correct'])}
    json.dump(payload,open(out/f"{tag}.json",'w'),indent=1)
    print(f"BATCH {tag} wall={batch*1000:.0f}ms cold={payload['cold_installs']} warm={payload['warm_attaches']} correct={payload['correct_count']}/{len(records)}")

if __name__=='__main__':
    main()
