"""python audio.py <folder of generated audio> : cut voice lines, make seamless loops, synthesise the four-stroke engine, write 48 kHz wavs to world/race/audio."""
import sys,subprocess,pathlib,numpy as np
SRC=pathlib.Path(sys.argv[1]);OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/audio';OUT.mkdir(parents=True,exist_ok=True);R=48000;rng=np.random.default_rng(4)
def load(n,ch=1):
    b=subprocess.run(['ffmpeg','-v','error','-i',str(SRC/(n+'.mp3')),'-ac',str(ch),'-ar',str(R),'-f','f32le','-'],capture_output=True,check=True).stdout;return np.frombuffer(b,'f4').astype(float).reshape(-1,ch)
def save(n,x,peak=.89,rms=None):
    x=np.atleast_2d(x.T).T if x.ndim==1 else x
    if rms: x=np.tanh(x*rms/(np.sqrt((x**2).mean())+1e-9)*1.0)
    x=x*min(peak/(abs(x).max()+1e-9),1 if rms else 9);b=(np.clip(x,-1,1)*32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(R),'-ac',str(x.shape[1]),'-i','-',str(OUT/(n+'.wav'))],input=b,check=True);print(n,round(len(x)/R,2),'s peak %.2f rms %.3f'%(abs(x).max(),np.sqrt((x**2).mean())))
def loop(x,fade):
    k=int(fade*R);a=np.sqrt(np.linspace(0,1,k))[:,None];y=x[k:].copy();y[-k:]=y[-k:]*np.sqrt(1-a**2)+x[:k]*a;return y
def trim(x,th=.012,pad=.03):
    e=abs(x).max(1);i=np.flatnonzero(e>th*e.max()/.5);k=int(pad*R);y=x[max(0,i[0]-k//3):i[-1]+k].copy();f=int(.02*R);y[-f:]*=np.linspace(1,0,f)[:,None];return y
# Voices: four lines per file, cut at the three longest gaps.
for f in sorted(SRC.glob('voice-*.mp3')):
    x=load(f.stem);w=int(.02*R);n=len(x)//w;e=np.sqrt((x[:n*w].reshape(n,-1)**2).mean(1));q=e<.018*max(e.max()/.35,1);runs=[];s=None
    for i,v in enumerate(list(q)+[False]):
        if v and s is None: s=i
        if not v and s is not None: runs.append((i-s,s,i));s=None
    runs=[r for r in runs if r[1]>5 and r[2]<n-5];cut=sorted(sorted(runs,reverse=True)[:3],key=lambda r:r[1]);ed=[0]+[int((a+b)/2)*w for _,a,b in cut]+[len(x)]
    for k,a,b in zip(('Start','Hit','Ouch','Win'),ed,ed[1:]): save('V_%s_%s'%(f.stem[6:].title(),k),trim(x[a:b]),rms=.17)
for a,b in(('sfx-splat','Splat'),('sfx-bonk','Bonk'),('sfx-boost','Boost'),('sfx-bump','Bump'),('sfx-pickup','Pickup'),('sfx-throw','Throw'),('sfx-shieldpop','ShieldPop'),('sfx-whistle','Whistle'),('sfx-finish','Finish'),('sfx-horn','Horn')):
    if (SRC/(a+'.mp3')).exists(): save(b,trim(load(a),.004))
save('Shield',trim(load('sfx-shieldpop'),.004)[::-1])
save('Crowd',loop(load('sfx-crowd',2),1.5),rms=.14);save('Sea',loop(load('sfx-sea',2),2.),rms=.10);save('Skid',loop(load('sfx-skid')[int(.4*R):int(4.4*R)],.6),rms=.16)
for a,b in(('music-race','Music_Balagan'),('music-menu','Music_Menu'),('music-pure','Music_Pure'),('music-finish','Music_Finish')):
    x=load(a,2);e=np.sqrt((x[:len(x)//4800*4800].reshape(-1,4800*2)**2).mean(1));i=np.flatnonzero(e>.02);x=x[i[0]*4800:(i[-1]+1)*4800];save(b,loop(x,1.2) if b!='Music_Finish' else x,rms=.16)
# Engine: a single-cylinder four-stroke at fixed crank speed. One firing every two turns, exhaust and intake as damped resonances, tiny cycle-to-cycle variation.
def engine(rpm,load_,sec=2.4):
    cyc=120/rpm;n=max(4,round(sec/cyc));N=round(n*cyc*R);x=np.zeros(N);t=np.arange(N)/R
    def ring(at,f,d,a,L=.09):
        k=int(L*R);u=np.arange(k)/R;i=(int(at*R)+np.arange(k))%N;np.add.at(x,i,a*np.exp(-u*d)*np.sin(2*np.pi*f*u))
    for c in range(n):
        j=1+rng.normal()*.05;at=c*cyc+rng.normal()*cyc*.004
        for f,d,a in((92,38,1.),(185,60,.75),(310,95,.5),(620,170,.32),(1180,320,.20),(2350,620,.12)): ring(at,f*(1+.10*(rpm/11800)),d*(.6+rpm/9000),a*j)
        ring(at+cyc*.5,420,240,.18*j);k=int(.004*R);i=(int(at*R)+np.arange(k))%N;np.add.at(x,i,rng.normal(size=k)*np.exp(-np.arange(k)/R*900)*.35*load_)
    f0=rpm/60
    for h,a in((1,.10),(2,.12),(3,.05),(7,.035),(11,.03)): k=round(h*f0*N/R);x+=a*np.sin(2*np.pi*k*np.arange(N)/N+rng.uniform(0,6))
    F=np.fft.rfft(np.tanh(x/np.std(x)*.75));fr=np.fft.rfftfreq(N,1/R);F*=1/(1+(fr/5200)**4)*(fr**2/(fr**2+48**2));return np.fft.irfft(F,N)
for n,rpm,l in(('Engine_Idle',2600,.4),('Engine_Low',5200,.7),('Engine_Mid',8400,.9),('Engine_High',11800,1.)): save(n,engine(rpm,l),rms=.20)
def noise(sec,shape):
    N=int(sec*R);F=np.fft.rfft(rng.normal(size=N));f=np.fft.rfftfreq(N,1/R);return np.fft.irfft(F*shape(f),N)
save('Wind',noise(6,lambda f:1/(1+(f/260)**2)*(f/(f+60))+.03/(1+(f/3500)**2)),rms=.16);save('Rumble',noise(4,lambda f:np.exp(-((f-85)/60)**2)+.12*np.exp(-((f-420)/200)**2)),rms=.18)
def beep(f,L): t=np.arange(int(L*R))/R;return (np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t)+.12*np.sin(6*np.pi*f*t))*np.minimum(1,t*200)*np.exp(-t*(5 if L<.4 else 2.6))
save('Beep',beep(523.25,.35),.6);save('Go',beep(1046.5,.9)+.5*beep(1318.5,.9),.7);t=beep(1900,.06);save('Click',t,.35);save('Tick',beep(1250,.05),.25)
