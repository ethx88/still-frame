"""Check cheap 1080p30 with sparse IDRs against the experimental multi-cut draft seek."""
import argparse
import json
import math
import subprocess
from pathlib import Path
import tempfile
import shutil
import shlex
from importlib.util import spec_from_file_location,module_from_spec
ROOT=Path(__file__).resolve().parents[1]
spec=spec_from_file_location("multi",ROOT/"tests/check-multi-draft-seek.py")
multi=module_from_spec(spec)
spec.loader.exec_module(multi)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--reuse",type=Path,help="Reuse an existing synthetic fixture directory.")
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="sf-multi-threshold-") as directory:
        work=Path(directory)
        wrap=work/"ffmpeg-log"
        wrap.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$DRAFT_CALLS\"\nexec "+
                       shlex.quote(shutil.which("ffmpeg"))+' "$@"\n')
        wrap.chmod(0o700)
        short=work/"static.mp4"
        video=("color=c=0x11203c:s=1920x1080:r=30:d=48,"
               "drawbox=x=154:y=88:w=1612:h=900:c=0x283852:t=fill,"
               "drawbox=x=154:y=88:w=1612:h=62:c=0x4F78CA:t=fill,"
               "drawbox=x=208:y=212:w=1510:h=400:c=0x273147:t=fill,"
               "drawbox=x=235:y=705:w=120:h=6:c=white:t=fill:enable='between(t,42,44)'")
        if args.reuse:
            for name in ("camera.mov", "with-system.mov", "mic.m4a"):
                shutil.copyfile(args.reuse/name,work/name)
        else:
            multi.ffmpeg("-f","lavfi","-i",video,"-an","-c:v","libx264","-preset","veryfast",
                         "-crf","22","-threads","3","-x264-params",
                         "open-gop=0:keyint=420:min-keyint=420:scenecut=0","-pix_fmt","yuv420p",short)
            bench=multi.av.imported("ingredients","benchmark-draft-ingredients.py")
            bench.prepare(work,short,48)
        for start, eligible in ((40.2, True), (45.2, False)):
            seek=math.floor(start)-4
            probe=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                            "-read_intervals",f"{seek}%+#1","-show_entries","packet=pts_time,flags","-of","json",str(work/"with-system.mov")])
            packet,=json.loads(probe)["packets"]
            assert float(packet["pts_time"])==28 and packet["flags"].startswith("K")
            print(json.dumps({"start":start,"askedSeek":seek,"firstDemuxPacket":packet}),flush=True)
            rows=((start,start+.5,1),(start+.815,start+1.575,1.25),
                  (start+2.95,start+3.85,1)) if eligible else ((start,start+.5,1),(start+1.8,start+2.6,1))
            project={"screen":"with-system.mov","mic":"mic.m4a","camera":"camera.mov","duration":48,
                     "style":multi.FULL_STYLE,"segments":multi.segments(rows)}
            assert multi.av.compare(work,f"static-1080p30-av-3cuts-at-{start}",project,(640,360),30,
                          repeats=args.repeats,camera=True,baseline_all=True,eligible=eligible)
if __name__=="__main__":
    main()
