"""grab.py <folder> name=url ... : save finished generations, a few at a time."""
import sys,pathlib,subprocess;from concurrent.futures import ThreadPoolExecutor
d=pathlib.Path(sys.argv[1]);d.mkdir(parents=True,exist_ok=True)
def f(a):
    n,u=a.split('=',1);p=d/(n+pathlib.Path(u).suffix)
    r=subprocess.run(['curl','-sfL','--retry','3','-o',str(p),u]);return n,r.returncode,p.stat().st_size if p.exists() else 0
print(list(ThreadPoolExecutor(6).map(f,sys.argv[2:])))
