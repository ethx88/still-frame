"""Exercise fast scroll/drag, ambiguity, and fail-closed export at 60 fps.

Only the test fixture uses NumPy and OpenCV. The Swift executable doesn't.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS, FRAMES = 480, 270, 60, 108
PW, PH = 98, 34
PATCH = np.full((PH, PW, 3), (103, 211, 125), np.uint8)
cv2.rectangle(PATCH, (3, 3), (14, 30), (11, 9, 249), -1)
cv2.putText(PATCH, 'DEMO-7X4', (18, 22), cv2.FONT_HERSHEY_SIMPLEX, .56, (22, 35, 53), 2)
cv2.line(PATCH, (70, 28), (92, 28), (46, 83, 122), 2)


def scene(n):
    # Internal scroll reverses rapidly; then the entire window translates in
    # two axes. No mouse metadata: the masks must follow the recorded pixels.
    if n < 44:
        offs = (0, 24, 48, 72, 96, 72, 48, 24)[(max(0, n-11)) % 8]
        return (34, 32), (116, 148-offs)
    i = min(n-44, 35)
    j = (0, 46, 92, 138, 92, 46)[i % 6]
    k = (0, 16, 32, 48, 32, 16)[i % 6]
    return (34+j, 32+k), (116+j, 124+k)


def input_frame(n):
    (wx, wy), (x, y) = scene(n)
    img = np.full((H, W, 3), (43, 27, 24), np.uint8)
    cv2.rectangle(img, (wx, wy), (wx+277, wy+171), (217, 226, 235), -1)
    cv2.rectangle(img, (wx, wy), (wx+277, wy+18), (114, 87, 63), -1)
    for i in range(7):
        cv2.line(img, (wx+12, wy+30+i*15), (wx+64, wy+30+i*15), (161, 175, 181), 2)
    if not 78 <= n < 83:
        img[y:y+PH, x:x+PW] = PATCH
    if 92 <= n < 97:
        img[22:22+PH, 32:32+PW] = PATCH  # competing identical visual target
    return img


def run(args, **kwargs):
    return subprocess.run(args, check=True, timeout=90, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tracker', required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='sf-fast-mask-') as temp:
        work = Path(temp)
        src = work/'scroll-drag.mp4'
        run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}',
             '-r',str(FPS),'-i','-','-c:v','libx264','-preset','ultrafast','-crf','13',
             '-pix_fmt','yuv420p',str(src)], input=b''.join(input_frame(n).tobytes() for n in range(FRAMES)))
        _, (x, y) = scene(6)
        mask = {'start':0,'end':FRAMES/FPS,'anchor':6/FPS,'x':x/W,'y':y/H,
                'width':PW/W,'height':PH/H,'kind':'solid','color':'#263655'}
        seed, trackfile = work/'seed.json', work/'track.json'
        seed.write_text(json.dumps(mask))
        run([str(args.tracker.resolve()),'--source',str(src),'--mask',str(seed),'--output',str(trackfile)])
        track = json.loads(trackfile.read_text())
        spec = {'screen':src.name,'duration':FRAMES/FPS,
                'segments':[{'start':0,'end':FRAMES/FPS,'rate':1}],
                'masks':[{**mask,'tracking':track}],
                'style':{'padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False}}
        project, out = work/'project.json', work/'output.mp4'
        project.write_text(json.dumps(spec))
        run([sys.executable,'-B',str(ROOT/'Render/render.py'),'--project',str(project),
             '--output',str(out),'--width',str(W),'--height',str(H),'--fps',str(FPS)])
        raw = run(['ffmpeg','-v','error','-i',str(out),'-f','rawvideo','-pix_fmt','rgb24','-'],
                  stdout=subprocess.PIPE).stdout
        frames = np.frombuffer(raw,dtype=np.uint8).reshape(-1,H,W,3)
        black = {n for n, f in enumerate(frames) if max(f[25:222,25:460].mean(axis=(0,1))) < 8}
        danger = {n for n, f in enumerate(frames)
                  if np.any((f[:,:,0]>180)&(f[:,:,1]<65)&(f[:,:,2]<65))}
        print(json.dumps({'frames':len(frames),'blackFrames':sorted(black),'leakFrames':sorted(danger),
                          'lostIntervals':track['lost']},separators=(',',':')))
        assert len(frames)==FRAMES, len(frames)
        assert not danger, f'Synthetic red marker leaked in: {sorted(danger)}'
        assert set(range(78,83)) | set(range(92,97)) <= black, black
        assert not (set(range(10,76)) & black), 'Blackout during clearly visible fast movement'
        assert not {86,87,88,100,101,102} & black, 'Failed to reacquire'
        cover = np.array([0x26,0x36,0x55])
        for n, frame in enumerate(frames):
            if n in black:
                continue
            _, (x, y) = scene(n)
            inside = frame[y+5:y+PH-5,x+5:x+PW-5].astype(int)
            assert int(np.abs(inside-cover).max()) <= 25, f'Mask did not follow frame {n}'
        timing = json.loads(run(
            ['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_streams',
             '-show_entries','frame=best_effort_timestamp:stream=time_base','-of','json',str(out)],
            stdout=subprocess.PIPE).stdout)
        clock = Fraction(timing['streams'][0]['time_base'])
        assert [clock*f['best_effort_timestamp'] for f in timing['frames']] == [
            Fraction(n,FPS) for n in range(FRAMES)], 'Encoded output is not frame-exact at 60 fps'

        # The same path drives highlight: follow motion, disappear when
        # uncertain, but do not black out the underlying image.
        spec['masks'][0].update(kind='highlight', strength=1, color='#FF00FF')
        project.write_text(json.dumps(spec))
        hi = work/'highlight.mp4'
        run([sys.executable,'-B',str(ROOT/'Render/render.py'),'--project',str(project),
             '--output',str(hi),'--width',str(W),'--height',str(H),'--fps',str(FPS)])
        raw = run(['ffmpeg','-v','error','-i',str(hi),'-f','rawvideo','-pix_fmt','rgb24','-'],
                  stdout=subprocess.PIPE).stdout
        hilite = np.frombuffer(raw,dtype=np.uint8).reshape(-1,H,W,3)
        assert len(hilite)==FRAMES
        for n, f in enumerate(hilite):
            ys, xs = np.where((f[:,:,0]>160)&(f[:,:,1]<100)&(f[:,:,2]>160))
            if n in black:
                assert not len(xs), f'Uncertain highlight visible at frame {n}'
                assert f.mean()>20, f'Highlight blacked out frame {n}'
            elif all(abs(n-b)>1 for b in black):
                assert len(xs)>50, f'Confident highlight missing at frame {n}'
                _, (x, y) = scene(n)
                assert abs(int(xs.min())-x)<=4 and abs(int(xs.max())-(x+PW))<=4
                assert abs(int(ys.min())-y)<=4 and abs(int(ys.max())-(y+PH))<=4



if __name__ == '__main__':
    main()
