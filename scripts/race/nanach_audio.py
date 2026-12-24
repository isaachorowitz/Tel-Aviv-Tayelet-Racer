"""python nanach_audio.py <folder of recordings> : the Na Nach song, the five words, the van man, the man by the sea and two radio stations.
Everything on the song runs at 140 beats a minute, the same clock the dancers and the kart hop to. Needs numpy, scipy and pyworld."""
import sys,subprocess,pathlib,warnings,numpy as np
warnings.filterwarnings('ignore')
import pyworld as pw
from scipy.signal import butter,sosfiltfilt,fftconvolve
SRC=pathlib.Path(sys.argv[1]);OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/audio';R=48000;BEAT=60/140;BAR=4*BEAT;rng=np.random.default_rng(18)
def load(n,ch=1):
    b=subprocess.run(['ffmpeg','-v','error','-i',str(SRC/(n+'.mp3')),'-ac',str(ch),'-ar',str(R),'-f','f32le','-'],capture_output=True,check=True).stdout;x=np.frombuffer(b,'f4').astype(float).reshape(-1,ch);return x if ch>1 else x[:,0]
def save(n,x,rms=.16,peak=.94):
    x=x if x.ndim==2 else x[:,None];x=np.tanh(x*rms/(np.sqrt((x**2).mean())+1e-9));x*=min(1,peak/abs(x).max())
    subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(R),'-ac',str(x.shape[1]),'-i','-',str(OUT/(n+'.wav'))],input=(x*32767).astype('<i2').tobytes(),check=True);print(n,round(len(x)/R,2),'s rms %.3f'%np.sqrt((x**2).mean()))
def band(x,a,b): return sosfiltfilt(butter(3,(a,b),'band',fs=R,output='sos'),x,axis=0)
def pieces(x,n,floor=.03):
    """Cut a recording at its n-1 longest pauses."""
    w=int(.01*R);k=len(x)//w;e=np.sqrt((x[:k*w].reshape(k,-1)**2).mean(1));q=e<floor*e.max();on=np.flatnonzero(~q);runs=[];s=None
    for i in range(on[0],on[-1]+1):
        if q[i] and s is None: s=i
        if not q[i] and s is not None: runs.append((i-s,s,i));s=None
    cut=sorted(sorted(runs,reverse=True)[:n-1],key=lambda r:r[1]);a=[on[0]]+[r[2] for r in cut];z=[r[1] for r in cut]+[on[-1]+1];r=[]
    for i,j in zip(a,z):
        y=x[max(0,i*w-int(.012*R)):j*w+int(.05*R)].copy();f=int(.03*R);y[-f:]*=np.linspace(1,0,f);r.append(y)
    return r
def hz(m): return 440*2**((m-69)/12)
def sing(x,notes,length,keep=.3,cents=0):
    """Put a shouted word on the tune: same voice, its pitch led to the notes, its length fitted to the beat."""
    f,t=pw.harvest(x,R,f0_floor=90,f0_ceil=520);sp=pw.cheaptrick(x,f,t,R);ap=pw.d4c(x,f,t,R);v=f>0;mid=np.median(f[v]);n=len(f);m=max(8,int(length*200));g=np.linspace(0,n-1,m);i=g.round().astype(int)
    up=min((-12,0,12),key=lambda o:abs(np.log2(hz(np.mean(notes)+o)/mid)));p=np.linspace(0,len(notes),m,endpoint=False).astype(int);want=hz(np.array(notes)[p]+up+cents/100);k=np.hanning(9);want=np.convolve(np.pad(np.log(want),4,'edge'),k/k.sum(),'valid')
    F=np.where(v[i],np.exp(want+keep*np.log(np.maximum(f[i],1)/mid)*.5),0);return pw.synthesize(F,sp[i],ap[i],R)
A,Bb,G,Fs,D,C,Eb=57,58,55,54,50,60,51
TUNE=[[[A],[A],[Bb,A],[G,A],[A,Fs,D]],[[A],[A],[C,Bb],[A,G],[Fs,Eb,D]]];AT=(0,1,2,4,6);LONG=(.85,.85,1.75,1.75,1.7)
GANG=[pieces(load('chant-%d'%i),5) for i in(1,2,3,4)]
def room(sec=.7):
    n=int(sec*R);return np.stack([rng.normal(size=n)*np.exp(-np.arange(n)/R*7) for _ in(0,1)],1)*.035
IR=room()
def put(y,x,at,g=1.,pan=0.):
    i=int(at*R);x=x[:max(0,len(y)-i)];y[i:i+len(x),0]+=x*g*np.sqrt(.5-pan/2);y[i:i+len(x),1]+=x*g*np.sqrt(.5+pan/2)
def norm(x): return x/np.sqrt((x**2).mean())*.1
def crowd(word,verse=0):
    """Eight men on one word: four voices, each doubled a hair later and off to a side."""
    L=LONG[word]*BEAT;y=np.zeros((int((L+.12)*R),2))
    for i,v in enumerate(GANG):
        put(y,norm(sing(v[word],TUNE[verse][word],min(L,len(v[word])/R*1.45),cents=(-6,5,0,8)[i])),(0,.008,.004,.012)[i],1.2,(-.25,.3,0,.1)[i])
        put(y,norm(sing(v[word],TUNE[verse][word],min(L,len(v[word])/R*1.45),cents=(14,-16,12,-11)[i])),(.021,.027,.033,.018)[i],.7,(.8,-.8,-.6,.7)[i])
    return y
