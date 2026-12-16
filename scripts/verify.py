"""Portable checks: source, release UI, disposable launch and real codec paths."""
import argparse
import ast
from contextlib import nullcontext
import json
import os
from pathlib import Path
import plistlib
import shutil
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build_mac as mac
import session

ROOT = mac.ROOT
DUMMY = "0" * 64


def run(cmd, cwd=ROOT):
    print("•", " ".join(str(c) for c in cmd[:4]), flush=True)
    sp.run(cmd, check=True, cwd=cwd)


def check_assembly(tmp, tools):
    # Verify the exact resources a Finder-launched app receives, using no
    # actual recorder and no existing pictures, movies or projects.
    src = tmp / "Stillframe QA.app/Contents/Resources/Studio"
    mac.stage_runtime(src, tools)
    needed = ("UI/main.tsx", "UI/editor.tsx", "Core/timeline.mjs", "Core/source-motion.mjs", "scripts/check-capture-motion.py", "Demo/events.json",
              "Demo/screen.mov", "Demo/camera.mov", "Render/render.py", "Render/draft_seek.py", "Render/track_mask.py", "bridge.mjs", "subtitles.mjs", "session.py")
    for name in needed:
        mac.require((src / name).is_file(), f"Not staged: {name}")
    mac.require(not (src / "UI/connection.ts").exists(), "Connection file leaked into resources")
    for file in src.rglob("*"):
        mac.require(".test." not in file.name and "fixture" not in file.name, "Fixture in runtime")
    for bundle_id in (mac.APP_ID, mac.CAPTURE_ID):
        obj = plistlib.loads(plistlib.dumps(mac.info("Test", bundle_id, "test")))
        ui_version = json.loads((ROOT / "UI/nsh.json").read_text())["version"]
        mac.require(obj["CFBundleShortVersionString"] == ui_version, "Inconsistent bundle versions")
        for key in ("NSMicrophoneUsageDescription", "NSCameraUsageDescription", "NSAudioCaptureUsageDescription"):
            mac.require(obj[key], f"Missing {key}")
    work = tmp / "preview"
    ui = session.stage_ui(src, work, DUMMY)
    mac.require((ui / "connection.ts").stat().st_mode & 0o777 == 0o600, "Wrong connection file permissions")
    manifest = json.loads((ui / "nsh.json").read_text())
    mac.require(manifest["id"] == session.HOST_ID, "Bundle IDs out of sync")
    for rule in manifest["capabilities"]["network"]["http"]:
        mac.require(rule["host"] == "127.0.0.1" and rule["port"] == session.PORT, "Incorrect network rule")
    # A production build omits tests; run headless tests separately on a clean copy.
    if tools.get("nsh"):
        run([tools["nsh"], "build", ".", "--release", "-o", str(work / "release")], cwd=ui)
        mac.require((work / "release/bundle.nshc").stat().st_size > 0, "Empty NSH bundle")
        test_ui = session.stage_ui(ROOT, tmp / "tests", DUMMY, tests=True)
        shutil.copyfile(ROOT / "UI/connection.example.ts", test_ui / "connection.ts")
        if list(test_ui.glob("*.test.ts*")):
            run([tools["nsh"], "test", "--release", "."], cwd=test_ui)
    else:
        print("SKIP: NSH CLI not installed. Install Native Shell 0.9.x and use --require-nsh.")
    return src


