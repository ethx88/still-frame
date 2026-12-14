"""Generate and verify an offline tracking/export case for Stillframe.

Requires the same optional OpenCV + NumPy and FFmpeg used for tracking.
`--demo FILE.mp4` also writes a silent, synthetic preview to the given new file.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W,H,FPS,FRAMES = 480,270,30,165
SIZE = (124,43)


def pos(n):
    if n < 50:
        # Internal content moves up; the window frame stays still.
        return (135,150-round(n*.91)), (43,29)
    step=n-50
    # Window and its content move diagonally, preserving the target patch.
    dx=round(min(50,step)*.84)
    dy=round(min(50,step)*.54)
    return (135+dx,105+dy),(43+dx,29+dy)


def image(n):
    (x,y),(wx,wy)=pos(n)
    view=np.full((H,W,3),(38,27,21),np.uint8)
    cv2.rectangle(view,(wx,wy),(wx+353,wy+166),(239,233,221),-1)
    cv2.rectangle(view,(wx,wy),(wx+353,wy+25),(111,81,53),-1)
    for i in range(3):
        cv2.circle(view,(wx+11+i*10,wy+12),3,[(126,130,241),(122,206,248),(151,219,134)][i],-1)
    cv2.putText(view,'FIELDNOTES / SYNTHETIC',(wx+47,wy+16),cv2.FONT_HERSHEY_SIMPLEX,.36,(240,245,255),1,cv2.LINE_AA)
    for k in range(5):
        cv2.line(view,(wx+18,wy+45+k*17),(wx+75+(k%2)*24,wy+45+k*17),(195,172,152),2)
    if not 108<=n<132:
        cv2.rectangle(view,(x,y),(x+SIZE[0]-1,y+SIZE[1]-1),(121,195,149),-1)
        cv2.rectangle(view,(x+3,y+3),(x+9,y+SIZE[1]-4),(71,104,198),-1)
        cv2.circle(view,(x+108,y+9),4,(58,129,72),-1)
        cv2.putText(view,'DEMO-7X4',(x+16,y+28),cv2.FONT_HERSHEY_SIMPLEX,.58,(26,46,55),2,cv2.LINE_AA)
        cv2.line(view,(x+76,y+35),(x+117,y+35),(55,72,61),1)
    else:
        # Distinct occluder. Target vanishes; a false match would be unsafe.
        cv2.rectangle(view,(x-9,y-8),(x+SIZE[0]+15,y+SIZE[1]+8),(52,53,122),-1)
        cv2.putText(view,'OCCLUDED',(x-5,y+22),cv2.FONT_HERSHEY_SIMPLEX,.5,(238,238,248),1)
    label='01 / SCROLL' if n<50 else ('02 / MOVE WINDOW' if n<108 or n>=132 else '03 / OCCLUSION')
    cv2.putText(view,label,(25,247),cv2.FONT_HERSHEY_SIMPLEX,.54,(193,227,184),1,cv2.LINE_AA)
    return view


def make_source(path):
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24',
                           '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264',
                           '-preset','ultrafast','-crf','13','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
    try:
        for n in range(FRAMES):
            proc.stdin.write(image(n).tobytes())
    finally:
        proc.stdin.close()
        if proc.wait()!=0:
            raise RuntimeError('Could not generate test source.')


def lost_at(track,t):
    return any(row['start']<=t<row['end'] for row in track['lost'])


def points_at(track,t):
    candidates=track['keyframes']
    if not candidates:
        return None
    left=next((p for p in reversed(candidates) if p['t']<=t+1e-7),None)
    right=next((p for p in candidates if p['t']>=t-1e-7),None)
    if left is None or right is None:
        p=left or right
        return p['x']*W,p['y']*H
    u=0 if right['t']-left['t']<1e-7 else (t-left['t'])/(right['t']-left['t'])
    return ((left['x']+(right['x']-left['x'])*u)*W,
            (left['y']+(right['y']-left['y'])*u)*H)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--demo',type=Path)
    ap.add_argument('--tracker',type=Path,help='Use a compiled standalone tracker instead of Python/OpenCV.')
    args=ap.parse_args()
    if args.demo and (args.demo.exists() or args.demo.suffix.lower()!='.mp4'):
        ap.error('Demo must be a new .mp4.')
    with TemporaryDirectory(prefix='sf-mask-motion-') as temp:
        work=Path(temp)
        source=work/'screen.mov'
        make_source(source)
        x,y=pos(0)[0]
        mask={'start':0,'end':FRAMES/FPS,'x':x/W,'y':y/H,'width':SIZE[0]/W,'height':SIZE[1]/H,
              'kind':'solid','color':'#283A60'}
        seed=work/'seed.json'; out=work/'tracking.json'
        seed.write_text(json.dumps({**mask,'anchor':.2,'x':pos(6)[0][0]/W,'y':pos(6)[0][1]/H}))
        tracker=[str(args.tracker.absolute())] if args.tracker else [sys.executable,'-B',str(ROOT/'Render/track_mask.py')]
        subprocess.run(tracker+['--source',str(source),'--mask',str(seed),'--output',str(out)],check=True,timeout=90)
        track=json.loads(out.read_text())
        errors=[]
        for n in (0,20,39,54,69,85,100,150):
            t=n/FPS
            if lost_at(track,t):
                raise RuntimeError(f'Visible target unexpectedly lost at {t:.3f}s.')
            p=points_at(track,t); truth=pos(n)[0]
            if p is None:
                raise RuntimeError('No tracked keyframes.')
            errors.append(max(abs(p[0]-truth[0]),abs(p[1]-truth[1])))
        if max(errors)>6:
            raise RuntimeError(f'Track drifted from known target: {errors}')
        for n in (112,121,128):
            if not lost_at(track,n/FPS):
                raise RuntimeError(f'Occlusion incorrectly reported tracked at {n/FPS:.3f}s.')
        spec={'screen':source.name,'duration':FRAMES/FPS,
              'segments':[{'start':0,'end':FRAMES/FPS,'rate':1}],
              'masks':[{**mask,'tracking':track}],
              'style':{'padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False}}
        project=work/'project.json'; project.write_text(json.dumps(spec))
        outfile=work/'moving-mask.mp4'
        subprocess.run([sys.executable,'-B',str(ROOT/'Render/render.py'),'--project',str(project),
                        '--output',str(outfile),'--width',str(W),'--height',str(H),'--fps',str(FPS)],check=True)
        rgb=subprocess.check_output(['ffmpeg','-v','error','-i',str(outfile),'-f','rawvideo','-pix_fmt','rgb24','-'])
        frames=np.frombuffer(rgb,dtype=np.uint8).reshape(-1,H,W,3)
        cover=np.asarray([0x28,0x3a,0x60])
        for n in (20,58,93,147):
            x,y=pos(n)[0]
            mid=frames[n,y+6:y+SIZE[1]-6,x+8:x+SIZE[0]-8]
            if float(np.max(np.abs(mid.astype(int)-cover)))>28:
                raise RuntimeError(f'Rendered mask failed to cover frame {n}.')
        for n in (112,121,128):
            if float(frames[n,35:230,35:440].std(axis=(0,1)).mean())>3.0:
                raise RuntimeError(f'Fallback screen was not opaque in frame {n}.')
        print(json.dumps({'maximumTestedDriftPx':round(max(errors),2),'keyframes':len(track['keyframes']),
                          'lostIntervals':track['lost'],'exportedFrames':len(frames)}))
        if args.demo:
            # This is synthetic only: unmasked reference on the left.
            subprocess.run(['ffmpeg','-v','error','-n','-i',str(source),'-i',str(outfile),
                            '-filter_complex','hstack=inputs=2:shortest=1',
                            '-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',
                            str(args.demo.absolute())],check=True,timeout=60)


if __name__=='__main__':
    main()
