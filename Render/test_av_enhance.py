#!/usr/bin/env python3
"""Offline integration tests for camera composition, corner moves and the mixed soundtrack."""
import array
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
import wave

sys.dont_write_bytecode = True
from av_enhance import _placement, _positions, _pre_roll_excursion
from motion import Cut, Motion, Zoom, source_runs
from test_render import CLI, ffmpeg, frame, info, rgb, run, tone


class AudioRuns(unittest.TestCase):
    def test_only_exact_touching_same_rate_and_original_boundaries(self):
        cuts=[]
        for start,end,rate in [(0,.1,1.5),(.1,.33,1.5),(.330001,.5,1.5),(.5,.77,2),(.77,.88,2)]:
            cuts.append(Cut(start,end,rate,cuts[-1].stop if cuts else 0))
        runs=source_runs(cuts)
        self.assertEqual(runs, [(0,.33,1.5,cuts[0].offset,cuts[1].stop),
                               (.330001,.5,1.5,cuts[2].offset,cuts[2].stop),
                               (.5,.88,2,cuts[3].offset,cuts[4].stop)])
        self.assertEqual(sum(round(c.stop*48000)-round(c.offset*48000) for c in cuts),
                         sum(round(b*48000)-round(a*48000) for _,_,_,a,b in runs))