def wet(y): return np.stack([fftconvolve(y[:,c],IR[:,c]) for c in(0,1)],1)[:len(y)]+y
WORDS=[[crowd(w,k) for w in range(5)] for k in(0,1)]
def chant(y,bar,k):
    for w in range(5): q=WORDS[k][w];i=int((bar*BAR+AT[w]*BEAT)*R);q=q[:len(y)-i];y[i:i+len(q)]+=q
def pluck(m,sec=.5,bright=.5):
    f=hz(m);t=np.arange(int(sec*R))/R;return sum(bright**h*np.sin(2*np.pi*f*(h+1)*t)*np.exp(-t*(5+3*h)) for h in range(6))*np.minimum(1,t*400)*.3
# The song: 28 bars, cut on the beat so that it loops without a seam.
P=.0356;N=round(28*BAR*R);bed=load('song-instrumental',2);tail=bed[int(P*R)+N:int(P*R)+N+int(.02*R)];bed=bed[int(P*R):int(P*R)+N].copy();h=np.linspace(0,1,len(tail))[:,None];bed[:len(tail)]=bed[:len(tail)]*h+tail*(1-h)
v=np.zeros((N,2))
for bar,k in((0,0),(2,1),(6,0),(12,0),(14,1),(20,0),(22,1),(24,0),(26,1)): chant(v,bar,k)
simcha=pieces(load('voice-simcha'),4,.02);van=pieces(load('voice-megaphone'),4,.02)
put(v,norm(simcha[3]),8*BAR,1.9);put(v,norm(band(van[2],350,4200)),16.5*BAR,2.3)
w=wet(v);w[:int(.5*R)]+=0;e=np.convolve(np.abs(v).max(1),np.ones(2400)/2400,'same');e/=np.percentile(e,95);b=bed-band(bed,500,3200)*(.62*np.clip(e,0,1))[:,None];b*=(1-.22*np.clip(e,0,1))[:,None]
save('NaNach_Song',b/np.sqrt((b**2).mean())*.13+w/np.sqrt((v[np.abs(v).max(1)>.02]**2).mean())*.135,.2)
# Each part of the phrase, sung when its note is caught, with a bell that climbs from one to the next.
for i in range(5):
    y=WORDS[0][i];z=np.zeros((len(y)+int(.35*R),2));z[:len(y)]=y
    for q,n in enumerate((0,7,12)): put(z,pluck((74,75,78,79,81)[i]+n,.5),q*.05,.45,(-.3,0,.3)[q])
    save('NaNach_Word_%d'%i,wet(z),.2)
# All five: a run up the scale and one great clash, laid over the start of the song.
z=np.zeros((int(2.6*R),2));t=np.arange(int(2.2*R))/R
for i,m in enumerate((62,63,66,67,69,70,73,74,78,79,81,82,85,86)): put(z,pluck(m,.7,.6),i*BEAT/8,.8,(-1)**i*.5)
clash=band(rng.normal(size=len(t)),3000,15000)*np.exp(-t*2.6);put(z,clash,BEAT*1.75,.5)
for m in(74,78,81,86): put(z,pluck(m,1.6,.6),BEAT*1.75,.8,(m-80)/8)
save('NaNach_Burst',wet(z),.15)
for n,x in zip(('V_Simcha_Start','V_Simcha_Hit','V_Simcha_Ouch','V_Simcha_Win'),simcha): save(n,x,.17)
def horn(x): x=np.tanh(norm(band(x,420,3600))*14)*.5;return x
for n,x in zip(('Smile','Gift','NoDespair','Bridge'),van): save('NaNach_'+n,horn(x),.17)
sea=[q for i in(1,2) for q in pieces(load('voice-by-the-sea-%d'%i),4,.02)]
for i,x in enumerate(sea): save('NaNach_Sea_%d'%i,x,.17)
# Two stations that are nothing but talk, each over a few bars of its own.
def radio(n,voice,notes,step,bright,every):
    x=band(load(voice),260,4200);L=int((np.ceil((len(x)/R+1.6)/(step*len(notes)))*step*len(notes))*R);y=np.zeros((L,2));k=0
    for i in range(int(round(L/R/step))):
        m=notes[i%len(notes)]
        if m:
            p=pluck(m,.45,bright);s=int(i*step*R);p=np.concatenate([p,np.zeros(max(0,0))]);e=min(len(p),L-s);y[s:s+e]+=p[:e,None]*.5
        if every and i%every==0: s=int(i*step*R);c=band(rng.normal(size=int(.05*R)),4000,12000)*np.exp(-np.arange(int(.05*R))/R*90);y[s:s+len(c)]+=c[:L-s,None]*.25
    put(y,norm(x),.9,3.);save(n,y,.13)
radio('NaNach_Traffic','radio-traffic',(62,0,62,65,62,0,60,0),.18,.35,2);radio('NaNach_Savta','radio-savta',(57,64,64,53,60,60,55,62,62,52,59,59),.34,.25,3)
