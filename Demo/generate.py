from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json, subprocess, tempfile
fn='/usr/share/fonts/truetype/dejavu/'
def font(size,bold=False):
  return ImageFont.truetype(fn+('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),size)
frame=Image.new("RGB",(960,540),"#eff4f0")
d=ImageDraw.Draw(frame)
def rect(box,color,r=10):d.rounded_rectangle(box,r,fill=color)
def tx(x,y,s,sz=14,fg='#1c3b33',b=False):d.text((x,y),s,font=font(sz,b),fill=fg)
d.rectangle((0,0,959,539),fill="#f2f6f2")
d.rectangle((0,0,959,49),fill="#fcfffc")
d.line((0,49,960,49),fill="#d8e5df")
for i,col in enumerate(['#e88b7b','#edbb64','#86c1a2']):
 d.ellipse((18+i*18,19,28+i*18,29),fill=col)
tx(82,16,"Fieldnotes",16,b=True); tx(781,18,"LOCAL DEMO WORKSPACE",10,'#517569',True)
d.rectangle((0,50,184,540),fill="#e7efe9")
tx(21,73,"FIELDNOTES STUDIO",11,'#557666',True)
for i,label in enumerate(['Overview','Collections','Recording notes','Preferences']):
 x=19;y=111+i*46
 if i==0:rect((14,y-6,170,y+27),'#d4e9dd',8)
 d.ellipse((x+6,y+4,x+14,y+12),fill='#267255' if i==0 else '#88a699')
 tx(x+23,y,label,13,b=i==0)
tx(213,73,"WORKSPACE / OVERVIEW",11,'#5c786e',True)
tx(213,96,"A quiet place for good ideas.",26,b=True)
tx(213,135,"Synthetic sample  ·  No real recording",12,'#658579')
data=[('Collections','12','#e5f2e9'),('Ideas logged','38','#f0ecdf'),('In progress','04','#e4ecf1')]
for i,(label,num,bg) in enumerate(data):
 x=213+i*235
 rect((x,168,x+219,248),bg,10)
 tx(x+15,185,label,11,'#4a6c5e',True)
 tx(x+15,203,num,24,b=True)
rect((213,265,899,504),'#fcfffc',13)
tx(231,286,"Recent notes",18,b=True)
for y,title,desc,color in [(329,'Outline the launch demo','Sketch the walkthrough before recording.','#2a7a61'),(383,'Collect UI screenshots','Keep neutral examples for the final cut.','#e1a64f'),(437,'Export the first draft','Review zoom framing and caption timing.','#6a95a9')]:
 d.line((230,y-5,878,y-5),fill='#e1e9e3')
 d.ellipse((236,y+11,248,y+23),fill=color)
 tx(263,y+5,title,14,b=True);tx(263,y+25,desc,11,'#628376')
 rect((778,y+7,867,y+30),'#e8f0e9',11);tx(801,y+12,'OPEN',10,'#46695b',True)
output=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as t:
  png=Path(t)/'screen.png'
  frame.save(png)
  subprocess.run(['ffmpeg','-v','error','-y','-loop','1','-i',str(png),'-t','5','-r','30','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(output/'screen.mov')],check=True)
anchors=[(0,.28,.22),(.6,.36,.40),(1.3,.37,.40),(2.0,.48,.55),(2.8,.86,.65),(3.3,.86,.65),(4.6,.69,.77),(5,.69,.77)]
click=[(.9,.36,.40),(3,.86,.65),(4.8,.69,.77)]
ev=[]
for i in range(301):
 t=i/60
 for (at,x,y),(bt,x2,y2) in zip(anchors,anchors[1:]):
  if t<=bt:
   a=min(1,max(0,(t-at)/(bt-at)));a=a*a*(3-2*a)
   ev.append(dict(t=round(t,5),x=round(x+(x2-x)*a,5),y=round(y+(y2-y)*a,5),kind='move')); break
ev += [dict(t=t,x=x,y=y,kind='click') for t,x,y in click]
ev.sort(key=lambda a:a['t'])
(output/'events.json').write_text(json.dumps(dict(width=960,height=540,duration=5,events=ev),separators=(',',':'))+'\n')