class CameraAndSound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="Stillframe AV ")
        cls.root = root = Path(cls.temp.name)
        ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=320x180:d=3:r=24",
               "-f", "lavfi", "-i", "sine=f=440:d=3:r=48000", "-c:v", "libx264",
               "-pix_fmt", "yuv420p", "-c:a", "aac", root/"screen.mov")
        ffmpeg("-f", "lavfi", "-i", "color=c=magenta:s=160x90:r=24:d=3",
               "-c:v", "libx264", root/"camera.mov")
        (root/"events.json").write_text(json.dumps({"events": [
            {"kind": "click", "t": 1, "x": .1, "y": .18}
        ]}))
        # Known rumble, speech-band tone and a very short transient at 900 ms.
        with wave.open(str(root/"mic.wav"), "wb") as track:
            track.setparams((1, 2, 48000, 0, "NONE", ""))
            values = array.array("h")
            for i in range(3*48000):
                t = i / 48000
                s = .12 * math.sin(math.tau * 25*t) + .035 * math.sin(math.tau * 880*t)
                if .9 <= t < .903:
                    s += .65 * math.sin(math.tau * 1900*t)
                values.append(round(s*32767))
            track.writeframes(values.tobytes())

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def render(self, name, style, **extra):
        source = self.root/"project.json"
        out = self.root/(name+".mp4")
        data = {"screen": "screen.mov", "duration": 3, **extra,
                "style": {"padding": 0, "cornerRadius": 0, "showClicks": False,
                          "showCursor": False, "cameraScale": .5, "cameraPosition": "top-left",
                          **style}}
        source.write_text(json.dumps(data))
        run(sys.executable, CLI, "--project", source, "--output", out,
            "--width", 320, "--height", 180, "--fps", 24)
        return out

    @staticmethod
    def pcm(path):
        return array.array("h", ffmpeg("-i", path, "-ac", 1, "-ar", "8000", "-f", "s16le", "pipe:1"))

    def test_shaped_inset_border(self):
        for shape in ("square", "rounded", "circle"):
            with self.subTest(shape=shape):
                path = self.render(shape, {"cameraShape": shape, "cameraBorderWidth": 5,
                                           "cameraBorderColor": "#00FF00"}, camera="camera.mov")
                pixels = frame(path, .7)
                self.assertGreater(rgb(pixels, 51, 8)[1], 195)      # green top border
                self.assertGreater(min(rgb(pixels, 51, 51)[::2]), 200)  # magenta center
                self.assertEqual(rgb(pixels, 8, 8)[1] > 180, shape == "square")
                self.assertEqual(rgb(pixels, 19, 17)[0] > 180, shape != "circle")

    def test_click_avoids_camera_and_returns(self):
        path = self.render("avoid", {"cameraScale": .3, "cameraAvoidClicks": True},
                           camera="camera.mov", events="events.json")
        # The short way from top left on a landscape frame is down, not across.
        for t, y in ((.36, 33), (.8, 98), (1.1, 147), (2.6, 33)):
            self.assertGreater(rgb(frame(path, t), 33, y)[0], 180, (t, y))
        self.assertLess(rgb(frame(path, 1.1), 33, 33)[0], 30)

    def test_avoidance_obeys_cuts_and_zoom(self):
        cuts = [Cut(1, 2, 1, 0)]
        corners = _positions("top-left", 6, 320, 180, 54)
        motion = Motion(cuts, [Zoom(1, 2, .7, .7, 2)], 24)
        removed = [(.5, .1, .15, "click"), (1.5, .1, .15, "click")]
        self.assertEqual(_placement(corners, removed, cuts, motion, 320, 180, 320, 180, 54), (6, 6))

    def test_pre_roll_reuses_eased_steps_and_return(self):
        path = [(0, (1088, 528)), (1.37, (1088, 26)), (2.76, (1088, 528))]
        a = (1.5, 1.88, 1171, 360)
        b = (1.71, 2.09, 1171, 611)
        for fps in (24, 30, 60):
            with self.subTest(fps=fps):
                out = _pre_roll_excursion(path, [a,b], fps, 166, 25.2)
                self.assertEqual(out[::2], path[::2])
                self.assertEqual(out[1][1], path[1][1])
                self.assertLess(out[1][0]+.26, a[0])
                advance = (path[1][0]-out[1][0])*fps
                self.assertAlmostEqual(advance, round(advance))
                self.assertLessEqual(advance, .26*fps)
                self.assertEqual(_pre_roll_excursion(path, [b], fps, 166, 25.2), path)
                early = (1.27, 1.36, 1171, 360)
                self.assertEqual(_pre_roll_excursion(path, [early,a,b], fps, 166, 25.2), path)

    def test_pre_roll_leaves_solo_cut_zoom_and_crowded_routes(self):
        cuts = [Cut(0, 3.1, 1, 0)]
        corners = _positions("bottom-right", 26, 1280, 720, 166)
        a = (1.5,1171/1280,.5,"click")
        b = (1.71,1171/1280,611/720,"click")
        def place(events, cuts, zooms, lead):
            return _placement(corners, events, cuts, Motion(cuts,zooms,60),
                              1280,720,1280,720,166,pre_roll=lead)
        self.assertNotEqual(place([a,b], cuts, [], True), place([a,b], cuts, [], False))
        self.assertEqual(place([b], cuts, [], True), place([b], cuts, [], False))
        for runs, zooms in (([Cut(0,1.5,1,0), Cut(1.6,3.1,1,1.5)], []),
                            (cuts, [Zoom(.5,2,.5,.5,1.6)]),
                            ([Cut(0,3.1,2,0)], [])):
            self.assertEqual(place([a,b], runs, zooms, True), place([a,b], runs, zooms, False))
        crowded = [(i/100,.5,.5,"click") for i in range(65)] + [a,b]
        self.assertEqual(place(crowded, cuts, [], True), place(crowded, cuts, [], False))

    def test_mic_cleanup_preserves_timing_and_band(self):
        plain = self.pcm(self.render("plain", {"systemVolume": 0}, mic="mic.wav"))
        clean = self.pcm(self.render("clean", {"systemVolume": 0, "micNoiseReduction": True}, mic="mic.wav"))
        self.assertLess(tone(clean[8000:16000], 25), tone(plain[8000:16000], 25) * .25)
        self.assertGreater(tone(clean[8000:16000], 880), tone(plain[8000:16000], 880) * .65)
        peak = lambda pcm: max(range(len(pcm)), key=lambda i: abs(pcm[i]))
        self.assertLess(abs(peak(clean) - peak(plain)), 40)  # less than 5 ms, not the 25 ms FFT delay
        self.assertEqual(len(plain), len(clean))

    def test_normalized_mix_and_mute(self):
        normalized = self.render("normal", {"systemVolume": .08, "normalizeAudio": True})
        samples = self.pcm(normalized)
        self.assertGreater(tone(samples[8000:16000], 440), 2500)
        self.assertLess(max(map(abs, samples)), 31000)
        self.assertEqual(int(info(normalized)["streams"][1]["sample_rate"]), 48000)
        muted = self.render("muted", {"micVolume": 0, "systemVolume": 0,
                                       "normalizeAudio": True, "micNoiseReduction": True}, mic="mic.wav")
        self.assertEqual(len(info(muted)["streams"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
