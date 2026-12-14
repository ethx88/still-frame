"""Keep a separate VFR webcam stream sequential while seeking the screen."""
import argparse
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from importlib.util import module_from_spec, spec_from_file_location

ROOT=Path(__file__).resolve().parents[1]
module_spec=spec_from_file_location("av_draft",ROOT/"tests/check-av-draft-seek.py")
av=module_from_spec(module_spec)
module_spec.loader.exec_module(av)
from test_av_sync import decoded_clock, pixel_events
from test_render import ffmpeg


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--long-source",type=Path)
    p.add_argument("--long-repeats",type=int,default=3)
    a=p.parse_args()
    bench=av.imported("ingredient_benchmark","benchmark-draft-ingredients.py")
    with TemporaryDirectory(prefix="stillframe-camera-draft-seek-") as folder:
        work=Path(folder)
        # Reuse the differential's raw-video, PCM and clock hash verifier.
        wrap=work/"ffmpeg-log"
        import shlex, shutil
        wrap.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$DRAFT_CALLS\"\nexec "+
                       shlex.quote(shutil.which("ffmpeg"))+' "$@"\n')
        wrap.chmod(0o700)
        mic=av.short_fixture(work)
        ok=True
        for offset in (0,.25):
            cam=work/f"camera-{offset}.mov"
            # Unrelated webcam clock and quality. Distinct green pulses vary the live
            # picture around the edit, with a black period, gaps and last-frame hold.
            pulses="+".join(f"between(t,{t-offset:.3f},{t+.18-offset:.3f})"
                            for t in (20.5,24.66,26.7))
            pattern=("color=black:s=160x90:r=24:d=27.1,"
                     f"drawbox=c=lime:t=fill:enable='{pulses}',"
                     "drawbox=x=16:y=18:w=12:h=8:c=blue:t=fill,"
                     "select='not(eq(mod(n,7),3))*not(between(t,23.52,23.87))'")
            ffmpeg("-f","lavfi","-itsoffset",str(offset),"-i",pattern,
                   "-c:v","libx264","-pix_fmt","yuv420p","-fps_mode","vfr",cam)
            camera_clock=decoded_clock(cam,"v:0")
            assert abs(camera_clock[0][0]-Fraction(str(offset)))<Fraction(1,1000)
            assert len({b[0]-a[0] for a,b in zip(camera_clock,camera_clock[1:])})>1
            for start,rate,fps,position in ((20.013,1,30,"bottom-right"),(24.51,.5,60,"top-left"),
                                            (26.019,2,60,"bottom-right")):
                style={**bench.STYLE,"cameraShape":"square","cameraScale":.25,
                       "cameraPosition":position,"mirrorCamera":offset>0}
                spec={"screen":"screen-0.137.mov","mic":mic.name,"camera":cam.name,
                      "duration":34,"style":style,"segments":[{"start":start,"end":start+1.8,"rate":rate}]}
                match=av.compare(work,f"webcam-{offset}-{start}",spec,(320,180),fps,
                                 camera=True,mark=[997,1703])
                if match:
                    x,y=(295,155) if position=="bottom-right" else (20,20)
                    visible=pixel_events(work/"candidate.mp4",320,180,[(x,y,1)])[0]
                    assert visible,(offset,start,position)
                ok=match and ok
        spec["style"].update(cameraShape="circle",cameraBorderWidth=3,
                             cameraPosition="top-left",cameraAvoidClicks=True)
        events=work/"events.json"
        events.write_text('{"events":[{"kind":"click","t":26.5,"x":0.08,"y":0.09}]}')
        spec["events"]=events.name
        ok=av.compare(work,"webcam-circle-avoid",spec,(320,180),60,camera=True) and ok
        no_audio={**spec,"screen":"vfr-source.mp4"}
        no_audio.pop("mic")
        ok=av.compare(work,"webcam-only",no_audio,(320,180),30,camera=True,audio=False) and ok
        ok=av.compare(work,"webcam-audio-switch-off",spec,(320,180),30,
                      camera=True,eligible=False,disabled="AUDIO") and ok
        old_audio_path={k:v for k,v in spec.items() if k!="camera"}
        ok=av.compare(work,"audio-stays-fast-when-camera-switch-off",old_audio_path,(320,180),30,
                      disabled="CAMERA") and ok
        masks=[{"start":26.019,"end":27.819,"x":.2,"y":.2,"width":.2,"height":.2,
                "kind":"solid","color":"#161616"}]
        ok=av.compare(work,"webcam-mask-bypass",{**spec,"masks":masks},(320,180),30,
                      camera=True,eligible=False) and ok
        if a.long_source:
            bench.prepare(work,a.long_source,600)
            spec,_=bench.project_for("av",552,6,600)
            spec["camera"]="camera.mov"
            ok=av.compare(work,"long-screen-webcam-mic-system",spec,(960,540),30,a.long_repeats,
                          camera=True,mark=[997,1703]) and ok
    if not ok:
        sys.exit("Camera draft candidate did not match reference.")


if __name__=="__main__":
    main()
