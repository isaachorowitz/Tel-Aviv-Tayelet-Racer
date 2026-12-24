"""python uman_audio.py <folder with niggun-crowd-singing.mp3>: the singing from behind the houses in Uman, as a mono loop with no seam."""
import subprocess,sys
from pathlib import Path
import numpy as np
R=24000;OUT=Path(__file__).resolve().parents[2]/'world/race/uman/audio';OUT.mkdir(parents=True,exist_ok=True)
# It comes over the roofs: no deep bass, soft on top, with the courtyard's echo.
raw=subprocess.run(['ffmpeg','-v','error','-i',str(Path(sys.argv[1])/'niggun-crowd-singing.mp3'),'-af','highpass=f=130,lowpass=f=3400,aecho=0.8:0.7:90|170|290:0.35|0.25|0.18','-ac','1','-ar',str(R),'-f','f32le','-'],capture_output=True,check=True).stdout
x=np.frombuffer(raw,'f4').astype(float);w=R//10;env=np.sqrt(np.convolve(x*x,np.ones(w)/w,'same'));on=np.flatnonzero(env>.35*np.median(env));x=x[on[0]:on[-1]]
# The first verse is four equal phrases and then a breath. The loop is exactly those four, with the echo that rings into the breath laid over the start.
e=np.sqrt(np.convolve(x*x,np.ones(R//50)/(R//50),'same'))[::R//200][:200*18];e=e-e.mean();lag=max(range(200*4,200*5+60),key=lambda k:float(np.dot(e[:-k],e[k:]))/(len(e)-k));N=round(4*lag*R/200)
T=int(1.5*R);loop=x[:N].copy();loop[:T]+=x[N:N+T]*np.linspace(1,0,T)**2;loop*=.8/np.abs(loop).max();print('phrase %.2f s'%(lag/200))
subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(R),'-ac','1','-i','-',str(OUT/'Uman_Niggun.wav')],input=(loop*32767).astype('<i2').tobytes(),check=True);print('Uman_Niggun %.1f s rms %.3f'%(len(loop)/R,np.sqrt((loop**2).mean())))
