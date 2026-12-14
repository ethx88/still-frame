"""Decode frame identifiers through touching edits, gaps, and one-frame slices."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 128, 72
GAP = 255


def encode_frame(identifier):
    row = b"".join(bytes([230 if identifier & 1 << bit else 24])*16 for bit in range(8))
    return row*HEIGHT


def run(fps, root, work):
    cursor = 0
    source, expected, cuts = [], [], []
    marker = 1
    step = 60//fps
    for cut in range(96):
        rate = (3, 1, 3, 1)[cut%4]
        if cut%5 == 3:
            source.extend([GAP]*6)
            cursor += 6
        start = cursor
        # Group only the frames that plausibly map to the same output frame.
        # At 30 fps the rate-3 edit is a single frame; at 60 fps it is two.
        for _ in range(6//(step*rate)):
            source.extend([marker]*(step*rate))
            expected.append(marker)
            marker = 1+marker%253
        cursor += 6
        cuts.append({"start":start/60,"end":cursor/60,"rate":rate})
    screen = work/"screen.mov"
    output = work/"out.mp4"
    project = work/"project.json"
    sp.run(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","gray","-s","128x72",
            "-r","60","-i","-","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",str(screen)],
           input=b"".join(map(encode_frame,source)),check=True,timeout=45)
    project.write_text(json.dumps({"screen":screen.name,"duration":cursor/60,
        "segments":cuts,"style":{"aspect":"source","padding":0,"cornerRadius":0,
        "shadow":False,"showCursor":False,"showClicks":False}}))
    sp.run([sys.executable,str(root/"Render/render.py"),"--project",str(project),"--output",str(output),
            "--width","128","--height","72","--fps",str(fps)],check=True,timeout=120,stdout=sp.DEVNULL)
    info = json.loads(sp.check_output(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","frame=best_effort_timestamp:stream=time_base","-of","json",str(output)],timeout=30))
    tick = Fraction(info["streams"][0]["time_base"])
    actual = [f["best_effort_timestamp"]*tick for f in info["frames"]]
    assert actual == [Fraction(i,fps) for i in range(len(expected))]
    decoded = sp.check_output(["ffmpeg","-v","error","-i",str(output),"-pix_fmt","gray",
                               "-threads","1","-f","rawvideo","-"],timeout=30)
    assert len(decoded) == len(expected)*WIDTH*HEIGHT
    ids = [sum(1<<bit for bit in range(8) if decoded[(i*HEIGHT+HEIGHT//2)*WIDTH+16*bit+8]>125)
           for i in range(len(expected))]
    wrong = [(i,want,got) for i,(want,got) in enumerate(zip(expected,ids)) if got!=want]
    return {"fps":fps,"frames":len(ids),"wrong":wrong,"gaps":ids.count(GAP),"distinctMarkers":len(set(ids))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--diagnose",action="store_true")
    args=parser.parse_args()
    for fps in (30,60):
        with TemporaryDirectory(prefix="sf-touching-cuts-") as folder:
            result=run(fps,args.root.resolve(),Path(folder))
        print(json.dumps(result),flush=True)
        if not args.diagnose:
            assert not result["wrong"], "Decoded frame IDs do not match the edit."
