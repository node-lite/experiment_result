import hashlib, json, shutil, tempfile, threading, time
from pathlib import Path
B=Path('/mnt/Data/xingkun/node-lite/joint_pilot'); SRC=Path('/mnt/Data/xingkun/node-lite/ctdp_only/sources/axios__axios.ef36347f')
def key(d:Path):
    pj=hashlib.sha256((d/'package.json').read_bytes()).hexdigest()
    lk=hashlib.sha256((d/'package-lock.json').read_bytes()).hexdigest()
    raw='|'.join(['npm','18','.','npm',pj,lk,'npm install'])
    return hashlib.sha256(raw.encode()).hexdigest()[:16]
out=[]
with tempfile.TemporaryDirectory(dir=B) as td:
    d=Path(td)/'src'; shutil.copytree(SRC,d)
    k0=key(d)
    # 1 lock change
    with open(d/'package-lock.json','a') as f: f.write('\n')
    k1=key(d); out.append({'test':'lock_change_invalidates','before':k0,'after':k1,'pass':k1!=k0})
    # 2 manifest change
    with open(d/'package.json','a') as f: f.write('\n')
    k2=key(d); out.append({'test':'manifest_change_invalidates','before':k1,'after':k2,'pass':k2!=k1})
class Store:
    def __init__(self): self.lock=threading.Lock(); self.objects={}; self.building={}; self.builds=0
    def get(self,k,builder):
        with self.lock:
            if k in self.objects: return self.objects[k]
            if k in self.building:
                ev=self.building[k]; self.lock.release(); ev.wait(); self.lock.acquire(); return self.objects.get(k)
            ev=threading.Event(); self.building[k]=ev
        try:
            val=builder()
        except Exception:
            with self.lock:
                self.building.pop(k,None); ev.set()
            raise
        with self.lock:
            self.objects[k]=val; self.builds+=1; self.building.pop(k,None); ev.set()
        return val
# 3 concurrent same key
st=Store(); barrier=threading.Barrier(2); vals=[]
def worker():
    barrier.wait(); vals.append(st.get('K',lambda:(time.sleep(0.2),'v')[1]))
ts=[threading.Thread(target=worker) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
out.append({'test':'same_key_single_publish','builds':st.builds,'values':vals,'pass':st.builds==1 and vals==['v','v']})
# 4 failed then retry
st2=Store(); calls=[]
def fail(): calls.append('fail'); raise RuntimeError('simulated')
def ok(): calls.append('ok'); return 'ok'
try: st2.get('F',fail)
except RuntimeError: pass
left=st2.objects.get('F'); st2.get('F',ok)
out.append({'test':'failed_build_clean_retry','first_clean':left is None,'calls':calls,'final':st2.objects.get('F'),'pass':left is None and calls==['fail','ok'] and st2.objects.get('F')=='ok'})
(B/'correctness').mkdir(exist_ok=True)
json.dump(out,open(B/'correctness'/'specials.json','w'),indent=1)
print(json.dumps(out,indent=1))
