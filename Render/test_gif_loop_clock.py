"""Actual GIF packet clocks at the default 15 fps repeat without added hold."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest

from test_render import CLI, binary, ffmpeg, info


def round_cs(i, fps):
    return int(Fraction(i * 100, fps) + Fraction(1, 2))


class GifLoopClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="sf-gif-clock-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder = Path(cls.tmp.name)
        # Real moving numbered binary luma markers; an audio stream is
        # present but GIF exports must contain no audio.
        source = cls.folder/"source.yuv"
        width, height = 96, 64
        with source.open("wb") as f:
            for n in range(120):
                frame = bytearray([82])*(width*height)
                for bit in range(7):
                    lo, hi = bit*width//7, (bit+1)*width//7
                    for y in range(30,60):
                        frame[y*width+lo:y*width+hi] = bytes([220 if n&(1<<bit) else 24])*(hi-lo)
                f.write(frame)
                f.write(bytes([128])*(width*height//2))
        ffmpeg("-f","rawvideo","-pix_fmt","yuv420p","-s","96x64","-r","60","-i",source,
               "-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-t","2",
               "-c:v","libx264","-preset","ultrafast","-threads","2",
               "-pix_fmt","yuv420p","-c:a","pcm_s16le",cls.folder/"screen.mov")

    def packet_clock(self, n, fps):
        folder=self.folder
        p=folder/"project.json"
        p.write_text(json.dumps(dict(screen="screen.mov",duration=2,
                     segments=[dict(start=0,end=n/fps,rate=1)],
                     style=dict(aspect="source",padding=0,cornerRadius=0,shadow=False,
                                showCursor=False,showClicks=False))))
        target=folder/f"{fps}-{n}.gif"
        sp.run([sys.executable,"-B",CLI,"--project",str(p),"--output",str(target),
                "--width","96","--height","64","--fps",str(fps)],
               check=True,capture_output=True,timeout=30)
        streams=info(target)["streams"]
        self.assertEqual([s["codec_name"] for s in streams],["gif"])
        self.assertEqual(streams[0]["time_base"],"1/100")
        packets=json.loads(sp.check_output([binary("ffprobe"),"-v","error","-select_streams","v:0",
                           "-show_packets","-show_entries","packet=pts,duration","-of","json",target]))["packets"]
        starts=[int(v["pts"]) for v in packets]
        delays=[int(v["duration"]) for v in packets]
        self.assertEqual(starts,[round_cs(i,fps) for i in range(n)])
        self.assertEqual(delays[:-1],[b-a for a,b in zip(starts,starts[1:])])
        self.assertTrue(all(v>0 for v in delays))
        self.assertIn(b"NETSCAPE2.0\x03\x01\x00\x00\x00",target.read_bytes())
        return starts,delays

    def test_default_gif_exact_quantized_loop_end(self):
        for n in (1,2,3,4,5,8,17):
            with self.subTest(frames=n):
                starts,delays=self.packet_clock(n,15)
                self.assertEqual(delays,[round_cs(i+1,15)-round_cs(i,15) for i in range(n)])
                self.assertEqual(sum(delays),round_cs(n,15))

    def test_other_explicit_gif_frame_rates_keep_final_delay(self):
        for fps,n in ((24,5),(25,5),(30,2),(60,5)):
            with self.subTest(fps=fps,frames=n):
                _,delays=self.packet_clock(n,fps)
                self.assertEqual(delays[-1],max(1,round(100/fps)))


if __name__=="__main__":
    unittest.main()
