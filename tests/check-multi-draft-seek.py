"""Compare decoded multi-cut previews after verified late screen seeking."""
import argparse
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
import shlex
import shutil
import subprocess as sp

ROOT=Path(__file__).resolve().parents[1]
module_spec=spec_from_file_location("av",ROOT/"tests/check-av-draft-seek.py")
av=module_from_spec(module_spec)
module_spec.loader.exec_module(av)
from test_render import ffmpeg
from test_av_sync import pixel_events

STYLE={"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
       "showCursor":False,"showClicks":False,"systemVolume":1,"micVolume":1}
FULL_STYLE={**STYLE,"cameraShape":"square","cameraScale":.25,"cameraPosition":"top-left"}

def segments(rows):
    return [{"start":a,"end":b,"rate":r} for a,b,r in rows]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--perf",type=Path)
    p.add_argument("--perf-av",action="store_true",help="Add synthetic webcam, microphone, and system audio to --perf.")
    p.add_argument("--repeats",type=int,default=3)
    args=p.parse_args()
    with TemporaryDirectory(prefix="sf-multi-draft-seek-") as w:
        work=Path(w)
        wrap=work/"ffmpeg-log"
        wrap.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$DRAFT_CALLS\"\nexec "+
                       shlex.quote(shutil.which("ffmpeg"))+' "$@"\n')
        wrap.chmod(0o700)
        if args.perf:
            duration=int(float(sp.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                          "-of","csv=p=0",str(args.perf)],text=True)))
            assert duration>=60
            d=duration-60
            if args.perf_av:
                ingredients=av.imported("ingredients","benchmark-draft-ingredients.py")
                ingredients.prepare(work,args.perf,duration)
                inputs={"screen":"with-system.mov","mic":"mic.m4a","camera":"camera.mov"}
            else:
                shutil.copyfile(args.perf,work/"screen.mp4")
                inputs={"screen":"screen.mp4"}
            spec={**inputs,"duration":duration,"style":FULL_STYLE if args.perf_av else STYLE,"segments":
                    segments(((d+42.113,d+44.426,1),(d+50.013,d+52.087,1.25),(d+55.311,d+57.113,.75)))}
            label=f"1080p60-{duration}s-late-three-cuts"+("-av" if args.perf_av else "")
            assert av.compare(work,label,spec,(640,360),30,args.repeats,
                              audio=args.perf_av,camera=args.perf_av,mark=[997,1703] if args.perf_av else None,
                              baseline_all=True)
            return
        mic=av.short_fixture(work, late_hd=True)
        cam=work/"late-camera.mov"
        ffmpeg("-f","lavfi","-itsoffset","0.25","-i",
               "color=black:s=160x90:r=24:d=53.75,drawbox=c=lime:t=fill:enable='between(t,40.16,40.6)+between(t,44.36,44.9)+between(t,46.3,46.8)',select='not(eq(mod(n,7),1))'",
               "-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-fps_mode","vfr",cam)
        spec={"screen":"screen-0.137.mov","mic":mic.name,"camera":cam.name,"duration":54,
              "style":FULL_STYLE,"segments":segments(((40.013,41.2,1),(43.991,44.493,.5),
                                                       (44.493,45.54,1.25),(46.019,47.88,2)))}
        assert av.compare(work,"vfr-touching-and-off-grid-with-late-av",spec,(320,180),60,
                          camera=True,mark=[997,1703],baseline_all=True)
        assert pixel_events(work/"candidate.mp4",320,180,[(20,20,1)])[0]
        assert av.compare(work,"late-camera-disabled",spec,(320,180),30,camera=True,eligible=False,
                          disabled="CAMERA",baseline_all=True)
        assert av.compare(work,"late-audio-disabled",spec,(320,180),30,camera=True,eligible=False,
                          disabled="AUDIO",baseline_all=True)
        scene={**spec,"masks":[{"kind":"solid","start":40.12,"end":40.99,
                                 "x":.1,"y":.1,"width":.18,"height":.18}]}
        assert av.compare(work,"late-mask-remains-sequential",scene,(320,180),30,camera=True,
                          eligible=False,baseline_all=True)
        early={**spec,"segments":segments(((2.1,2.6,1),*[(row["start"],row["end"],row["rate"]) for row in spec["segments"]]))}
        assert av.compare(work,"first-cut-early-stays-sequential",early,(320,180),30,camera=True,
                          eligible=False,baseline_all=True)
        late_eight={**spec,"segments":segments((
            (40.013,40.94,1),(41.3,41.61,.75),(42.1,42.9,2),(43.49,44.14,.5),
            (44.14,44.8175,1.25),(45.21,45.61,2),(46.42,47.05,1),(47.91,48.4725,1.5)))}
        assert av.compare(work,"eight-late-cuts",late_eight,(320,180),30,camera=True,baseline_all=True)
        late_nine={**late_eight,"segments":[*late_eight["segments"],{"start":50.03,"end":50.92,"rate":1}]}
        assert av.compare(work,"nine-cuts-retain-sequential",late_nine,(320,180),30,camera=True,
                          eligible=False,baseline_all=True)

if __name__=="__main__":
    main()