def check_session(src, tmp, tools):
    if not Path("/usr/bin/curl").is_file():
        print("SKIP: launch probe needs /usr/bin/curl.")
        return
    # Replace just the unavailable AppKit window and camera helper. The
    # bridge, launch path resolution, HTTP readiness and demo flow are real.
    helper = src.parent.parent / "Helpers/Stillframe Capture.app/Contents/MacOS/stillframe-capture"
    helper.parent.mkdir(parents=True)
    helper.write_text("#!/bin/sh\nexit 1\n")
    helper.chmod(0o700)
    tracker = helper.parents[2].parent / "stillframe-track-swift"
    tracker.write_text("#!/bin/sh\nexit 1\n")
    tracker.chmod(0o700)
    client = tmp / "demo-client.py"
    client.write_text('''
import http.client, json, pathlib, re, sys
conn = http.client.HTTPConnection("127.0.0.1", int(sys.argv[1]), timeout=5)
text = pathlib.Path("UI/connection.ts").read_text()
token = re.search(r'bridgeToken = "([a-f0-9]+)"', text)[1]
conn.request("POST", "/api/demo", "{}", {"X-Stillframe":token,"Content-Type":"application/json"})
response = conn.getresponse()
assert response.status == 200 and json.loads(response.read())["project"]["duration"] > 0
conn.close()
''')
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    def fake_window(_nsh, source, work, token):
        session.stage_ui(source, work, token)
        return [sys.executable, str(client), str(port)]
    url = f"http://127.0.0.1:{port}/api/status"
    local = dict(tools)
    local.setdefault("nsh", tools["node"])
    # The no-NSH mode tests only the bridge with an injected window, not a CLI.
    cli_probe = nullcontext() if "nsh" in tools else patch.object(session, "require_nsh_version")
    previous = os.umask(0o077)
    try:
        with cli_probe, patch.object(session, "PORT", port), patch.object(session, "HEALTH", url), \
             patch.object(session, "app_command", fake_window), \
             patch.dict(os.environ, {"STILLFRAME_DATA": str(tmp / "temporary demo")}):
            session.launch(src, local)
    finally:
        os.umask(previous)
    files = list((tmp / "temporary demo").glob("*/project.json"))
    mac.require(len(files) == 1, "No synthetic project from staged bridge")
    print("PASS: packaged resources, authenticated launch and synthetic demo (AppKit mocked).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-nsh", action="store_true", help="Fail rather than skip if NSH CLI is missing.")
    args = parser.parse_args()
    tools = mac.toolchain(need_nsh=args.require_nsh)
    for directory in ("scripts", "Render"):
        for file in (ROOT / directory).glob("*.py"):
            ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
    for name in ("bridge.mjs", "subtitles.mjs", "Core/timeline.mjs"):
        run([tools["node"], "--check", name])
    tests = sorted([*ROOT.glob("Core/*.test.mjs"), *ROOT.glob("tests/*.test.mjs")])
    run([tools["node"], "--test", *tests])
    for test in sorted(ROOT.glob("Render/test_*.py")):
        run([sys.executable, "-B", test])
    run([sys.executable, "-B", ROOT / "tests/test_nsh_startup.py"])
    run([sys.executable, "-B", ROOT / "tests/test_capture_motion.py"])
    with TemporaryDirectory(prefix="Stillframe portable QA ") as directory:
        tmp = Path(directory)
        src = check_assembly(tmp, tools)
        check_session(src, tmp, tools)
        if shutil.which("swiftc"):
            swift = [*sorted(ROOT.glob("Capture/*.swift")), ROOT / "scripts/Launcher.swift"]
            native = sorted(ROOT.glob("NativeTracker/*.swift"))
            run(["swiftc", "-frontend", "-parse", *swift, *native])
            run(["swiftc", "-module-cache-path", tmp / "modules", "-swift-version", "5", "-parse-as-library",
                 "NativeTracker/TrackingContract.swift", "NativeTracker/Tests/TrackingContractTests.swift",
                 "-o", tmp / "tracker-contract-tests"])
            run([tmp / "tracker-contract-tests"])
            exe=tmp/"stillframe-track-swift"
            run(["swiftc","-module-cache-path",tmp/"modules","-swift-version","5","-O","-parse-as-library",
                 "NativeTracker/TrackingContract.swift",
                 *sorted((ROOT/"NativeTracker/Portable").glob("*.swift")),"-o",exe])
            run([exe,"--version"])
            run([sys.executable,"-B","tests/check-seek-gap.py","--tracker",exe,"--expect-single-decode"])
            try:
                import cv2
                import numpy
            except (ImportError,OSError):
                print("SKIP: fixture generation needs OpenCV/NumPy only as test tools.")
            else:
                env=dict(os.environ,STILLFRAME_TEST_SWIFT_TRACKER=str(exe))
                sp.run([sys.executable,"-B","Render/test_track_mask.py"],cwd=ROOT,env=env,check=True)
                run([sys.executable,"-B","tests/check-fast-mask.py","--tracker",exe])
                run([sys.executable,"-B","tests/check-vfr-mask-edits.py","--tracker",exe])
                run([sys.executable,"-B","tests/check-fast-mask-hd.py","--tracker",exe,
                     "--near-decoy","--dx","2","--dy","1","--max-extra-blackouts","8"])
            run(["swiftc", "-module-cache-path", tmp / "modules", "-swift-version", "5", "-parse-as-library", "Capture/Contract.swift",
                 "Capture/Tests/ContractTests.swift", "-o", tmp / "contract-tests"])
            run([tmp / "contract-tests"])
            run(["swiftc", "-module-cache-path", tmp / "modules", "-swift-version", "5", "-parse-as-library",
                 "Capture/Contract.swift", "Capture/Tests/ScreenFlowTests.swift",
                 "-o", tmp / "screen-flow-tests"])
            run([tmp / "screen-flow-tests"])
        else:
            print("SKIP: no swiftc; contract and Swift parse checks not run.")
    print("Portable checks complete. macOS build, permissions and real capture require separate QA.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, sp.SubprocessError) as error:
        sys.exit(f"Check failed: {error}")
