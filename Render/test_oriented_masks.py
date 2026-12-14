"""Refuse masked output rather than guessing display-matrix coordinates."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from render import binary, mask_source_upright, probe

CLI=Path(__file__).with_name("render.py")


class MaskOrientation(unittest.TestCase):
    def test_transform_detection(self):
        self.assertTrue(mask_source_upright({}))
        for stream in ({"tags":{"rotate":"90"}},{"tags":{"rotate":"NaN"}},
                       {"side_data_list":[{"side_data_type":"Display Matrix","rotation":0}]},
                       {"side_data_list":[{"side_data_type":"Display Matrix","rotation":0,
                        "displaymatrix":"a: -65536 0 0\nb: 0 65536 0\nc: 0 0 1073741824"}]}):
            self.assertFalse(mask_source_upright(stream))
        self.assertTrue(mask_source_upright({"side_data_list":[{"side_data_type":"Display Matrix",
                        "displaymatrix":"a: 65536 0 0\nb: 0 65536 0\nc: 0 0 1073741824"}]}))

    def test_real_rotated_movie_does_not_publish_masked_export(self):
        with TemporaryDirectory(prefix="sf-orientation-") as d:
            p=Path(d)
            plain=p/"plain.mov"
            moved=p/"rotated.mov"
            cmd=[binary("ffmpeg"),"-v","error","-y"]
            subprocess.run(cmd+["-f","lavfi","-i",
                "color=c=0x334466:s=320x180:r=30:d=1,drawbox=x=30:y=50:w=40:h=30:c=red:t=fill",
                "-c:v","libx264",plain],check=True,timeout=30)
            subprocess.run(cmd+["-display_rotation:v:0","90","-i",plain,"-map","0:v:0",
                "-c","copy",moved],check=True,timeout=30)
            self.assertFalse(mask_source_upright(probe(moved)[0]["video"]))
            mask={"kind":"solid","start":0,"end":1,"x":.267,"y":.770,"width":.19,"height":.15}
            project={"duration":1,"screen":moved.name,
                "segments":[{"start":0,"end":1,"rate":1}],"masks":[mask]}
            seed=p/"project.json"
            seed.write_text(json.dumps(project))
            today=p/"previous.mp4"
            today.write_bytes(b"protect existing output")
            err=subprocess.run([sys.executable,"-B",CLI,"--project",seed,"--output",today,
                "--width","180","--height","320","--fps","30"],capture_output=True,timeout=30)
            self.assertNotEqual(err.returncode,0)
            self.assertIn(b"Normalize the rotated or mirrored recording",err.stderr)
            self.assertEqual(today.read_bytes(),b"protect existing output")
            swift=os.environ.get("STILLFRAME_TEST_SWIFT_TRACKER")
            if swift:
                maskfile=p/"seed.json"; output=p/"trace.json"
                maskfile.write_text(json.dumps(mask))
                result=subprocess.run([swift,"--source",moved,"--mask",maskfile,"--output",output],
                                      capture_output=True,timeout=30)
                self.assertNotEqual(result.returncode,0)
                self.assertIn(b"Normalize rotated or mirrored media",result.stderr)
                self.assertFalse(output.exists())
            try:
                import cv2
            except ImportError:
                cv2=None
            if cv2 is not None:
                seedfile=p/"cv-seed.json"; trace=p/"cv-trace.json"
                seedfile.write_text(json.dumps(mask))
                result=subprocess.run([sys.executable,"-B",CLI.with_name("track_mask.py"),"--source",moved,
                                       "--mask",seedfile,"--output",trace],capture_output=True,timeout=30)
                self.assertNotEqual(result.returncode,0)
                self.assertIn(b"Normalize rotated or mirrored media",result.stderr)
                self.assertFalse(trace.exists())
            project["screen"]=plain.name
            seed.write_text(json.dumps(project))
            subprocess.run([sys.executable,"-B",CLI,"--project",seed,"--output",today,
                "--width","320","--height","180","--fps","30"],check=True,timeout=30,stdout=subprocess.DEVNULL)
            self.assertEqual(today.read_bytes()[4:8],b"ftyp")


    def test_vertical_reflection_zero_angle_does_not_replace_export(self):
        with TemporaryDirectory(prefix="sf-reflection-") as folder:
            base=Path(folder)
            plain, mirrored, out=(base/name for name in ("plain.mov","flip.mov","previous.mp4"))
            ff=[binary("ffmpeg"),"-v","error","-y"]
            subprocess.run(ff+["-f","lavfi","-i",
                "color=c=0x334466:s=320x192:r=30:d=1,drawbox=x=20:y=28:w=24:h=20:c=red:t=fill,"
                "drawbox=x=260:y=130:w=36:h=24:c=green:t=fill",
                "-c:v","libx264","-crf","10",plain],check=True,timeout=30)
            subprocess.run(ff+["-display_vflip:v:0","-i",plain,"-map","0:v:0","-c","copy",mirrored],
                           check=True,timeout=30)
            props=probe(mirrored)[0]["video"]
            matrix=next(m for m in props["side_data_list"] if m["side_data_type"]=="Display Matrix")
            items=[int(n) for line in matrix["displaymatrix"].strip().splitlines()
                   for n in line.split(":",1)[1].split()]
            self.assertEqual(matrix["rotation"],0)
            self.assertEqual(items,[65536,0,0,0,-65536,0,0,0,1073741824])
            self.assertLess(items[0]*items[4]-items[1]*items[3],0)
            self.assertFalse(mask_source_upright(props))

            def frame(path, untransformed=False):
                return subprocess.check_output(ff+ (["-noautorotate"] if untransformed else []) +
                    ["-i",path,"-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=30)

            def red_bbox(raw):
                hits=[i//3 for i in range(0,len(raw),3)
                      if raw[i]>175 and raw[i+1]<70 and raw[i+2]<70]
                rows,cols=[v//320 for v in hits],[v%320 for v in hits]
                return min(cols),min(rows),max(cols)+1,max(rows)+1

            original=frame(plain)
            self.assertEqual(original,frame(mirrored,untransformed=True))
            self.assertEqual(red_bbox(original),(20,28,44,48))
            self.assertEqual(red_bbox(frame(mirrored)),(20,144,44,164))
            mask={"kind":"solid","start":0,"end":1,"x":19/320,"y":143/192,"width":26/320,"height":22/192}
            project=base/"project.json"
            project.write_text(json.dumps({"screen":mirrored.name,"duration":1,"masks":[mask]}))
            prior=b"an existing verified export"
            out.write_bytes(prior)
            proc=subprocess.run([sys.executable,"-B",CLI,"--project",project,"--output",out,
                "--width","320","--height","192","--fps","30"],capture_output=True,timeout=30)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn(b"Normalize the rotated or mirrored recording",proc.stderr)
            self.assertEqual(out.read_bytes(),prior)
            swift=os.environ.get("STILLFRAME_TEST_SWIFT_TRACKER")
            if swift:
                seed, trace=base/"seed.json",base/"trace.json"
                seed.write_text(json.dumps(mask))
                trace.write_bytes(b"previous path")
                proc=subprocess.run([swift,"--source",mirrored,"--mask",seed,"--output",trace],
                                    capture_output=True,timeout=30)
                self.assertNotEqual(proc.returncode,0)
                self.assertIn(b"Normalize rotated or mirrored media",proc.stderr)
                self.assertEqual(trace.read_bytes(),b"previous path")


if __name__=="__main__":
    unittest.main(verbosity=2)
