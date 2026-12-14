"""Measure low-resolution camera/mic drafts around the multi-cut gate; smaller sources should remain sequential."""
import argparse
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
    p.add_argument("synthetic_60s",type=Path)
    p.add_argument("--repeats",type=int,default=5)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="sf-multi-threshold-") as directory:
        work=Path(directory)
        wrap=work/"ffmpeg-log"
        wrap.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$DRAFT_CALLS\"\nexec "+
                       shlex.quote(shutil.which("ffmpeg"))+' "$@"\n')
        wrap.chmod(0o700)
        small=work/"small.mov"
        multi.ffmpeg("-i",args.synthetic_60s,"-vf","fps=30,scale=640:360","-an","-c:v","libx264",
                     "-crf","21","-threads","3","-g","60","-pix_fmt","yuv420p","-t","60",small)
        bench=multi.av.imported("ingredients","benchmark-draft-ingredients.py")
        bench.prepare(work,small,60)
        for start in (20.2,26.2,34.2,42.2):
            rows=((start,start+.5,1),(start+.815,start+1.575,1.25),(start+2.95,start+3.85,1))
            project={"screen":"with-system.mov","mic":"mic.m4a","camera":"camera.mov","duration":60,
                     "style":multi.FULL_STYLE,"segments":multi.segments(rows)}
            assert multi.av.compare(work,f"360p30-av-3cuts-at-{start}",project,(640,360),30,
                          repeats=args.repeats,camera=True,baseline_all=True,eligible=False)
if __name__=="__main__":
    main()
