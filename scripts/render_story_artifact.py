"""Render a session-authored story artifact with measured SAPI cue durations."""
import hashlib
import json
import math
import subprocess
import sys
import textwrap
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

d = Path(sys.argv[1]).resolve()
w = d / "work"
a = json.loads((d / "story_analysis.json").read_text(encoding="utf8"))
assert hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest() == a["sha256"]
events = a["events"]
assert sorted(set(e["page"] for e in events)) == list(range(1, 6))
def ff(*args):
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y",*map(str,args)],check=True,cwd=w)

def stamp(sec):
    t = round(sec*1000)
    return f"{t//3600000:02}:{t//60000%60:02}:{t//1000%60:02},{t%1000:03}"

font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",38)
label = ImageFont.truetype("C:/Windows/Fonts/georgia.ttf",27)
audio, cues, clips = [], [], []
frames = 0
prev = None
for e in events:
    i = e["id"]
    with wave.open(str(w/f"voice-{i}.wav")) as f:
        sr = f.getframerate()
        assert f.getsampwidth()==2 and f.getnchannels()==1 and sr%30==0
        samples = np.frombuffer(f.readframes(f.getnframes()),dtype="<i2")
    assert np.max(np.abs(samples.astype(float)))>800
    n = math.ceil(len(samples)/(sr/30))+9
    audio.append(np.pad(samples,(0,n*(sr//30)-len(samples))))
    start = frames/30
    cues.append(f"{i}\n{stamp(start)} --> {stamp(start+len(samples)/sr)}\n"+textwrap.fill(e["narration"],70))
    frames += n
    pic = Image.open(w/f"page-{e['page']}.jpg").convert("RGB").crop(e["crop"])
    bg = ImageOps.fit(pic,(1920,1080)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg,Image.new("RGB",bg.size,(14,18,25)),0.62)
    panel = ImageOps.contain(pic,(1770,842),Image.Resampling.LANCZOS)
    bg.paste(panel,((1920-panel.width)//2,64+(842-panel.height)//2))
    draw=ImageDraw.Draw(bg)
    draw.text((64,16),f"MAJUMBUS   /   {e['page']:02} ",font=label,fill="#efe3be")
    lines=textwrap.wrap(e["narration"],78)
    for j,line in enumerate(lines):
        draw.text((960,980+(j-(len(lines)-1)/2)*43),line,font=font,fill="white",anchor="mm",stroke_width=1,stroke_fill="#17171a")
    plate=w/f"plate-{i}.jpg"
    bg.save(plate,quality=94)
    motion=f"zoompan=z='1+0.012*on/{n}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s=1920x1080:fps=30"
    args=["-i",plate]
    if prev:
        args+=["-i",prev,"-filter_complex",f"[0:v]{motion}[v];[1:v]format=yuva420p,loop=loop=10:size=1:start=0,setpts=N/(30*TB),fade=t=out:st=0:d=0.27:alpha=1[p];[v][p]overlay=eof_action=pass"]
    else:
        args+=["-vf",motion]
    clip=f"shot-{i}.mp4"
    ff(*args,"-frames:v",n,"-c:v","libx264","-threads","4","-preset","ultrafast","-crf","20","-pix_fmt","yuv420p",clip)
    clips.append(f"file '{clip}'")
    prev=plate
    print(f"Rendered shot {i}",flush=True)

voice=np.concatenate(audio)
def wav(path,samples):
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,sr,0,"NONE","not compressed"))
        f.writeframes(samples.astype("<i2").tobytes())
wav(d/"narration.wav",voice)
(d/"subtitles.srt").write_text("\n\n".join(cues)+"\n",encoding="utf8")
(w/"shots.txt").write_text("\n".join(clips),encoding="ascii")
# Original minor-key string pad and plucked arpeggio. Keep ample speech headroom.
t=np.arange(len(voice))/sr
root=np.select([(t//4)%4==k for k in range(3)],[146.832,116.541,130.813],default=110.)
phase=2*np.pi*np.cumsum(root)/sr
pad=sum(np.sin(phase*h)*v for h,v in [(1,.45),(1.5,.25),(2,.15)])
pluck=np.sin(phase*np.choose((t//1%4).astype(int),[2.,3.,2.3784,3.]))*np.exp(-4*(t%1))
music=(pad+.35*pluck)*np.minimum(1,t/2)*np.minimum(1,(t[-1]-t)/3)
wav(w/"score.wav",music*800)
ff("-f","concat","-safe","1","-i","shots.txt","-i",d/"narration.wav","-i","score.wav","-filter_complex","[1:a]volume=1.1[v];[v][2:a]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]","-map","0:v","-map","[a]","-c:v","copy","-c:a","aac","-ar",48000,"-ac",2,"-b:a","160k","-movflags","+faststart",d/"Majumbus_Manhwa_Recap.mp4")
