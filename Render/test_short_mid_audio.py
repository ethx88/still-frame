"""A bounded 1.5x retained audio fragment must not vanish at the tempo flush."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import struct
import subprocess as sp
import unittest
import wave

from render import Graph, binary, edits

SR = 48000


class ShortMidAudio(unittest.TestCase):
    def contexts(self, cuts, expected_slow=0):
        graph = Graph(Path("."), 60, edits({"segments": cuts}, 4)[0])
        graph.audio("0", "system", 1, {"start_time": "0.000000"})
        chain = "\n".join(graph.lines)
        mid = chain.count("apad=pad_len=3200,atempo=1.5")
        slow = chain.count("apad=pad_len=3200,atempo=0.5")
        self.assertEqual(slow, expected_slow)
        self.assertEqual(chain.count("apad=pad_len=3200"), mid + expected_slow)
        return mid

    def test_exact_rate_bounds_and_effective_run_limit(self):
        for rate, samples, expected in ((1.5, 400, 1), (1.5, 800, 1),
                                         (1.5, 960, 1), (1.5, 961, 0),
                                         (1.5, 1000, 0), (1.5, 1200, 0),
                                         (1.5, 4800, 0), (.5, 800, 0),
                                         (1, 800, 0), (2, 800, 0),
                                         (4, 800, 0)):
            with self.subTest(rate=rate, samples=samples):
                self.assertEqual(self.contexts([dict(start=0,end=samples/SR,rate=rate)],
                                               expected_slow=1 if rate==.5 and samples==800 else 0), expected)
        # Fractional endpoints can round to 960 retained source samples
        # yet round their edited duration to 641. The output bound is independent.
        self.assertEqual(self.contexts([dict(start=.51/SR,end=961.49/SR,rate=1.5)]), 0)
        for count, expected in ((8,8),(9,0)):
            self.assertEqual(self.contexts([dict(start=i*.1,end=i*.1+.02,rate=1.5)
                                             for i in range(count)]), expected)
        self.assertEqual(self.contexts([dict(start=0,end=.01,rate=1.5),
                                        dict(start=.01,end=.02,rate=1.5)]), 1)
        self.assertEqual(self.contexts([dict(start=0,end=.02,rate=1.5),
                                        dict(start=.02,end=.04,rate=1.5)]), 0)

    def samples(self, channel, audible, label):
        # Independent signed nonmusical diagnostic blocks. The original
        # retained event is on one channel; strong opposite-channel markers
        # lie outside the retained slice and must never enter the context.
        source = bytearray(3*SR*4)

        def fill(a,b,ch,amp,seed):
            for i in range(a,b):
                sign = 1 if ((i-a)//17*13+seed)%7 < 3 else -1
                struct.pack_into("<h",source,(i*2+ch)*2,sign*amp)

        fill(9600,12000,channel,7000,5)
        fill(105600,108000,channel,8500,3)
        fill(55200,57120,1-channel,25000,1)
        fill(59040,60960,1-channel,25000,2)
        if audible:
            fill(57600,58560,channel,14000,4)
        cuts = [dict(start=0,end=1,rate=1),dict(start=1.2,end=1.22,rate=1.5),
                dict(start=1.8,end=2.8,rate=1)]
        with TemporaryDirectory(prefix="sf-short-mid-audio-") as tmp:
            work=Path(tmp)
            with wave.open(str(work/"source.wav"),"wb") as f:
                f.setparams((2,2,SR,0,"NONE","not compressed"));f.writeframes(source)
            graph=Graph(work,60,edits({"segments":cuts},3)[0])
            out=graph.audio("0",label,1,{"start_time":"0.000000"})
            (work/"graph.txt").write_text(";\n".join(graph.lines))
            pcm=sp.check_output([binary("ffmpeg"),"-nostdin","-v","error","-i",work/"source.wav",
                                 "-/filter_complex",work/"graph.txt","-map",out,"-c:a","pcm_s16le",
                                 "-f","s16le","-"],timeout=30)
        self.assertEqual(len(pcm),(48000+640+48000)*4)
        self.assertEqual(pcm[:48000*4],source[:48000*4])
        self.assertEqual(pcm[(48000+640)*4:],source[86400*4:134400*4])
        words=struct.unpack("<%dh"%(len(pcm)//2),pcm)
        self.assertFalse(any(words[1-channel::2]),"Discarded opposite-channel samples leaked.")
        middle=words[48000*2+channel:(48000+640)*2:2]
        if audible:
            self.assertGreater(math.sqrt(sum(v*v for v in middle)/len(middle)),3500)
            self.assertGreater(max(middle),3000)
            self.assertLess(min(middle),-3000)
        else:
            self.assertFalse(any(middle),"True digital silence became audible.")
        # Slice original samples outside the graph, append only zero values,
        # and run the existing tempo and bounded output trim as a reference.
        kept=struct.unpack("<%dh"%(960*2),source[57600*4:58560*4])
        raw=struct.pack("<%df"%len(kept),*(v/32768 for v in kept))+bytes(3200*8)
        ref=sp.check_output([binary("ffmpeg"),"-nostdin","-v","error","-f","f32le","-ar",str(SR),
                             "-ac","2","-i","pipe:0","-af",
                             "aformat=sample_fmts=fltp,atempo=1.5,apad=whole_len=640,atrim=end_sample=640,volume=1",
                             "-c:a","pcm_s16le","-f","s16le","-"],input=raw,timeout=30)
        self.assertEqual(pcm[48000*4:(48000+640)*4],ref)

    def test_signed_retained_event_left_and_right(self):
        for label,ch in (("system",0),("mic",1)):
            with self.subTest(label=label):self.samples(ch,True,label)

    def test_true_silence_and_discarded_neighbors(self):
        for label,ch in (("system",0),("mic",1)):
            with self.subTest(label=label):self.samples(ch,False,label)


if __name__ == "__main__":
    unittest.main()
