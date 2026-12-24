"""python items_audio.py <folder of takes> : the food fight's own sounds. Cuts the recorded ones and makes the three pickup notes, 48 kHz wavs in world/race/audio."""
import sys,subprocess,pathlib,numpy as np
SRC=pathlib.Path(sys.argv[1]);OUT=pathlib.Path(__file__).resolve().parents[2]/'world/race/audio';R=48000;rng=np.random.default_rng(6)
def load(n): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',str(SRC/(n+'.wav')),'-ac','1','-ar',str(R),'-f','f32le','-'],capture_output=True,check=True).stdout,'f4').astype(float)
def trim(x,th,most):
    i=np.flatnonzero(abs(x)>th*abs(x).max());y=x[max(0,i[0]-200):min(i[-1]+1500,i[0]+int(most*R))].copy();f=int(.06*R);y[-f:]*=np.linspace(1,0,f);return y
def level(x,rms,at=.12):
    """Loudness of the strongest tenth of a second, with the peaks rounded off instead of cut."""
    w=int(at*R);e=np.sqrt(np.convolve(x**2,np.ones(w)/w,'valid').max() if len(x)>w else (x**2).mean());return np.tanh(x*rms/e)
def save(n,x):
    x=x*min(1,.89/abs(x).max());subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(R),'-ac','1','-i','-',str(OUT/(n+'.wav'))],input=(x*32767).astype('<i2').tobytes(),check=True);print(n,'%.2f s, loudest %.2f'%(len(x)/R,abs(x).max()))
def hiss(sec,lo,hi):
    N=int(sec*R);f=np.fft.rfftfreq(N,1/R);y=np.fft.irfft(np.fft.rfft(rng.normal(size=N))*np.exp(-((np.log(f+1)-np.log((lo*hi)**.5))/(.5*np.log(hi/lo)))**2),N);return y/y.std()
z=level(trim(load('schug-jar-smash-and-sizzle'),.01,1.4),.22);N=int(1.5*R);t=np.arange(N)/R;s=np.zeros(N);s[:len(z)]=z[:N];crack=np.repeat(rng.random(N//300+1)**5,300)[:N]
save('Sizzle',s+hiss(1.5,3000,9000)*.075*np.minimum(1,t/.05)*np.exp(-t*2.2)*(.35+1.3*crack))
save('Cough',level(trim(load('cough-man'),.02,1.),.24));save('Rattle',level(trim(load('chickpea-rattle'),.05,1.3),.16,.4));save('Squash',level(trim(load('watermelon-burst'),.03,1.1),.26));save('Slap',level(trim(load('ticket-slap-and-stamp'),.02,.6),.24));save('Shower',level(trim(load('shower-splash'),.05,1.5),.17,.3));save('Bell',level(trim(load('scooter-bell'),.02,.8),.2))
def note(f,L,d,parts=((1,1.),(2,.30),(3.01,.10))): t=np.arange(int(L*R))/R;return sum(a*np.sin(2*np.pi*f*k*t)*np.exp(-t*d*k**.7) for k,a in parts)*np.minimum(1,t*700)
def mix(L,*n):
    x=np.zeros(int(L*R))
    for at,y in n: i=int(at*R);y=y[:len(x)-i];x[i:i+len(y)]+=y
    return x
pop=lambda L=.03:np.sin(2*np.pi*np.cumsum(np.linspace(900,300,int(L*R)))/R)*np.exp(-np.arange(int(L*R))/R*90)
save('Bean',mix(.22,(0,note(698.46,.22,20)*.42),(0,pop()*.3)))
save('Gold',mix(.62,(0,note(1046.5,.5,8)*.30),(.07,note(1318.5,.5,8)*.30),(.14,note(1568,.48,7)*.34)))
save('Full',mix(.9,*[(i*.055,note(f,.6,6)*.24) for i,f in enumerate((698.46,880,1046.5,1396.9,1760))]))
