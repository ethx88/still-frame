"""Synthetic differential: a fast seek must not discard the frame held in a VFR gap.

The guarded reference is the released sequential clock. This test also
demonstrates why the unguarded accurate-seek draft is not fit to release.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 320, 180, 60
Y, PW, PH = 76, 45, 22
LEFT, RIGHT = 61, 201
BEGIN, END = 540, 540.1  # six output ticks before the next real video sample


def run(*cmd, data=None):
    return sp.run([str(c) for c in cmd], input=data, stdout=sp.PIPE,
                  stderr=sp.PIPE, check=True, timeout=90).stdout


def picture(left, color):
    frame = bytearray(bytes((27, 35, 41)) * W * H)
    for y in range(Y, Y + PH):
        start = 3 * (y * W + left)
        frame[start:start + 3 * PW] = bytes(color) * PW
    # Nonrepeating high-contrast marks give the real tracker a usable patch
    # without changing the red reference point in the center.
    for x0,x1,y0,y1,rgb in [
            (4,9,3,18,(248,231,164)),(12,16,8,18,(15,25,21)),
            (29,35,2,12,(255,230,190)),(36,40,13,18,(16,25,12))]:
        for y in range(Y+y0,Y+y1):
            start=3*(y*W+left+x0)
            frame[start:start+3*(x1-x0)]=bytes(rgb)*(x1-x0)
    return frame


def compress(source, video_start, audio_start):
    frames = b''.join([picture(LEFT, (5, 190, 40)), picture(LEFT, (247, 7, 9)),
                       picture(RIGHT, (247, 7, 9)), picture(RIGHT, (247, 7, 9)),
                       picture(RIGHT, (247, 7, 9)), picture(RIGHT, (247, 7, 9))])
    # Packet clock is 1/6000 s. Absolute stream start is 8.25; the audio
    # track starts earlier, so the container start must differ.
    pts = f"if(eq(N,0),{round(video_start*6000)},if(eq(N,1),3209400,if(eq(N,2),3240720,if(eq(N,5),3289800,3241320+(N-3)*600))))"
    run('ffmpeg','-v','error','-copyts','-f','rawvideo','-pix_fmt','rgb24',
        '-s',f'{W}x{H}','-r','60','-i','pipe:0','-f','lavfi','-i',
        'anullsrc=r=48000:cl=mono:d=0.1','-map','0:v:0','-map','1:a:0',
        '-vf',f"settb=1/6000,setpts='{pts}'",'-af',f'asetpts=PTS+{audio_start}/TB',
        '-c:v','libx264','-crf','0','-g','250','-sc_threshold','0','-preset','ultrafast','-pix_fmt','yuv420p',
        '-enc_time_base:v','1/6000','-video_track_timescale','6000','-fps_mode','vfr',
        '-c:a','alac','-avoid_negative_ts','disabled',source,data=frames)


def framehash(source, delay, mode):
    seek = 535
    first, stop = round(BEGIN * FPS), round(END * FPS)
    tail = 'tpad=stop_mode=clone:stop_duration=2,'
    if mode == 'baseline':
        command = []
        clock = (f'setpts=PTS-STARTPTS+{delay:.9f}/TB,tpad=stop_mode=clone:stop=1,'
                 f'fps=60:start_time=0,{tail}trim=start_frame={first}:end_frame={stop}')
    else:
        command = ['-seek_timestamp','1','-ss',str(seek),'-copyts']
        if mode == 'retain':
            command += ['-noaccurate_seek']
        clock = (f'tpad=stop_mode=clone:stop=1,fps=60:start_time={seek},{tail}'
                 f'trim=start_frame={first-seek*FPS}:end_frame={stop-seek*FPS}')
    raw = run('ffmpeg','-nostdin','-v','error','-xerror','-threads','2',*command,'-i',source,
              '-map','0:v:0','-an','-vf',clock+',format=gray','-frames:v','6',
              '-fps_mode','passthrough','-c:v','rawvideo','-threads:v','1','-f','framehash','-')
    return [ln.strip() for ln in raw.decode().splitlines() if ln and not ln.startswith('#')]


def render(source, work, left, name, track=None):
    track = track or {'keyframes':[{'t':BEGIN,'x':left/W,'y':Y/H}], 'lost':[]}
    spec = {'screen':source.name,'duration':540.35,'segments':[{'start':BEGIN,'end':END,'rate':1}],
            'masks':[{'start':BEGIN,'end':END,'x':left/W,'y':Y/H,'width':PW/W,
                      'height':PH/H,'kind':'solid','color':'#212223','tracking':track}],
            'style':{'padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False}}
    project, out = work/f'{name}.json', work/f'{name}.mp4'
    project.write_text(json.dumps(spec))
    run(sys.executable,'-B',ROOT/'Render/render.py','--project',project,'--output',out,
        '--width',W,'--height',H,'--fps',FPS)
    colors = run('ffmpeg','-v','error','-i',out,'-an','-f','rawvideo','-pix_fmt','rgb24','-')
    assert len(colors)==6*W*H*3, len(colors)
    offset=3*((Y+PH//2)*W+LEFT+PW//2)
    samples=[tuple(colors[base+offset:base+offset+3]) for base in range(0,len(colors),3*W*H)]
    return [r>170 and g<90 and b<90 for r,g,b in samples]


def check(work, video_start, audio_start, tracker, probe, single_decode):
    work.mkdir()
    source = work/'sparse.mp4'
    compress(source,video_start,audio_start)
    info = json.loads(run('ffprobe','-v','error','-show_entries',
                         'stream=codec_type,start_time:format=start_time','-of','json',source))
    movie=float(info['format']['start_time'])
    delay=float(next(s['start_time'] for s in info['streams'] if s['codec_type']=='video'))
    packets=json.loads(run('ffprobe','-v','error','-select_streams','v:0','-show_packets',
                           '-show_entries','packet=pts_time','-of','json',source))
    pts=[float(r['pts_time']) for r in packets['packets']]
    assert abs(movie-audio_start)<.001 and abs(delay-video_start)<.001, (movie,delay)
    assert abs(pts[1]-534.90)<.001 and abs(pts[2]-540.12)<.001,pts
    details={}
    if probe:
        baseline=framehash(source,delay,'baseline')
        accurate=framehash(source,delay,'accurate')
        retained=framehash(source,delay,'retain')
        assert len(baseline)==len(retained)==6, (baseline,retained)
        assert retained==baseline, (baseline,retained)
        differences=sum(a!=b for a,b in zip(baseline,accurate))+abs(len(baseline)-len(accurate))
        details.update(accurateSeekFrames=len(accurate),accurateSeekDifferences=differences,
                       nonAccurateMatchesReference=True)
    track=None
    if tracker:
        seed,result=work/'seed.json',work/'tracker.json'
        seed.write_text(json.dumps({'start':BEGIN,'end':END,'anchor':BEGIN+.0333333333333,
                      'x':LEFT/W,'y':Y/H,'width':PW/W,'height':PH/H}))
        if single_decode:
            ffmpeg=shutil.which('ffmpeg')
            assert ffmpeg and Path(ffmpeg).is_absolute()
            log=work/'decoder.log'
            wrapper=work/'ffmpeg'
            wrapper.write_text("#!/bin/sh\nprintf 'decode\\n' >> "+shlex.quote(str(log))
                               +"\nexec "+shlex.quote(ffmpeg)+' "$@"\n')
            wrapper.chmod(0o700)
            env={**os.environ,'STILLFRAME_FFMPEG':str(wrapper)}
            def traced(origin,end,anchor,x,label,y=Y):
                mask,out=work/f'{label}.json',work/f'{label}-track.json'
                mask.write_text(json.dumps({'start':origin,'end':end,'anchor':anchor,
                    'x':x/W,'y':y/H,'width':PW/W,'height':PH/H}))
                log.write_text('')
                sp.run([tracker,'--source',source,'--mask',mask,'--output',out],env=env,check=True,timeout=90)
                return json.loads(out.read_text()),len(log.read_text().splitlines())
            track,early=traced(BEGIN,END,BEGIN+2/FPS,LEFT,'one-pass')
            _,edge=traced(BEGIN,BEGIN+8/FPS,BEGIN+6/FPS,LEFT,'cache-edge')
            _,late=traced(BEGIN,BEGIN+.3,BEGIN+.2,RIGHT,'two-pass')
            rejected,rejected_passes=traced(BEGIN,END,BEGIN+2/FPS,0,'flat-reference',y=0)
            assert rejected=={'keyframes': [], 'lost':[{'start':BEGIN,'end':END}]},rejected
            assert (early,edge,late,rejected_passes)==(1,1,2,1),(early,edge,late,rejected_passes)
            details['decoderPasses']=[early,edge,late,rejected_passes]
        else:
            run(tracker,'--source',source,'--mask',seed,'--output',result)
            track=json.loads(result.read_text())
        assert track['keyframes'] and not track['lost'], track
        assert all(abs(p['x']*W-LEFT)<=1 and abs(p['y']*H-Y)<=1 for p in track['keyframes']),track
    safe=render(source,work,LEFT,'reference',track)
    unsafe=render(source,work,RIGHT,'incorrect')
    assert not any(safe), safe
    assert all(unsafe), unsafe
    print(json.dumps({'containerStart':movie,'videoStart':delay,'videoPackets':pts,
                      'referenceRedLeaks':sum(safe),'wrongBoxRedLeaks':sum(unsafe),**details}))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tracker',type=Path,help='Also verify the released Swift tracker and export its result.')
    parser.add_argument('--probe-seek',action='store_true',help='Compare experimental FFmpeg seek modes.')
    parser.add_argument('--expect-single-decode',action='store_true',help='Verify late anchor cache path and fallback pass counts.')
    args=parser.parse_args()
    if args.expect_single_decode and not args.tracker: parser.error('--tracker required')
    tracker=args.tracker.resolve() if args.tracker else None
    with TemporaryDirectory(prefix='sf-seek-gap-') as temp:
        work=Path(temp)
        check(work/'zero',0,0,tracker,args.probe_seek,args.expect_single_decode)
        check(work/'offset',8.25,7,tracker,args.probe_seek,args.expect_single_decode)


if __name__=='__main__':
    try:
        main()
    except sp.CalledProcessError as e:
        sys.exit(f'{e}\n{e.stderr.decode(errors="replace")}')
