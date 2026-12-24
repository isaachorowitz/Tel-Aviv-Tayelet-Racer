"""python nanach_song.py <recording> <its singing alone> : the song of the van, the radio and a kart in full Na Nach.
The recording is a live band at King David's Tomb (CREDITS.md). It is played by people, so its beats wander: they are found, and each bar is
stretched to exactly 140 beats a minute, the clock the dancers and the kart hop to, at the same pitch. The cut is 32 bars, from the first
"Nachman Me'uman", and it loops without a seam. Needs numpy and the rubberband command."""
import subprocess,sys,tempfile,pathlib,numpy as np
R=48000;BEAT=60/140;FIRST,LAST=53,181;OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/audio/NaNach_Song.wav'
def load(p,ch,r): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-ac',str(ch),'-ar',str(r),'-f','f32le','-'],capture_output=True,check=True).stdout,'f4').astype(float).reshape(-1,ch)
def wav(p,x): subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(R),'-ac','2','-i','-','-c:a','pcm_f32le',str(p)],input=x.astype('<f4').tobytes(),check=True)
def beats(x,r=22050,h=128,n=1024):
    """The beats of the band, in seconds: the path from one bass drum to the next that keeps closest to 132.5 a minute. The drum only: the accordion plays between the beats and would pull it half a beat off."""
    k=(len(x)-n)//h;S=np.log1p(50*np.abs(np.fft.rfft(np.stack([x[i*h:i*h+n]*np.hanning(n) for i in range(k)]),axis=1)[:,1:6]));o=np.maximum(np.diff(S,axis=0,prepend=S[:1]),0).mean(1);o-=np.convolve(o,np.ones(172)/172,'same');o/=o.std()
    p=60/132.5*r/h;D=np.full(k,-1e9);B=np.full(k,-1);D[:int(p)]=o[:int(p)];lag=np.arange(int(p*.9),int(p*1.1)+1);pen=-10000*np.log(lag/p)**2
    for i in range(int(p),k): j=i-lag;s=np.where(j>=0,D[np.maximum(j,0)]+pen,-1e9);m=s.argmax();D[i]=o[i]+s[m];B[i]=i-lag[m]
    i=k-int(p)+D[k-int(p):].argmax();b=[]
    while i>=0: b.append(i);i=B[i]
    return (np.array(b[::-1])*h+n/2)/r
x,v=(load(p,2,R) for p in sys.argv[1:3]);n=min(len(x),len(v));b=beats(load(sys.argv[1],1,22050)[:,0] if len(sys.argv)<4 else load(sys.argv[3],1,22050)[:,0])
y=x[:n]+.45*v[:n]   # the crowd a little further forward, so that the words come through
a,z=FIRST-4,LAST+4;s=int(b[a]*R);y=y[s:int(b[z]*R)]
with tempfile.TemporaryDirectory() as t:
    t=pathlib.Path(t);wav(t/'in.wav',y);(t/'map').write_text('\n'.join(f'{int(b[k]*R)-s} {round((k-a)*BEAT*R)}' for k in range(a+4,z-3,4)))
    subprocess.run(['rubberband','-q','-3','--timemap',t/'map','-t',repr((z-a)*BEAT*R/len(y)),t/'in.wav',t/'out.wav'],check=True,stderr=subprocess.DEVNULL);y=load(t/'out.wav',2,R)
i=round(4*BEAT*R);N=round((LAST-FIRST)*BEAT*R);f=int(.03*R);h=np.linspace(0,1,f)[:,None];q=y[i:i+N].copy();q[-f:]=q[-f:]*(1-h)+y[i-f:i]*h   # its last moment runs into its first
q=q-np.array([np.convolve(q[:,c],np.ones(960)/960,'same') for c in(0,1)]).T*.85   # a phone hears the room rumble
q=np.tanh(q*.185/np.sqrt((q**2).mean()));q*=min(1,.94/abs(q).max())
subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(R),'-ac','2','-i','-',str(OUT)],input=(q*32767).astype('<i2').tobytes(),check=True);print(OUT.name,round(N/R,2),'s')
