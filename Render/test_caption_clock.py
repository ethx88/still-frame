"""Burn-in frame membership, independent of the centisecond ASS clock."""
from fractions import Fraction as F
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import art
from motion import Cut
from render import Graph, edits, probe
from test_render import binary, ffmpeg

STYLE = dict(padding=0, cornerRadius=0, shadow=False, showCursor=False, showClicks=False)
W, H = 320, 180


def events(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Dialogue:"):
            _, start, end, *_, text = line.split(",", 9)
            def stamp(val):
                h, m, s = val.split(":")
                return 3600 * int(h) + 60 * int(m) + F(s)
            rows.append((stamp(start), stamp(end), text))
    return rows


def expected(clock, spans, cue):
    # Independently invert the output clock and test the original half-open
    # source interval. Keep all intermediates exact.
    for a, b, r in spans:
        a, b, r = map(F, (a, b, r))
        d = (b-a)/r
        if clock < d:
            t = a + clock*r
            return F(cue[0]) <= t < F(cue[1])
        clock -= d
    return False


class CaptionClock(unittest.TestCase):
    def test_rational_cfr_membership_and_fragment_order(self):
        raw_cuts = [(".011", ".641", "1"), (".803", "1.624", "1.5"),
                    ("1.772", "3.501", "2"), ("3.541", "3.804", ".5"),
                    ("3.874", "3.973", "4")]
        raw_rows = [(".035", ".130", "escape {safe} \\ txt"),
                    (".130", "1.201", "adjacent"), (".500", "1.983", "overlap"),
                    ("1.700", "1.728", "cut gap"), ("2.037", "3.909", "cross cut"),
                    ("3.934", "3.973", "tail")]
        cuts, _, caps = edits(dict(segments=[dict(start=float(a), end=float(b), rate=float(r))
                                            for a, b, r in raw_cuts],
                                   captions=[dict(start=float(a), end=float(b), text=t)
                                             for a, b, t in raw_rows]), 4)
        text_out = [t.replace("{", "｛").replace("}", "｝").replace("\\", "＼")
                    for _, _, t in raw_rows]
        with tempfile.TemporaryDirectory() as td:
            doc = Path(td)/"timing.ass"
            for fps in (1, 15, 23, 24, 25, 29, 30, 48, 50, 59, 60):
                with self.subTest(fps=fps):
                    n = max(1, round(cuts[-1].stop*fps))
                    art.captions(doc, caps, cuts, W, H, fps, n)
                    ass = events(doc)
                    for i in range(n):
                        tick = F(i, fps)
                        want = [text for row, text in zip(raw_rows, text_out)
                                if expected(tick, raw_cuts, row)]
                        self.assertEqual([s for a,b,s in ass if a<=tick<b], want,
                                         (fps, i, tick))

    def test_centisecond_and_no_frame_controls(self):
        cuts = [Cut(0, 1, 1, 0)]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"text.ass"
            for fps in (24, 30, 60):
                n = fps
                self.assertFalse(art.captions(path, [(0.031, 0.032, "absent")],
                                              cuts, W, H, fps, n))
                self.assertEqual(events(path), [])
                self.assertTrue(art.captions(path, [(0, .001, "first"),
                    (.031, .034, "single"), (.1, .2, "boundary")], cuts, W, H, fps, n))
                def membership(a, b):
                    return [i for i in range(n) if a <= F(i, fps) < b]
                for a, b, s in events(path):
                    want = {"first":[0], "single":[fps//30],
                            "boundary":membership(F(".1"), F(".2"))}
                    self.assertEqual(membership(a,b), want[s])
                self.assertEqual(len(events(path)), 2 if fps == 24 else 3)

    def test_hand_authored_speed_retains_legacy_clock(self):
        c = [Cut(.101, 1, 1.7, 0)]
        with tempfile.TemporaryDirectory() as td:
            f = Path(td)/"text.ass"
            self.assertTrue(art.captions(f, [(.216, .553, "legacy")], c, W, H, 30, 16))
            self.assertEqual(events(f), [(F(".07"), F(".27"), "legacy")])

    def test_real_filter_lattice_with_ntsc_source_and_decor(self):
        # 59.94 is an input rate, not an app output preset. B-frames provide
        # decode-order variation; only presentation timestamps matter.
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            mov = p/"screen.mov"
            ffmpeg("-f","lavfi","-i",f"color=c=navy:s={W}x{H}:r=60000/1001:d=1",
                   "-threads","2","-c:v","libx264","-bf","2","-pix_fmt","yuv420p",mov)
            st={"screen":probe(mov)[0]}
            cuts=[Cut(0, 1, 1, 0)]
            cap=[(.066,.266,"Cắt đúng nhịp")]
            for fps, decorated in ((24,False),(30,True),(60,False),(60,True),(15,True)):
                with self.subTest(fps=fps,decorated=decorated):
                    work=p/f"{fps}-{decorated}";work.mkdir()
                    g=Graph(work,fps,cuts)
                    style={**STYLE, "padding":.08,"cornerRadius":6,"borderWidth":2,"borderColor":"#566882"} if decorated else STYLE
                    self.assertFalse(g.compose({"screen":mov},st,style,[],cap,W,H,False))
                    f=work/"graph.txt"
                    f.write_text(";".join(x.replace("ass=filename", "showinfo,ass=filename")
                                          for x in g.lines))
                    r=subprocess.run([binary("ffmpeg"),"-nostdin","-hide_banner","-loglevel","info",
                        "-filter_complex_threads","2",*g.inputs,"-/filter_complex","graph.txt",
                        "-map","[out]","-f","rawvideo","-pix_fmt","gray","-fps_mode","passthrough","pipe:1"],
                        cwd=work,capture_output=True,timeout=45,check=True)
                    msg=r.stderr.decode(errors="replace")
                    self.assertIn(f"time_base: 1/{fps}, frame_rate:",msg)
                    self.assertEqual([int(pts) for pts in re.findall(r"showinfo[^\n]+n:\s*\d+\s+pts:\s*(\d+)",msg)],
                                     list(range(fps)))
                    self.assertEqual(len(r.stdout),W*H*fps)
                    white = [i for i in range(fps)
                             if any(max(r.stdout[i*W*H+y*W+W//5:i*W*H+y*W+4*W//5]) > 170
                                    for y in range(3*H//4, H))]
                    self.assertEqual(white,[i for i in range(fps) if F(".066") <= F(i, fps) < F(".266")])


if __name__ == "__main__":
    unittest.main()
