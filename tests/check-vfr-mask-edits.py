"""Swift tracking through a dropped-frame input and cut/rate changes.

Use only synthetic video. An unmasked export is a positive control that the
red marker survived the source encoding and that the pixel test can see it.
"""
import argparse
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REF = importlib.util.spec_from_file_location('fixture', ROOT/'tests/check-fast-mask.py')
motion = importlib.util.module_from_spec(REF)
REF.loader.exec_module(motion)


def probe(path):
    return json.loads(motion.run(
        ['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_streams',
         '-show_entries','frame=best_effort_timestamp:stream=time_base','-of','json',str(path)],
        stdout=sp.PIPE).stdout)


def timestamps(path):
    meta = probe(path)
    unit = Fraction(meta['streams'][0]['time_base'])
    return [f['best_effort_timestamp']*unit for f in meta['frames']]


def render(work, spec, label, fps):
    project, out = work/f'{label}.json', work/f'{label}.mp4'
    project.write_text(json.dumps(spec))
    motion.run([sys.executable,'-B',str(ROOT/'Render/render.py'),'--project',str(project),
                '--output',str(out),'--width',str(motion.W),'--height',str(motion.H),'--fps',str(fps)])
    pixels = motion.run(['ffmpeg','-v','error','-i',str(out),'-an','-f','rawvideo','-pix_fmt','rgb24','-'],
                        stdout=sp.PIPE).stdout
    frames = np.frombuffer(pixels,dtype=np.uint8).reshape(-1,motion.H,motion.W,3)
    return out,frames


def red_frames(frames):
    return np.flatnonzero(((frames[:,:,:,0]>175)&(frames[:,:,:,1]<75)&(frames[:,:,:,2]<75)).any(axis=(1,2))).tolist()


def required_blackout(cuts, track, fps, frame_count):
    # Independent reference: every output frame interval touching a kept
    # part of a source loss must be black. Allow extra safety padding.
    windows=[]
    offset=Fraction(0)
    for a,b,r in cuts:
        a,b,r=map(lambda v:Fraction(str(v)),(a,b,r))
        for g in track['lost']:
            lo=max(a,Fraction(g['start']).limit_denominator(60000))
            hi=min(b,Fraction(g['end']).limit_denominator(60000))
            if lo<hi:
                windows.append((offset+(lo-a)/r,offset+(hi-a)/r))
        offset+=(b-a)/r
    return {i for i in range(frame_count)
            if any(lo<Fraction(i+1,fps) and Fraction(i,fps)<hi for lo,hi in windows)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--tracker',required=True,type=Path)
    args=ap.parse_args()
    with TemporaryDirectory(prefix='stillframe-vfr-edits-') as folder:
        work=Path(folder)
        src=work/'missing-holds.mp4'
        motion.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{motion.W}x{motion.H}',
            '-r','60','-i','-','-vf',"select='not(eq(mod(n+2,11),0))'",'-fps_mode','vfr',
            '-c:v','libx264','-preset','ultrafast','-crf','15','-pix_fmt','yuv420p',str(src)],
            input=b''.join(motion.input_frame(n).tobytes() for n in range(motion.FRAMES)))
        pts=timestamps(src)
        assert pts[0]==0 and pts[-1]==Fraction(107,60)
        assert len(pts)==99
        assert set(b-a for a,b in zip(pts,pts[1:]))=={Fraction(1,60),Fraction(2,60)}
        duration=motion.FRAMES/60
        _,(x,y)=motion.scene(6)
        mask={'start':0,'end':duration,'anchor':.1,'x':x/motion.W,'y':y/motion.H,
              'width':motion.PW/motion.W,'height':motion.PH/motion.H,'kind':'solid','color':'#263655'}
        seed, res=work/'seed.json', work/'track.json'
        seed.write_text(json.dumps(mask))
        motion.run([str(args.tracker.resolve()),'--source',str(src),'--mask',str(seed),'--output',str(res)])
        track=json.loads(res.read_text())
        assert track['keyframes'] and track['lost'], track
        def lost(t):
            return any(g['start']<=t<g['end'] for g in track['lost'])
        # The original loses the target, recovers, and later shows two identical copies.
        assert lost(80/60) and lost(94/60) and not lost(89/60), track['lost']
        # The first case crosses both events; the second cuts tightly around reappearance.
        cases=[
            [(0.113,1.279,1.25),(1.303,1.453,.75),(1.482,1.706,2),(1.717,1.8,1)],
            [(0.05,.433,2.5),(1.253,1.325,1.5),(1.39,1.533,.5),(1.553,1.8,1.5)]
        ]
        style={'padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False}
        for j,cuts in enumerate(cases):
            spec={'screen':src.name,'duration':duration,'style':style,
                  'segments':[{'start':a,'end':b,'rate':r} for a,b,r in cuts],
                  'masks':[{**mask,'tracking':track}]}
            for fps in (30,60):
                out,frames=render(work,spec,f'sensitive-{j}-{fps}',fps)
                red=red_frames(frames)
                assert not red, f'Case {j}, fps {fps}: marker in {red}'
                black=np.flatnonzero(frames[:,20:-20,20:-20,:].mean(axis=(1,2,3))<8).tolist()
                n=round(sum((Fraction(str(b))-Fraction(str(a)))/Fraction(str(r)) for a,b,r in cuts)*fps)
                assert len(frames)==n, (j,fps,len(frames),n)
                assert timestamps(out)==[Fraction(i,fps) for i in range(n)],(j,fps)
                assert 2 < len(black)<n-2, (j,fps,black)
                required=required_blackout(cuts,track,fps,n)
                assert required <= set(black), (j,fps,sorted(required-set(black)))
                _,control=render(work,{**spec,'masks':[]},f'control-{j}-{fps}',fps)
                assert len(red_frames(control))>n//3, (j,fps)
                print(json.dumps({'case':j,'fps':fps,'decodedFrames':n,'blackFrames':len(black),
                                  'controlMarkedFrames':len(red_frames(control)),'leaks':len(red)}),flush=True)


if __name__=='__main__':
    main()
