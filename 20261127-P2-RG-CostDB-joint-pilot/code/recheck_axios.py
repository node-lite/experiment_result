import json, shutil, sys, time
from pathlib import Path
sys.path.insert(0,'.')
import joint_lib as J
sys.path.insert(0,'/mnt/Data/xingkun/node-lite/rg_cdb/code')
import task_runner as T
B=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); root=B/'recheck'/'axios'; shutil.rmtree(root,ignore_errors=True); root.mkdir(parents=True)
tasks=J.tasks(); task=next(t for t in tasks if 'mjf5cz7g' in t['instance_id'])
view,meta=J.prepare(task['profile'],root)
out=[]
for i in range(3):
    ws=root/'work'/str(i); shutil.copytree(J.V.SOURCE/task['profile']['safe_profile_id'],ws)
    J.V.attach(task['profile'],ws,view)
    ap=T.apply_patch(ws,task['patch'])
    test,rc,fails,passes,stderr=T.run_tests(task['profile'],task,ws)
    out.append({'i':i,'ready':ap.returncode==0,'rc':rc,'fails':fails,'passes':passes,'n':len(fails),'test_ms':test})
    shutil.rmtree(ws,ignore_errors=True)
print(json.dumps(out,indent=1))
json.dump(out,open(root/'recheck.json','w'),indent=1)
