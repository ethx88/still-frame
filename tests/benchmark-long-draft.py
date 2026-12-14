"""Compare identical short edits early and late in an existing synthetic recording.

Measures draft rendering, not native playback or seek latency. Use synthetic,
constant-rate fixtures only. Pass a 60 fps, 1080p source for the standard case.
"""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]


def median(values):
    return round(statistics.median(values), 3)


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("synthetic_source", type=Path)
    p.add_argument("--early", type=int, default=12)
    p.add_argument("--late", type=int, default=552)
    p.add_argument("--seconds", type=int, default=6)
    p.add_argument("--repeats", type=int, default=3)
    a = p.parse_args()
    if not (0 < a.early < a.late and 1 <= a.seconds <= 60 and 1 <= a.repeats <= 9):
        p.error("Require 0 < early < late, 1–60 seconds, 1–9 repeats.")
    with TemporaryDirectory(prefix="stillframe-draft-long-") as folder:
        work = Path(folder)
        # Copy before timing: project assets must stay inside the project.
        media = work/"screen.mp4"
        shutil.copyfile(a.synthetic_source, media)
        duration = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", media], text=True))
        if a.late+a.seconds > duration:
            p.error("The synthetic file ends before the late edit.")
        log = {"early": [], "late": []}
        for i in range(a.repeats):
            cases = [("early", a.early), ("late", a.late)]
            for case, start in cases[::(-1 if i % 2 else 1)]:
                output, project = work/f"{case}.mp4", work/"project.json"
                project.write_text(json.dumps({
                    "screen": media.name, "duration": duration,
                    "segments": [{"start": start, "end": start+a.seconds, "rate": 1}],
                    "style": {"padding": 0, "cornerRadius": 0, "showCursor": False,
                              "showClicks": False, "showCamera": False, "systemVolume": 0}
                }))
                command = [sys.executable, "-B", str(ROOT/"Render/render.py"), "--project", str(project),
                           "--output", str(output), "--width", "960", "--height", "540", "--fps", "30",
                           "--quality", "draft", "--codec", "h264"]
                report = work/"render.json"
                actions = [(os.POSIX_SPAWN_OPEN, 1, str(report), os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)]
                before = time.monotonic()
                pid = os.posix_spawn(command[0], command, os.environ, file_actions=actions)
                _, status, usage = os.wait4(pid, 0)
                elapsed = time.monotonic()-before
                if status:
                    raise RuntimeError(f"{case} rendering failed: {report.read_text()}")
                result = json.loads(report.read_text())
                row = {"wallSeconds": round(elapsed, 3),
                       "cpuSeconds": round(usage.ru_utime+usage.ru_stime, 3),
                       "maxProcessRSSMiB": round(usage.ru_maxrss/(1024 if sys.platform == "linux" else 1024**2), 3)}
                if result["frames"] != a.seconds*30 or result["audio"]:
                    raise RuntimeError("Unexpected draft output: "+repr(result))
                # Decode outside timing; presentation cadence is checked per output frame.
                decoded = json.loads(sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_frames", "-show_streams", "-show_entries",
                    "frame=best_effort_timestamp:stream=time_base", "-of", "json", output], text=True))
                unit = Fraction(decoded["streams"][0]["time_base"])
                pts = [frame["best_effort_timestamp"]*unit for frame in decoded["frames"]]
                if pts != [Fraction(j, 30) for j in range(a.seconds*30)]:
                    raise RuntimeError(f"{case} draft has an unexpected frame cadence.")
                log[case].append(row)
                print(json.dumps({"case": case, "start": start, "trial": i+1, **row}), flush=True)
        print(json.dumps({case: {key: median([row[key] for row in cases]) for key in cases[0]}
                          for case, cases in log.items()}, indent=2))


if __name__ == "__main__":
    run()
