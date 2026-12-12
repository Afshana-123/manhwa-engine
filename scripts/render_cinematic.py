"""Compose generated scene art to a recorded single-narrator timeline."""
import json
import math
import random
import subprocess
import sys
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

d = Path(sys.argv[1]).resolve()
c = d / "cinematic"
def ff(*args):
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y",*map(str,args)],cwd=c,check=True)

story = json.loads((d/"story_analysis.json").read_text(encoding="utf8"))
cast = Image.open(c/"cast.png")
for k,name in enumerate(["traveler","Thora","guide","Junko"]):
    cast.crop((cast.width*k//4,0,cast.width*(k+1)//4,cast.height)).save(c/f"ref-{name}.png")
rng=random.Random(113)
snow=Image.new("RGBA",(2140,1400))
pen=ImageDraw.Draw(snow)
for _ in range(850):
    x,y=rng.randrange(2140),rng.randrange(1400)
    r=rng.choice([1,1,2,3])
    pen.ellipse((x,y,x+r*2,y+r*2), fill=(222,233,249,rng.randrange(35,120)))
snow.filter(ImageFilter.GaussianBlur(.7)).save(c/"flakes.png")
shots=[]
for e in story["events"]:
    i=e["id"]
    shot=f"motion-{i:02}.mp4"
    shots.append(f"file '{shot}'")
    if len(sys.argv)>2 and i not in {int(v) for v in sys.argv[2:]}:
        continue
    with wave.open(str(d/f"work/voice-{i}.wav")) as f:
        n=math.ceil(f.getnframes()/(f.getframerate()/30))+9
    pic=ImageOps.fit(Image.open(c/f"scene-{i}.png").convert("RGB"),(2304,1296),centering=(.5,.43))
    pic.save(c/"plate.jpg",quality=96)
    cam=f"[0:v]zoompan=z='1.03+0.045*on/{n}':x='(iw-iw/zoom)*({0.2 if i%2 else 0.8}+{0.5 if i%2 else -0.5}*on/{n})':y='(ih-ih/zoom)*0.45':d={n}:s=1920x1080:fps=30"
    args=["-i","plate.jpg"]
    if i not in (1,2,12):
        args+=["-loop","1","-framerate","30","-i","flakes.png"]
        cam+=f"[cam];[cam][1:v]overlay=x='-190+15*t':y='-300+23*t'"
    if i>1:
        idx=len([v for v in args if v=="-i"])
        args+=["-i","previous.jpg"]
        cam+=f"[base];[{idx}:v]format=yuva420p,loop=loop=12:size=1:start=0,setpts=N/(30*TB),fade=t=out:st=0:d=0.36:alpha=1[p];[base][p]overlay=eof_action=pass"
    if i>1:
        ff("-sseof","-0.04","-i",f"motion-{i-1:02}.mp4","-frames:v",1,"previous.jpg")
    ff(*args,"-filter_complex",cam,"-frames:v",n,"-c:v","libx264","-threads",4,"-crf",19,"-preset","veryfast","-pix_fmt","yuv420p",shot)
(c/"cuts.txt").write_text("\n".join(shots),encoding="ascii")
temp=d/"Majumbus_Cinematic_Recap.partial.mp4"
ff("-f","concat","-safe",1,"-i","cuts.txt","-i",d/"Majumbus_Manhwa_Recap.mp4","-i",d/"subtitles.srt","-map","0:v","-map","1:a:0","-map","2:s","-c:v","copy","-c:a","copy","-c:s","mov_text","-disposition:s:0","default","-metadata:s:s:0","language=eng","-movflags","+faststart",temp)
ff("-xerror","-i",temp,"-map","0:v","-map","0:a","-f","null","NUL")
temp.replace(d/"Majumbus_Cinematic_Recap.mp4")
