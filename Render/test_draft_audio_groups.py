"""Exact audio boundaries and retry rules for high-fanout unmasked previews."""
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

import render

FLAGS = dict(STILLFRAME_FAST_DRAFT="1", STILLFRAME_FAST_DRAFT_AUDIO="1",
             STILLFRAME_DRAFT_AUDIO_GROUPS="1")


def tracks():
    return {"screen": {"video": {"avg_frame_rate":"30/1"},
                       "audio": {"codec_name":"aac", "sample_rate":"48000", "start_time":"0.228"}},
            "mic": {"audio": {"codec_name":"aac", "sample_rate":"44100", "start_time":"0.351"}}}


def clips(n=96, stride=.5, duration=.125):
    return [{"start":i*stride, "end":i*stride+duration, "rate":1} for i in range(n)]


def graph_for(segments):
    result = render.Graph(Path("."), 30, render.edits({"segments":segments}, 1000)[0])
    result.draft = result.allow_seek = True
    return result


@patch.dict(os.environ, FLAGS)
class Gates(unittest.TestCase):
    def test_scope_and_actual_branch_work(self):
        for segments, allowed in ((clips(),True), (clips(95),False), (clips(stride=.25),False),
                                  (clips(192, .5, .5),False), (clips(192),True)):
            self.assertEqual(graph_for(segments).use_audio_groups(tracks(), {}), allowed)
        for field, value in (("allow_seek",False), ("draft",False), ("masks",[object()])):
            graph = graph_for(clips())
            setattr(graph, field, value)
            self.assertFalse(graph.use_audio_groups(tracks(), {}))
        graph = graph_for(clips())
        for key in FLAGS:
            with patch.dict(os.environ, {key:"0"}):
                self.assertFalse(graph.use_audio_groups(tracks(), {}))
        for key, value in (("micVolume",0), ("systemVolume",0),
                           ("micNoiseReduction",True), ("normalizeAudio",True)):
            self.assertFalse(graph.use_audio_groups(tracks(), {key:value}))
        for kind in ("screen","mic"):
            for key, value in (("codec_name","flac"), ("sample_rate","32000"), ("start_time","-.25")):
                streams = tracks()
                streams[kind]["audio"][key] = value
                self.assertFalse(graph.use_audio_groups(streams, {}))
            streams = tracks()
            del streams[kind]["audio"]
            self.assertFalse(graph.use_audio_groups(streams, {}))

    def test_mic_only_vfr_and_each_clock_guard_independently(self):
        # VFR without system audio and half-sample cuts once changed AAC packet
        # timestamps despite identical decoded samples. Isolate each condition.
        mic_only = tracks()
        mic_only["screen"] = {"video":{"avg_frame_rate":"4320/599"}}
        for delta, streams, allowed in ((0,tracks(),True), (0,mic_only,False),
                                        (.5/48000,tracks(),False), (.5/48000,mic_only,False)):
            edits = clips()
            for k in ("start","end"):
                edits[10][k] += delta
            graph = graph_for(edits)
            self.assertEqual(graph.use_audio_groups(streams, {}), allowed)
        for end, rate in ((.126,1), (.125,2), (.15,1.5), (.000001,1)):
            edits = clips()
            edits[0].update(end=end,rate=rate)
            self.assertFalse(graph_for(edits).use_audio_groups(tracks(), {}))

    def test_exact_stereo_markers_and_discarded_neighbors(self):
        # Feed already-resampled lossless samples to the split stage. Include
        # both sides of all 96 clips and every ten-clip group boundary.
        source, expected, edits = bytearray(48*48000*4), bytearray(), []
        for i in range(96):
            a = i*24000 + 240
            b = a+6000
            for index, value in ((a-1,31000), (a,2500+i), (a+1,4000+i),
                                 (b-2,-3500-i), (b-1,-6500-i), (b,-31000)):
                struct.pack_into("<hh",source,index*4,value,-value)
            expected.extend(source[a*4:b*4])
            edits.append(dict(start=a/48000,end=b/48000,rate=1))
        with tempfile.TemporaryDirectory() as tmp:
            wav, spec = Path(tmp)/"input.wav", Path(tmp)/"audio.txt"
            with wave.open(str(wav),"wb") as f:
                f.setnchannels(2)
                f.setsampwidth(2)
                f.setframerate(48000)
                f.writeframes(source)
            for fast in (False, True):
                graph = graph_for(edits)
                graph.allow_seek = fast
                graph.grouped_audio = graph.use_audio_groups(tracks(), {})
                self.assertEqual(graph.grouped_audio, fast)
                label = graph.audio(0,"ascreen",1,{})
                spec.write_text(";\n".join(graph.lines))
                pcm = sp.check_output([render.binary("ffmpeg"),"-nostdin","-v","error","-i",wav,
                                       "-filter_complex_threads","4","-/filter_complex",spec,
                                       "-map",label,"-c:a","pcm_s16le","-f","s16le","-"],timeout=45)
                self.assertTrue(pcm == expected, "Changed a kept sample or included a discarded marker.")


