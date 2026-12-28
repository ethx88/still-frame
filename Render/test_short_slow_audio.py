"""Short retained 0.5x audio must not become silence from an empty tempo flush."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import struct
import subprocess as sp
import unittest
import wave

from render import Graph, binary, edits

SR = 48000


class ShortSlowAudio(unittest.TestCase):
    def context_count(self, segments, expected_mid=0):
        graph = Graph(Path("."), 60, edits({"segments": segments}, 4)[0])
        graph.audio("0", "system", 1, {"start_time": "0.000000"})
        chain = "\n".join(graph.lines)
        slow = chain.count("apad=pad_len=3200,atempo=0.5")
        mid = chain.count("apad=pad_len=3200,atempo=1.5")
        self.assertEqual(mid, expected_mid)
        self.assertEqual(chain.count("apad=pad_len=3200"), slow + expected_mid)
        return slow

    def test_boundaries_and_exact_effective_runs(self):
        for rate, samples, expected in ((.5, 768, 1), (.5, 800, 1), (.5, 801, 0),
                                         (.5, 1600, 0), (.5, 4800, 0),
                                         (1, 800, 0), (1.5, 800, 0), (2, 800, 0),
                                         (4, 800, 0), (.25, 800, 0)):
            with self.subTest(rate=rate, samples=samples):
                self.assertEqual(self.context_count([dict(start=0, end=samples/SR, rate=rate)],
                                                    expected_mid=1 if rate==1.5 and samples==800 else 0),
                                 expected)
        for count, expected in ((8, 8), (9, 0)):
            clips = [dict(start=i*.1, end=i*.1+800/SR, rate=.5) for i in range(count)]
            self.assertEqual(self.context_count(clips), expected)
        # Touching same-rate pieces become one longer effective run.
        self.assertEqual(self.context_count([dict(start=0, end=800/SR, rate=.5),
                                             dict(start=800/SR, end=1600/SR, rate=.5)]), 0)

    def sample_case(self, audible, channel):
        # Distinct signed diagnostic blocks, not music. The opposite channel
        # has loud discarded neighbors around the 16ms retained slice.
        notes = bytearray(3*SR*4)
        def fill(a, b, ch, amp, seed):
            for i in range(a, b):
                v = amp if ((i-a)//17*13+seed)%7 < 3 else -amp
                struct.pack_into("<h", notes, (i*2+ch)*2, v)
        fill(9600, 12000, channel, 7000, 5)
        fill(105600, 108000, channel, 8500, 3)
        fill(64800, 66720, 1-channel, 25000, 1)
        fill(69120, 71040, 1-channel, 25000, 2)
        if audible:
            fill(67200, 67968, channel, 14000, 4)
        segments = [dict(start=0, end=.5, rate=1),
                    dict(start=1.4, end=1.416, rate=.5),
                    dict(start=2, end=2.5, rate=1)]
        expected_count = 24000+1536+24000
        with TemporaryDirectory(prefix="sf-short-slow-audio-") as tmp:
            work = Path(tmp)
            wav = work/"source.wav"
            with wave.open(str(wav),"wb") as f:
                f.setparams((2,2,SR,0,"NONE","not compressed"))
                f.writeframes(notes)
            graph = Graph(work, 60, edits({"segments":segments},3)[0])
            label = graph.audio("0","system",1,{"start_time":"0.000000"})
            spec = work/"graph.txt"
            spec.write_text(";\n".join(graph.lines))
            pcm = sp.check_output([binary("ffmpeg"),"-nostdin","-v","error","-i",wav,
                                   "-/filter_complex",spec,"-map",label,"-c:a","pcm_s16le",
                                   "-f","s16le","pipe:1"],timeout=30)
            arr = struct.unpack("<%dh"%(len(pcm)//2),pcm)
            self.assertEqual(len(arr),expected_count*2)
            self.assertEqual(pcm[:24000*4],notes[:24000*4])
            self.assertEqual(pcm[(24000+1536)*4:],notes[2*SR*4:round(2.5*SR)*4])
            self.assertFalse(any(arr[1-channel::2]),"Discarded opposite-channel samples leaked.")
            middle = arr[24000*2+channel:(24000+1536)*2:2]
            if audible:
                self.assertGreater(math.sqrt(sum(v*v for v in middle)/len(middle)),3500)
                self.assertGreater(max(middle),3000)
                self.assertLess(min(middle),-3000)
            else:
                self.assertFalse(any(middle),"Zero input was changed to audible output.")
            # Independent reference: physically slice bytes before the filter
            # and append only zero bytes (never the neighboring source).
            sliced = struct.unpack("<%dh"%(768*2),notes[67200*4:67968*4])
            clipped = struct.pack("<%df"%len(sliced),*(v/32768 for v in sliced))+bytes(3200*8)
            reference = sp.check_output([binary("ffmpeg"),"-nostdin","-v","error",
                                         "-f","f32le","-ar",str(SR),"-ac","2","-i","pipe:0",
                                         "-af","aformat=sample_fmts=fltp,atempo=0.5,apad=whole_len=1536,atrim=end_sample=1536,volume=1",
                                         "-c:a","pcm_s16le","-f","s16le","pipe:1"],
                                        input=clipped,timeout=30)
            self.assertEqual(pcm[24000*4:(24000+1536)*4],reference)

    def test_retained_diagnostic_left_and_right(self):
        for ch in (0,1):
            with self.subTest(channel=ch):
                self.sample_case(True,ch)

    def test_true_silence_and_excluded_neighbors(self):
        self.sample_case(False,0)


if __name__ == "__main__":
    unittest.main()
