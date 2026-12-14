"""Measure the Swift tracker, separately from export and native capture.

Build both executables and pass --tracker twice to compare their output.
For a 10-minute project with a 60-second mask near the end, use
--project-seconds 600 --start 540 --mask-seconds 60. Expect a slower run.
Requires ffmpeg, NumPy, OpenCV (fixture only) and a POSIX host.
"""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parent


def measure(tracker, source, seed, result):
    command = [str(tracker), '--source', str(source), '--mask', str(seed), '--output', str(result)]
    start = time.perf_counter()
    pid = os.posix_spawn(str(tracker), command, os.environ)
    _, status, res = os.wait4(pid, 0)
    if status:
        raise RuntimeError(f'Tracker failed with {os.waitstatus_to_exitcode(status)}: {tracker}')
    return {
        'wallSeconds': time.perf_counter() - start,
        'totalCpuSeconds': res.ru_utime + res.ru_stime,
        # POSIX rusage is a process high-water mark; not total app tree RAM.
        'peakRssMiB': res.ru_maxrss / (1024 if sys.platform == 'linux' else 1024*1024),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tracker', type=Path, action='append', required=True)
    p.add_argument('--project-seconds', type=int, default=60)
    p.add_argument('--start', type=int, default=0)
    p.add_argument('--mask-seconds', type=int, default=60)
    p.add_argument('--trials', type=int, default=3)
    a = p.parse_args()
    if not (1 <= a.project_seconds <= 600 and 0 <= a.start and 4 <= a.mask_seconds <= 99
            and a.start + a.mask_seconds <= a.project_seconds and 1 <= a.trials <= 10):
        p.error('Project: 1–600 s; mask: 4–99 s and inside the project; trials: 1–10.')
    trackers = [p.resolve() for p in a.tracker]
    import_spec = importlib.util.spec_from_file_location('fixture', ROOT/'check-fast-mask.py')
    fixture = importlib.util.module_from_spec(import_spec)
    import_spec.loader.exec_module(fixture)

    with TemporaryDirectory(prefix='sf-benchmark-tracker-') as folder:
        work = Path(folder)
        cycle, source, mask = (work/name for name in ('cycle.mp4', 'source.mp4', 'mask.json'))
        ff = ['ffmpeg','-v','error']
        subprocess.run(ff + ['-f','rawvideo','-pix_fmt','bgr24','-s',f'{fixture.W}x{fixture.H}',
            '-r','60','-i','-','-vf','scale=1920:1080:flags=neighbor','-c:v','libx264','-threads','4',
            '-preset','veryfast','-crf','22','-pix_fmt','yuv420p',str(cycle)],
            input=b''.join(fixture.input_frame(n).tobytes() for n in range(fixture.FRAMES)),
            check=True,timeout=45)
        loops = math.ceil(a.project_seconds * 60 / fixture.FRAMES)
        subprocess.run(ff+['-stream_loop',str(loops),'-i',str(cycle),'-t',str(a.project_seconds),
            '-map','0:v:0','-c','copy',str(source)],check=True,timeout=45)
        # Use the initial target of the repeat cycle containing the first mask
        # tick when practical; record the exact sampled tick in the seed.
        tick_start = a.start * 60
        anchor = tick_start + min((6-tick_start)%fixture.FRAMES, a.mask_seconds*60-1)
        _, (x,y) = fixture.scene(anchor%fixture.FRAMES)
        mask.write_text(json.dumps({'start':a.start,'end':a.start+a.mask_seconds,'anchor':anchor/60,
            'x':x/fixture.W,'y':y/fixture.H,'width':fixture.PW/fixture.W,'height':fixture.PH/fixture.H}))
        reference = None
        measures = [[] for _ in trackers]
        for trial in range(a.trials):
            order = list(range(len(trackers)))
            if trial % 2: order.reverse()
            for i in order:
                result=work/f'{trial}-{i}.json'
                data=measure(trackers[i],source,mask,result)
                track=json.loads(result.read_text())
                if reference is None: reference=track
                if reference != track:
                    raise RuntimeError(f'Tracking coordinates or loss outcomes differed: {trackers[i]}')
                if not track['keyframes'] or not track['lost']:
                    raise RuntimeError('Expected both active track and loss in this benchmark.')
                measures[i].append(data)
                print(json.dumps({'trial':trial+1,'tracker':trackers[i].name,**data}),flush=True)
        print(json.dumps({'projectSeconds':a.project_seconds,'maskSeconds':a.mask_seconds,
            'startSeconds':a.start,'keyframes':len(reference['keyframes']),
            'lostSeconds':round(sum(g['end']-g['start'] for g in reference['lost']),6),
            'medians':[{k:round(statistics.median(v[k] for v in result),3) for k in result[0]}
                       for result in measures]},indent=2))


if __name__=='__main__':
    main()
