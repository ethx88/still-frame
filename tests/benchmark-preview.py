"""Stillframe synthetic timeline preview benchmark and 60 fps cadence check.

Not an AppKit benchmark or a screen capture benchmark. Inputs and outputs are
private temporary files. Use --preview-budget only on a stable runner.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import platform
import shutil
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]


def execute(args):
    completed = sp.run(args, check=False, text=True, stdout=sp.PIPE, stderr=sp.PIPE)
    if completed.returncode:
        raise RuntimeError(completed.stderr[-4000:] or completed.stdout[-4000:])
    return completed.stdout


def analyze(movie, fps, expected_count):
    report = json.loads(execute([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames", "-show_streams",
        "-show_entries", "frame=best_effort_timestamp,pkt_duration:stream=time_base,r_frame_rate,codec_name",
        "-of", "json", str(movie),
    ]))
    stream = report["streams"][0]
    frame_times = [int(row["best_effort_timestamp"]) for row in report["frames"]]
    if len(frame_times) != expected_count:
        raise RuntimeError(f"Expected {expected_count} frames at {fps} fps, got {len(frame_times)}.")
    unit = Fraction(stream["time_base"])
    start_pts = frame_times[0]
    max_error = max(float(abs((pts-start_pts)*unit - Fraction(i,fps))) for i,pts in enumerate(frame_times))
    if any(y <= x for x,y in zip(frame_times,frame_times[1:])) or max_error > 1e-5:
        raise RuntimeError(f"Unexpected frame cadence at {fps} fps, max error {max_error:.8f}s.")
    return {"frames": len(frame_times), "maxPtsErrorMs": max_error*1000, "codec": stream["codec_name"]}


def render(project, output, fps, quality, runs):
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        execute([sys.executable, "-B", str(ROOT/"Render/render.py"), "--project", str(project),
                 "--output", str(output), "--width", "960", "--height", "540", "--fps", str(fps),
                 "--quality", quality, "--codec", "h264"])
        times.append(time.perf_counter()-start)
    duration = 4.0
    return {**analyze(output,fps,round(duration*fps)), "fps": fps, "quality": quality,
            "secondsMedian": round(statistics.median(times),3),
            "realTimeFactor": round(statistics.median(times)/duration,3), "bytes": output.stat().st_size}


def verify_source_motion(out):
    # Encode each source frame's counter into eight high-contrast bars. Packet
    # cadence alone cannot detect stretched, duplicated, or skipped pictures.
    w,h,fps,seconds=320,180,60,2
    motion=out/"motion.mov"
    execute(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","lavfi","-i",
             "nullsrc=s=320x180:r=60,geq=lum='16+206*mod(floor(N/pow(2,floor(X/40))),2)':cb=128:cr=128",
             "-t",str(seconds),"-c:v","libx264","-preset","ultrafast","-crf","0",
             "-pix_fmt","yuv420p",str(motion)])
    spec={"screen":motion.name,"duration":seconds,
          "segments":[{"start":0,"end":seconds,"rate":1}],"style":{
              "aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
              "showCursor":False,"showClicks":False,"showCamera":False}}
    project=out/"motion.json"
    project.write_text(json.dumps(spec))
    picture=out/"motion-export.mp4"
    execute([sys.executable,"-B",str(ROOT/"Render/render.py"),"--project",str(project),
             "--output",str(picture),"--width",str(w),"--height",str(h),
             "--fps",str(fps),"--quality","balanced","--codec","h264"])
    pixels=sp.check_output(["ffmpeg","-v","error","-i",str(picture),"-f","rawvideo",
                            "-pix_fmt","gray","-"])
    stride=w*h
    decoded=[sum((pixels[i+w*(h//2)+20+j*40]>105) << j for j in range(8))
             for i in range(0,len(pixels),stride)]
    if decoded!=list(range(fps*seconds)):
        raise RuntimeError("Source-frame sequence mismatch: "+repr(decoded[:24]))
    return {**analyze(picture,fps,fps*seconds),"inputFPS":fps,"preservedFrameIds":len(decoded)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats",type=int,default=2)
    parser.add_argument("--preview-budget",type=float,help="Maximum preview real-time factor to require")
    args=parser.parse_args()
    if not 1<=args.repeats<=10:
        parser.error("repeats must be 1–10")
    with TemporaryDirectory(prefix="stillframe-benchmark-") as folder:
        out=Path(folder)
        for name in ("screen.mov","events.json"):
            shutil.copyfile(ROOT/"Demo"/name,out/name)
        spec={
            "screen":"screen.mov","events":"events.json","duration":5,
            "segments":[{"start":0,"end":1.5,"rate":1},{"start":2,"end":4.5,"rate":1}],
            "zooms":[{"start":.4,"end":1.65,"x":.4,"y":.4,"scale":1.65},
                     {"start":2.8,"end":4,"x":.76,"y":.65,"scale":1.45}],
            "captions":[{"start":2.2,"end":3.6,"text":"Bản thử độ đều của khung hình"}],
            "masks":[{"start":.2,"end":1.45,"x":.1,"y":.12,"width":.27,"height":.18,"kind":"solid","color":"#19233B"},
                     {"start":2.2,"end":4.45,"x":.53,"y":.4,"width":.25,"height":.18,"kind":"blur","strength":.55}],
            "style":{"background":"#142334","padding":.08,"borderWidth":4,"borderColor":"#CDE8FF",
                     "showCursor":True,"showClicks":True,"effect":"warm","cornerRadius":18},
        }
        project=out/"project.json"
        project.write_text(json.dumps(spec,ensure_ascii=False),encoding="utf8")
        preview=render(project,out/"preview.mp4",30,"draft",args.repeats)
        export=render(project,out/"export.mp4",60,"balanced",args.repeats)
        fidelity=verify_source_motion(out)
        print(json.dumps({"environment":platform.system()+" "+platform.machine(),"durationSeconds":4,
                          "inputFPS":30,"syntheticPreview":preview,"syntheticExport":export,
                          "genuine60FpsMotion":fidelity},indent=2))
        if args.preview_budget is not None and preview["realTimeFactor"] > args.preview_budget:
            raise RuntimeError("Preview exceeded the synthetic test budget.")

if __name__=="__main__":
    main()
