"""Verify fast mask following on synthetic 1080p/60 recordings.

Use --dx/--dy to position the same trajectory at different input-pixel
phases before matching; --lossless bypasses lossy compression.
"""
import argparse
import importlib.util, json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
parser.add_argument('--tracker',type=Path,required=True)
parser.add_argument('--dx',choices=[0,1,2],default=0,type=int)
parser.add_argument('--dy',choices=[0,1,2],default=0,type=int)
parser.add_argument('--lossless',action='store_true')
parser.add_argument('--near-decoy',action='store_true')
parser.add_argument('--max-extra-blackouts',type=int,default=0)
args=parser.parse_args()
root=args.root.resolve()
s=importlib.util.spec_from_file_location('fixture',root/'tests/check-fast-mask.py')
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
if args.near_decoy:
    old=m.input_frame
    def draw(n):
        a=old(n)
        if 92<=n<97:
            a[22:22+m.PH,32:32+m.PW]=(43,27,24)
            _,(x,y)=m.scene(n)
            a[y-38:y-38+m.PH,x:x+m.PW]=m.PATCH
        return a
    m.input_frame=draw
# Shift the RGB source by individual high-resolution pixels before RGB→YUV.
def fixture(n):
    a=m.input_frame(n).repeat(4,axis=0).repeat(4,axis=1)
    if args.dx or args.dy:
        frozen=a.copy()
        a[:]=(43,27,24)
        a[args.dy:,args.dx:]=frozen[:a.shape[0]-args.dy,:a.shape[1]-args.dx]
    return a

with TemporaryDirectory(prefix='sf-fast-hd-') as d:
    p=Path(d);src=p/('input.mkv' if args.lossless else 'input.mp4');out=p/'output.mp4';w,h=4*m.W,4*m.H
    codec=(['-c:v','ffv1','-pix_fmt','yuv420p'] if args.lossless else
           ['-c:v','libx264','-threads','4','-preset','veryfast','-crf','22','-pix_fmt','yuv420p'])
    cmd=['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r','60','-i','-']+codec+[str(src)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encode:
        for n in range(m.FRAMES):
            encode.stdin.write(fixture(n).tobytes())
        encode.stdin.close()
        assert encode.wait()==0
    _,(x,y)=m.scene(6)
    mask={'start':0,'end':1.8,'anchor':.1,'x':(4*x+args.dx)/w,'y':(4*y+args.dy)/h,'width':m.PW/m.W,'height':m.PH/m.H,'kind':'solid','color':'#263655'}
    (p/'seed.json').write_text(json.dumps(mask))
    m.run([str(args.tracker.resolve()),'--source',str(src),'--mask',str(p/'seed.json'),'--output',str(p/'track.json')])
    track=json.loads((p/'track.json').read_text())
    print('lost:',track['lost'],flush=True)
    spec={'screen':src.name,'duration':1.8,'segments':[{'start':0,'end':1.8,'rate':1}],'masks':[{**mask,'tracking':track}],'style':{'padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False}}
    (p/'project.json').write_text(json.dumps(spec))
    m.run(['python3','-B',str(root/'Render/render.py'),'--project',str(p/'project.json'),'--output',str(out),'--width',str(w),'--height',str(h),'--fps','60'])
    with subprocess.Popen(['ffmpeg','-v','error','-threads','2','-i',str(out),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE) as proc:
        black=[];leak=[];other=[]
        for n in range(m.FRAMES):
            raw=proc.stdout.read(w*h*3)
            assert len(raw)==w*h*3
            a=np.frombuffer(raw,dtype=np.uint8).reshape(h,w,3)
            if np.max(a[120:888:12,100:1840:12].mean(axis=(0,1))) < 8:
                black.append(n)
            elif np.any((a[:,:,0]>180)&(a[:,:,1]<65)&(a[:,:,2]<65)):
                leak.append(n)
            else:
                _,(x,y)=m.scene(n)
                inside=a[4*y+args.dy+5:4*(y+m.PH)+args.dy-5,4*x+args.dx+5:4*(x+m.PW)+args.dx-5].astype(int)
                if np.abs(inside-(38,54,85)).max()>25:
                    other.append(n)
        assert proc.stdout.read(1)==b'' and not proc.wait()
        print('phase',args.dx,args.dy,'lossless',args.lossless,'near decoy',args.near_decoy,'black',black,'leak',leak,'poor coverage',other,flush=True)
        assert not leak, f'Visible sensitive marker in exported frames: {leak}'
        assert not other, f'Insufficient known-target coverage: {other}'
        assert (set(range(78,83)) | set(range(92,97))) <= set(black)
        extras=set(black) - set(range(77,85)) - set(range(91,99))
        assert len(extras) <= args.max_extra_blackouts, f'Extended fallback during visible movement: {sorted(extras)}'
        assert not {86,87,88,100,101,102} & set(black), 'Failed to recover after loss' 
