# data only: `bash -n` parses a prefix, nothing is run
import subprocess,glob,os,concurrent.futures as c
def ok(b): return subprocess.run(['bash','-n'],input=b,capture_output=True).returncode==0
def one(f):
    b=open(f,'rb').read(); L=b.split(b'\n'); n=len(L); pos=0; good=0; lens=[]
    step=max(1,len(b)//150); tot=0
    for k in range(step,len(b),step):
        tot+=1; good+=ok(b[:k])
    tail=[x for x in L if x.strip() and not x.strip().startswith(b'#')][-1][:70]
    return os.path.basename(f),len(b),f'{100*good/tot:.0f}% of cuts parse',tail.decode('utf8','replace')
with c.ThreadPoolExecutor(8) as e:
    for x in e.map(one,sorted(glob.glob('inst/*.sh'))): print(*x,sep=' | ')
