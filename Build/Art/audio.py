"""Create the field recording, bronze bell and short interactive sound cues."""
import math
import wave
from pathlib import Path
import numpy as np

root=Path(__file__).resolve().parents[2]/"Saved"/"SourceArt"
root.mkdir(parents=True,exist_ok=True)
rate=24000
random=np.random.default_rng(831)
def write(name,a):
    a=np.asarray(a)
    a=np.clip(a,-.97,.97)
    with wave.open(str(root/(name+".wav")),"wb") as out:
        out.setparams((1,2,rate,0,"NONE","")); out.writeframes((a*32767).astype("<i2").tobytes())
def tone(name,duration,notes,decay,noise=.0,sweep=0):
    t=np.arange(int(rate*duration))/rate
    a=sum(vol*np.sin(2*np.pi*(hz*t+sweep*t*t*.5)) for hz,vol in notes)
    env=np.minimum(t/.014,1)*np.exp(-decay*t)*np.minimum((duration-t)/.05,1)
    write(name,(a+random.normal(0,noise,len(t)))*env)
tone("Bell",5.6,[(146.8,.26),(303,.12),(412,.1),(616,.06),(882,.025)],.75)
tone("Shift",.48,[(240,.14),(495,.1),(1020,.055)],4,.018,1250)
tone("Denied",.20,[(109,.22),(216,.10)],9,.02,-50)
tone("Metal",.5,[(315,.22),(730,.11),(1402,.055)],8,.08)
tone("Hook",.62,[(156,.19),(706,.12)],5,.055,820)
tone("Silk",.75,[(330,.14),(494,.12),(744,.06)],3,.03,250)
tone("Pulse",.42,[(123,.29),(493,.12)],7,.13,-150)
tone("Wave",.59,[(109,.27),(217,.17)],5,.08,-66)
tone("Vent",1.4,[(92,.16),(180,.1)],1.9,.13,48)
tone("Grow",2.2,[(72,.2),(154,.13),(313,.08)],1.1,.11,46)
tone("Strike",.42,[(91,.22),(186,.12)],9,.11,-30)
tone("Hurt",.86,[(72,.22),(91,.13)],4,.09,-20)
tone("Page",.26,[(556,.09),(833,.07)],9,.02,0)
tone("Air",.62,[(440,.045),(661,.025)],4,.015,280)
for name,hz,sweep in [("Spider",620,360),("Hound",108,-40),("Lizard",195,80),("Lion",79,-27)]:
    tone(name,.8,[(hz,.17),(hz*1.53,.1)],1.5,.045,sweep)
for name,seconds in [("IronRain",12),("CloudAir",15)]:
    t=np.arange(rate*seconds)/rate;n=random.normal(0,1,len(t))
    wind=np.convolve(n,np.ones(24)/24,"same")
    if name=="IronRain":
        a=n*.017+wind*.19+.018*np.sin(2*np.pi*60*t)+.009*np.sin(2*np.pi*120*t)
        for _ in range(120):
            j=random.integers(0,len(t)-2000);u=np.arange(1500)/rate
            a[j:j+1500]+=.022*np.sin(2*np.pi*random.uniform(510,1400)*u)*np.exp(-70*u)
    else:
        a=wind*(.19+.06*np.cos(2*np.pi*t/seconds))+.008*np.sin(2*np.pi*147*t)
        for start in [1.7,5.1,10.6,10.98]:
            j=int(start*rate);u=np.arange(5000)/rate
            a[j:j+len(u)]+=.044*np.sin(2*np.pi*(1100*u+1400*u*u))*np.sin(np.pi*u/u[-1])**2
    write(name,a)
with wave.open(str(root/"Recorded.wav"),"rb") as f:
    hz=f.getframerate(); a=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(float)/32768
    if f.getnchannels()>1:a=a.reshape(-1,f.getnchannels()).mean(axis=1)
voice=np.interp(np.arange(int(len(a)*rate/hz))*hz/rate,np.arange(len(a)),a)
voice=voice/(abs(voice).max()+1e-6)*.8
write("Voice",voice)
write("Tail",voice[-int(rate*1.8):])
