import json, os, platform, shutil, subprocess, hashlib
from pathlib import Path
ROOT=Path('.').resolve()
def sh(cmd):
    try: return subprocess.run(cmd,shell=True,capture_output=True,text=True,timeout=20).stdout.strip()
    except Exception as e: return f"error: {e}"
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
repos={}
for name in ('CTDP','NodeLite-Schduler','experiment_result'):
    base=Path('/mnt/Data/xingkun/node-lite')/name
    repos[name]={"head":sh(f"git -C {base} rev-parse HEAD"),"branch":sh(f"git -C {base} rev-parse --abbrev-ref HEAD"),
                 "dirty":sh(f"git -C {base} status --porcelain")[:200]}
env={
 "captured_at":sh("date -Iseconds"),
 "hostname":platform.node(),
 "cpu_count":os.cpu_count(),
 "cpu_model":sh("lscpu | grep 'Model name' | head -1").split(':',1)[-1].strip(),
 "memory_total_kb":int(sh("grep MemTotal /proc/meminfo").split()[1]),
 "disk":sh(f"df -h {ROOT} | tail -1"),
 "kernel":platform.release(),
 "python":platform.python_version(),
 "node_default":sh("node -v"),
 "npm_default":sh("npm -v"),
 "pilot_node":sh(f"{ROOT}/toolchain/node-v18.20.8-linux-x64/bin/node -v"),
 "pilot_npm":sh(f"{ROOT}/toolchain/node-v18.20.8-linux-x64/bin/npm -v"),
 "docker_daemon":sh("docker ps 2>&1 | head -2"),
 "unshare_mount":sh("unshare --mount true 2>&1"),
 "npm_cache":str(ROOT/'cache'/'npm'),
 "npm_cache_bytes":int(sh(f"du -sb {ROOT/'cache'/'npm'} 2>/dev/null | cut -f1") or 0),
 "repos":repos,
 "datasets":[
   {"name":"SWE-bench/SWE-smith-js","url":"https://huggingface.co/datasets/SWE-bench/SWE-smith-js","file":"data/smith_js/train.parquet","sha256":sha('data/smith_js/train.parquet'),"rows":6073,"matched_to_64_profiles":6073},
   {"name":"SWE-bench/SWE-smith-ts","url":"https://huggingface.co/datasets/SWE-bench/SWE-smith-ts","file":"data/smith_ts/train.parquet","sha256":sha('data/smith_ts/train.parquet'),"rows":5032,"matched_to_64_profiles":5032},
 ],
 "cost_table_source":"experiment_result/phase4/all_pair_predictions.csv",
 "cost_table_environment":"env:7a9cda66bc6b151a7886 (hydu8x5090gpu, from NodeLite-Schduler/out/measurement_environment.json)",
 "network_policy":"npm install --offline; no external package downloads during batches",
 "isolation":"direct host process; no container / namespace (unshare denied)",
}
json.dump(env,open('environment.json','w'),indent=1)
print(json.dumps({k:env[k] for k in ('hostname','cpu_count','memory_total_kb','disk','pilot_node','docker_daemon','unshare_mount')},indent=1))
