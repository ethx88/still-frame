"""Single trimmed Natural 30fps: restore only the exact post-selection clock."""
from bisect import bisect_right
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from render import Graph, edits
from test_draft_grid import fixture, decode, render_single, STYLE, W, H
from test_render import CLI, binary, ffmpeg, run
from visuals import Mask


class SingleTrimGrid(unittest.TestCase):
    def test_guard_exact_nonzero_single_trim_only(self):
        def graph(a=.2,b=1.2,rate=1,fps=30,label="screen",
                  enabled=True,seek=0,masked=False,split=False,camera=False):
            cuts=[dict(start=a,end=b,rate=rate)]
            if split:
                cuts=[dict(start=a,end=.6,rate=rate),dict(start=.6,end=b,rate=rate)]
            g=Graph(Path("."),fps,edits(dict(segments=cuts),1.6)[0])
            g.plain_grid=not camera
            g.camera_grid=camera
            g.single_grid=enabled
            g.seek_seconds=seek
            if masked:
                g.masks=[Mask(.4,.6,"solid","#000000",1,.1,.1,.2,.2)]
            g.video("0",label,{"width":W,"height":H})
            return "settb=1/60,fps=30" in g.lines[-1]
        self.assertTrue(graph())
        self.assertTrue(graph(camera=True,label="cam"))
        self.assertTrue(graph(camera=True,label="screen"))
        for kw in (dict(a=0),dict(a=.200001),dict(b=1.2000000001),
                   dict(a=13/60),dict(rate=.5),dict(rate=2),dict(fps=60),
                   dict(label="cam"),dict(enabled=False),dict(seek=1),
                   dict(camera=True,label="cam",seek=1),dict(masked=True),
                   dict(camera=True,label="cam",masked=True),dict(split=True)):
            with self.subTest(kw=kw):
                self.assertFalse(graph(**kw))

    def test_actual_screen_cfr_and_exact_average_vfr(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            cfr=root/"cfr.mov"
            fixture(cfr)
            for phase in ("cfr","odd","even"):
                s=root/(phase+".mov")
                if phase=="odd":
                    fixture(s,irregular=True)
                elif phase=="even":
                    # Preserve the exact 60 fps average but move actual
                    # pictures across the retained even output ticks too.
                    run(binary("ffmpeg"),"-v","error","-nostdin","-i",cfr,
                        "-vf","settb=1/6000,setpts='N*100+if(eq(N,95),0,if(eq(mod(N,6),2),61,if(eq(mod(N,6),5),-55,0)))'",
                        "-fps_mode","passthrough","-enc_time_base","1/6000",
                        "-video_track_timescale","6000","-bsf:v","setts=duration=100",
                        "-threads","1","-c:v","libx264","-bf","0","-pix_fmt","yuv420p",s)
                pts,ids,rate=decode(s)
                self.assertEqual(rate,60)
                self.assertEqual(ids,list(range(96)))
                ticks=[int(t*60+F(1,2)) for t in pts]
                projection=[ids[bisect_right(ticks,i)-1] for i in range(96)]
                if phase!="cfr":self.assertNotEqual(projection,ids)
                for a,b in ((6,66),(12,72)):
                    if phase=="even":self.assertNotEqual(projection[a:b:2],ids[a:b:2])
                    for preview in (True,False):
                        with self.subTest(phase=phase,a=a,b=b,preview=preview):
                            stamps,pictures,fps=render_single(root,s,a/60,b/60,30,preview)
                            self.assertEqual(fps,30)
                            self.assertEqual(stamps,[F(i,30) for i in range((b-a)//2)])
                            self.assertEqual(pictures,projection[a:b:2])

    def test_inactive_event_asset_keeps_single_trim_grid(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);screen=root/"screen.mov";fixture(screen)
            events=root/"events.json"
            events.write_text(json.dumps({"events":[{"kind":"move","t":.3,"x":.5,"y":.5},
                                                   {"kind":"click","t":.6,"x":.5,"y":.5}]}))
            p=root/"project.json";out=root/"trim.mp4"
            p.write_text(json.dumps(dict(screen=screen.name,events=events.name,duration=1.6,
                         style=STYLE,segments=[dict(start=.2,end=1.2,rate=1)])))
            for preview in (True,False):
                with self.subTest(preview=preview):
                    run(sys.executable,"-B",CLI,"--project",p,"--output",out,
                        "--width",W,"--height",H,"--fps",30,
                        *(["--preview-job","--quality","draft"] if preview else []))
                    pts,pictures,fps=decode(out)
                    self.assertEqual(fps,30)
                    self.assertEqual(pts,[F(i,30) for i in range(30)])
                    self.assertEqual(pictures,list(range(12,72,2)))

    def test_actual_camera_pair_cfr_and_late_vfr(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);screen=root/"screen.mov"
            source=b"".join(b"".join(bytes([230 if n&(1<<b) else 20])*16 for b in range(8))*72
                            for n in range(96))
            subprocess.run([binary("ffmpeg"),"-v","error","-nostdin","-f","rawvideo","-pix_fmt","gray",
                            "-s","128x72","-r","60","-i","-","-threads","1","-c:v","libx264","-bf","0",
                            "-pix_fmt","yuv420p",screen],input=source,check=True,timeout=20)
            green=bytes([20,205,30])*128*32
            camera_raw=b"".join(green+b"".join(bytes([v,v,v])*16 for v in
                              (230 if n&(1<<b) else 20 for b in range(8)))*64+green
                              for n in range(96))
            for late_vfr in (False,True):
                camera=root/("vfr.mov" if late_vfr else "camera.mov")
                extra=(["-vf","settb=1/6000,setpts='N*100+if(eq(N,95),0,if(eq(mod(N,6),2),61,if(eq(mod(N,6),5),-55,0)))'",
                        "-fps_mode","passthrough","-enc_time_base","1/6000","-video_track_timescale","6000",
                        "-bsf:v","setts=duration=100"] if late_vfr else [])
                subprocess.run([binary("ffmpeg"),"-v","error","-nostdin","-f","rawvideo","-pix_fmt","rgb24",
                    "-s","128x128","-r","60","-i","-",*extra,"-threads","1","-c:v","libx264","-bf","0",
                    "-pix_fmt","yuv420p",camera],input=camera_raw,check=True,timeout=20)
                delay=F(0)
                if late_vfr:
                    delayed=root/"late.mov"
                    run(binary("ffmpeg"),"-v","error","-nostdin","-itsoffset","0.4",
                        "-i",camera,"-map","0:v:0","-c","copy","-copyts",delayed)
                    camera=delayed;delay=F(2,5)
                meta=json.loads(run(binary("ffprobe"),"-v","error","-select_streams","v:0",
                    "-show_entries","stream=avg_frame_rate,time_base:frame=best_effort_timestamp",
                    "-show_streams","-show_frames","-of","json",camera))
                st=meta["streams"][0]
                pts=[F(st["time_base"])*f["best_effort_timestamp"] for f in meta["frames"]]
                self.assertEqual(F(st["avg_frame_rate"]),60)
                self.assertEqual(pts[0],delay)
                camraw=ffmpeg("-i",camera,"-an","-pix_fmt","gray","-threads","1",
                              "-fps_mode","passthrough","-f","rawvideo","-")
                ids=[sum(1<<b for b in range(8) if camraw[(i*128+64)*128+b*16+8]>125)
                     for i in range(len(pts))]
                self.assertEqual(ids,list(range(96)))
                ticks=[int(t*60+F(1,2)) for t in pts]
                wanted=list(range(12,72,2))
                want_cam=[ids[max(0,bisect_right(ticks,i)-1)] if F(i,60)>=delay else None for i in wanted]
                if late_vfr:
                    self.assertNotEqual(want_cam,[i-24 if i>=24 else None for i in wanted])
                style=dict(STYLE,showCamera=True,cameraAvoidClicks=False,mirrorCamera=False,
                           cameraPosition="top-left",cameraShape="square",cameraScale=.5,cameraBorderWidth=0)
                project=root/"project.json";out=root/"paired.mp4"
                project.write_text(json.dumps(dict(screen=screen.name,camera=camera.name,duration=1.6,
                    style=style,segments=[dict(start=.2,end=1.2,rate=1)])))
                for preview in (True,False):
                    with self.subTest(late_vfr=late_vfr,preview=preview):
                        run(sys.executable,"-B",CLI,"--project",project,"--output",out,
                            "--width",320,"--height",180,"--fps",30,
                            *(["--preview-job","--quality","draft"] if preview else []))
                        meta=json.loads(run(binary("ffprobe"),"-v","error","-select_streams","v:0",
                            "-show_entries","stream=time_base:frame=best_effort_timestamp","-of","json",out))
                        actual_pts=[F(meta["streams"][0]["time_base"])*f["best_effort_timestamp"] for f in meta["frames"]]
                        self.assertEqual(actual_pts,[F(i,30) for i in range(30)])
                        rgb=ffmpeg("-i",out,"-an","-pix_fmt","rgb24","-fps_mode","passthrough",
                                   "-threads","1","-f","rawvideo","-")
                        def pixel(i,y,x,c=0):return rgb[((i*180+y)*320+x)*3+c]
                        screen_ids=[sum(1<<b for b in range(8) if pixel(i,157,b*40+20)>125) for i in range(30)]
                        visible=[pixel(i,82,14,1)>140 and pixel(i,82,14,1)>pixel(i,82,14)+50 for i in range(30)]
                        cam_ids=[sum(1<<b for b in range(8) if pixel(i,51,int(6+(b+.5)*90/8))>125)
                                 if visible[i] else None for i in range(30)]
                        self.assertEqual(screen_ids,wanted)
                        self.assertEqual(cam_ids,want_cam)


if __name__=="__main__":
    unittest.main()
