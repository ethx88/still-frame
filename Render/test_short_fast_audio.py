"""A 4x one-step audio clip must not become an entirely empty tempo output."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import struct
import subprocess as sp
import sys
import unittest
import wave

from render import Graph, binary, edits

SR = 48000
CLI = Path(__file__).with_name("render.py").resolve()


class ShortFastAudio(unittest.TestCase):
    def context_count(self, segments):
        graph = Graph(Path("."), 60, edits({"segments": segments}, 4)[0])
        graph.audio("0", "system", 1, {"start_time": "0.000000"})
        return "\n".join(graph.lines).count("apad=pad_len=9600")

    def test_bounded_only_four_times_and_one_source_step(self):
        for rate, duration, expected in ((4, 1/30, 1), (4, 1/60, 1), (4, .04, 0),
                                         (2, 1/30, 0), (1.5, 1/30, 0),
                                         (1, 1/30, 0), (.5, 1/30, 0)):
            with self.subTest(rate=rate, duration=duration):
                self.assertEqual(self.context_count([dict(start=0, end=duration, rate=rate)]), expected)
        for count, expected in ((8, 8), (9, 0)):
            clips = [dict(start=i*.1, end=i*.1+1/30, rate=4) for i in range(count)]
            self.assertEqual(self.context_count(clips), expected)
        # Touching same-rate cuts become one longer audio run, not many pads.
        self.assertEqual(self.context_count([dict(start=0,end=1/30,rate=4),
                                              dict(start=1/30,end=2/30,rate=4)]), 0)

    def render(self, audible):
        with TemporaryDirectory(prefix="sf-short-fast-audio-") as tmp:
            work = Path(tmp)
            raw = bytearray(3*SR*4)
            def tone(a, b, hz, ch, amp, ramp=.003):
                for i in range(round(a*SR), round(b*SR)):
                    t = i/SR
                    gain = min(1, max(0,(t-a)/ramp), max(0,(b-t)/ramp))
                    v = round(amp*gain*math.sin(2*math.pi*hz*(t-a)))
                    struct.pack_into("<h", raw, (i*2+ch)*2, v)
            tone(.28,.32,563,0,18000)
            if audible:
                tone(1.4,1.44,997,0,22000,.002)
            # Unretained high-amplitude right-channel markers must not enter
            # the appended context from either side of the kept cut.
            tone(1.345,1.39,2587,1,24000)
            tone(1.45,1.495,3109,1,25000)
            tone(2.43,2.47,1733,1,18000)
            with wave.open(str(work/"tone.wav"),"wb") as f:
                f.setparams((2,2,SR,0,"NONE","not compressed"))
                f.writeframes(raw)
            sp.run([binary("ffmpeg"),"-nostdin","-v","error","-f","lavfi","-i",
                    "color=c=black:s=160x90:r=60:d=3","-i",work/"tone.wav",
                    "-c:v","libx264","-threads","2","-c:a","pcm_s16le",work/"screen.mov"],
                   check=True,timeout=30)
            project=work/"project.json"
            project.write_text(json.dumps(dict(screen="screen.mov",duration=3,
                segments=[dict(start=0,end=1,rate=1),dict(start=1.4,end=43/30,rate=4),
                          dict(start=1.8,end=2.99,rate=1)],
                style=dict(padding=0,cornerRadius=0,shadow=False,showCursor=False,showClicks=False))))
            output=work/"out.mp4"
            sp.run([sys.executable,"-B",CLI,"--project",project,"--output",output,
                    "--width","160","--height","90","--fps","60"],check=True,
                   stdout=sp.DEVNULL,timeout=30)
            raw_out=sp.check_output([binary("ffmpeg"),"-nostdin","-v","error","-i",output,
                              "-map","0:a:0","-f","s16le","-"],timeout=15)
            samples=struct.unpack("<%dh"%(len(raw_out)//2),raw_out)
            left,right=samples[::2],samples[1::2]
            def rms(x):
                return math.sqrt(sum(v*v for v in x)/len(x))
            self.assertGreater(rms(left[round(.28*SR):round(.32*SR)]),5000)
            self.assertGreater(rms(right[round(1.638*SR):round(1.678*SR)]),5000)
            self.assertEqual(max(map(abs,right[round(.96*SR):round(1.05*SR)])),0)
            middle=left[SR:SR+400]
            self.assertEqual(len(middle),400)
            if audible:
                self.assertGreater(rms(middle),5000)
            else:
                self.assertEqual(max(map(abs,middle)),0)

    def test_real_short_retained_tone(self):
        self.render(True)

    def test_silent_cut_does_not_read_neighbor_audio(self):
        self.render(False)


if __name__ == "__main__":
    unittest.main()
