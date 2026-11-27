from __future__ import annotations
import gzip, hashlib, json, threading, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UP='https://registry.npmjs.org'
class Stats:
    def __init__(self): self.lock=threading.Lock(); self.tarballs=0; self.metadata=0; self.bytes=0; self.hits=0
    def add(self,**kw):
        with self.lock:
            for k,v in kw.items(): setattr(self,k,getattr(self,k)+v)
class Handler(BaseHTTPRequestHandler):
    proxy=None
    def log_message(self,*a): pass
    def _send(self,data,ctype='application/json',status=200):
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        self._send(b'{}')
    def do_GET(self):
        p=urllib.parse.urlparse(self.path)
        if p.path=='/tarball':
            url=urllib.parse.parse_qs(p.query).get('url',[''])[0]
            if not url.startswith('http'):
                return self._send(b'bad url','text/plain',400)
            data=self.proxy.get_tarball(url)
            if data is None: return self._send(b'not found','text/plain',404)
            return self._send(data,'application/octet-stream')
        upstream=UP+p.path
        try:
            with urllib.request.urlopen(upstream,timeout=60) as r:
                data=r.read(); ctype=r.headers.get('Content-Type','application/json')
        except Exception as e:
            return self._send(json.dumps({'error':str(e)}).encode(),'application/json',502)
        self.proxy.stats.add(metadata=1)
        if 'json' in ctype:
            try:
                obj=json.loads(data)
                def rw(x):
                    if isinstance(x,dict):
                        for k,v in list(x.items()):
                            if k=='tarball' and isinstance(v,str) and v.startswith('http'):
                                x[k]=self.proxy.url+'/tarball?url='+urllib.parse.quote(v,safe='')
                            else: rw(v)
                    elif isinstance(x,list):
                        for v in x: rw(v)
                rw(obj); data=json.dumps(obj).encode(); ctype='application/json'
            except Exception: pass
        return self._send(data,ctype)

class ProxyRegistry:
    def __init__(self,root:Path):
        self.root=root; self.cas=root/'cas'/'blobs'/'sha512'; self.cas.mkdir(parents=True,exist_ok=True)
        self.stats=Stats()
        Handler.proxy=self
        self.httpd=ThreadingHTTPServer(('127.0.0.1',0),Handler); self.port=self.httpd.server_address[1]
        self.url=f'http://127.0.0.1:{self.port}'
        self.thread=threading.Thread(target=self.httpd.serve_forever,daemon=True); self.thread.start()
    def get_tarball(self,url):
        parsed=urllib.parse.urlparse(url); key=hashlib.sha512(url.encode()).hexdigest()
        # canonical cache by URL; dedup by content hash below still possible
        cache=self.root/'tarball-cache'/key
        if cache.exists():
            self.stats.add(hits=1); return cache.read_bytes()
        try:
            with urllib.request.urlopen(url,timeout=120) as r: data=r.read()
        except Exception: return None
        h=hashlib.sha512(data).hexdigest(); blob=self.cas/h
        if not blob.exists(): blob.write_bytes(data)
        cache.parent.mkdir(parents=True,exist_ok=True); cache.write_bytes(data)
        self.stats.add(tarballs=1,bytes=len(data))
        return data
    def rewrite(self,ws:Path):
        # npm/pnpm/yarn-classic/bun read .npmrc; berry needs .yarnrc.yml
        for p in ws.rglob('.npmrc'):
            with open(p,'a') as f: f.write(f'\nregistry={self.url}/\naudit=false\nfund=false\n')
        # monorepo roots may have no .npmrc
        with open(ws/'.npmrc','a') as f: f.write(f'\nregistry={self.url}/\naudit=false\nfund=false\n')
        y=ws/'.yarnrc.yml'
        text=y.read_text() if y.exists() else ''
        if 'npmRegistryServer' not in text:
            y.write_text(text+f'\nnpmRegistryServer: "{self.url}/"\nunsafeHttpWhitelist:\n  - "127.0.0.1"\n')
        # Lockfiles often pin public tarball URLs; rewrite them so npm/yarn-classic
        # actually go through this proxy instead of bypassing it.
        import re
        for lf in ws.rglob('package-lock.json'):
            try: obj=json.loads(lf.read_text())
            except Exception: continue
            def rwlock(x):
                if isinstance(x,dict):
                    for k,v in list(x.items()):
                        if k=='resolved' and isinstance(v,str) and v.startswith('http'):
                            x[k]=self.url+'/tarball?url='+urllib.parse.quote(v,safe='')
                        else: rwlock(v)
                elif isinstance(x,list):
                    for v in x: rwlock(v)
            rwlock(obj); lf.write_text(json.dumps(obj))
        for lf in ws.rglob('yarn.lock'):
            try: text=lf.read_text()
            except Exception: continue
            def repl(m):
                u=m.group(1)
                return 'resolved "'+self.url+'/tarball?url='+urllib.parse.quote(u,safe='')+'"'
            text=re.sub(r'resolved "(https?://[^"#]+(?:#[^"]*)?)"',repl,text)
            lf.write_text(text)
    def close(self): self.httpd.shutdown(); self.httpd.server_close()
