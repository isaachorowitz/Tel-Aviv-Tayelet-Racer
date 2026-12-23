import runpy,sys,urllib.request as r
i=r.OpenerDirector.__init__
def init(self): i(self); self.addheaders=[('User-agent','Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36')]
r.OpenerDirector.__init__=init
p="/Users/Shared/Epic Games/UE_5.9/Engine/Platforms/Wasm/Build/Tools/deploy/webdoctor.py"; sys.path.insert(0,p.rsplit('/',1)[0]); sys.argv=[p]+sys.argv[1:]; runpy.run_path(p,run_name='__main__')
