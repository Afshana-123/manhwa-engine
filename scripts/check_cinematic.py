import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps, ImageStat, ImageChops

d=Path(sys.argv[1]).resolve()
c=d/'cinematic'
v=d/'Majumbus_Cinematic_Recap.mp4'
p=json.loads(subprocess.check_output([sys.argv[2],'-v','error','-show_streams','-show_format','-of','json',str(v)]))
video,audio,sub=p['streams']
assert (video['width'],video['height'],video['nb_frames'])==(1920,1080,'3834')
assert audio['codec_name']=='aac' and sub['codec_name']=='mov_text'
assert abs(float(video['duration'])-float(audio['duration']))<0.05
board=Image.new('RGB',(1024,620))
draw=ImageDraw.Draw(board)
t=0
import wave,math
for i in range(1,15):
    with wave.open(str(d/f'work/voice-{i}.wav')) as w:
        seconds=(math.ceil(w.getnframes()/(w.getframerate()/30))+9)/30
    sample=c/f'qc-{i}.jpg'
    subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(t+seconds/2),'-i',str(v),'-frames:v','1','-vf','scale=256:144',str(sample)],check=True)
    img=Image.open(sample)
    dist=[]
    for j in range(1,15):
        ref=ImageOps.fit(Image.open(c/f'scene-{j}.png').convert('RGB'),(256,144),centering=(.5,.43))
        dist.append(sum(ImageStat.Stat(ImageChops.difference(img.resize((16,9)),ref.resize((16,9)))).mean))
    assert dist.index(min(dist))+1==i,(i,dist)
    x=(i-1)%4*256;y=(i-1)//4*155
    board.paste(img,(x,y));draw.text((x+4,y+2),str(i),stroke_width=1)
    t+=seconds
board.save(c/'contact.jpg')
(c/'ffprobe.json').write_text(json.dumps(p,indent=2))
print('All 14 decoded midpoint frames match their intended art. Duration',t,'bytes',v.stat().st_size)