WRAPPER = r"""
import os, signal, sys
from pathlib import Path
root = Path(os.environ["SF_TEST_DIR"])
path = Path("graph.txt")
graph = path.read_text()
grouped = "asplit@sf_ascreen_root=" in graph
assert grouped == ("asplit@sf_amic_root=" in graph)
with (root/"attempts").open("a") as log:
    print("grouped" if grouped else "flat",file=log)
mode = os.environ["SF_FAULT"]
if grouped:
    if mode == "filter":
        path.write_text(graph.replace("asplit@sf_ascreen_root=10","asplit@sf_ascreen_root=invalid",1))
    if mode in ("full","cancel"):
        print("[asplit@sf_ascreen_root @ 0xabc] Simulated filter error",file=sys.stderr,flush=True)
        if mode == "cancel":
            os.kill(os.getpid(),signal.SIGTERM)
        print("[out#0/mp4 @ 0xabc] Error closing file: No space left on device",file=sys.stderr)
        sys.exit(1)
    if mode == "unrelated":
        print("[in#0/mov @ 0xabc] Invalid input",file=sys.stderr)
        sys.exit(1)
real = os.environ["SF_REAL_ENCODER"]
os.execv(real,[real,*sys.argv[1:]])
"""


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = root = Path(directory.name)
        cls.real = render.binary("ffmpeg")
        sp.run([cls.real,"-nostdin","-v","error","-f","lavfi","-i","color=s=64x64:r=2:d=48",
                "-f","lavfi","-i","sine=f=997:r=48000:d=48","-threads","1",
                "-c:v","libx264","-c:a","aac",root/"screen.mov"],check=True,timeout=45)
        sp.run([cls.real,"-nostdin","-v","error","-i",root/"screen.mov","-vn","-c:a","copy",
                root/"mic.m4a"],check=True,timeout=30)
        (root/"project.json").write_text(json.dumps(dict(screen="screen.mov",mic="mic.m4a",
             duration=48,segments=clips(duration=.025),style=dict(padding=0,cornerRadius=0))))
        (root/"encoder").write_text("#!"+sys.executable+"\n"+WRAPPER)
        (root/"encoder").chmod(0o700)

    def run_case(self, mode, expected, status=0):
        root = self.root
        (root/"attempts").write_text("")
        out = root/"preview.mp4"
        out.write_bytes(b"previous")
        env = {**os.environ, **FLAGS, "STILLFRAME_FFMPEG":str(root/"encoder"),
               "SF_TEST_DIR":str(root), "SF_REAL_ENCODER":self.real, "SF_FAULT":mode}
        if mode == "off":
            env["STILLFRAME_DRAFT_AUDIO_GROUPS"] = "0"
        args = [sys.executable, "-B", Path(render.__file__), "--project",root/"project.json",
                "--output",out,"--quality","draft","--fps","30","--width","64","--height","64","--preview-job"]
        result = sp.run(args, env=env, capture_output=True, timeout=75)
        self.assertEqual(result.returncode,status,result.stderr[-300:])
        self.assertEqual((root/"attempts").read_text().splitlines(),expected)
        self.assertFalse(list(root.glob(".stillframe-*")))
        if status:
            self.assertEqual(out.read_bytes(),b"previous")
        return out.read_bytes()

    def test_real_filter_diagnostic_retries_flat_exactly_once(self):
        before = self.run_case("off",["flat"])
        self.assertTrue(self.run_case("normal",["grouped"]) == before)
        self.assertTrue(self.run_case("filter",["grouped","flat"]) == before)

    def test_never_retry_full_cancel_or_unrelated_encoder_failure(self):
        for fault, status in (("full",1),("cancel",130),("unrelated",1)):
            self.run_case(fault,["grouped"],status)


if __name__ == "__main__":
    unittest.main(verbosity=2)

