"""Click the real packaged Web editor during a Motion Draft. Linux QA only.

Use NSH 0.9 and its Web runtime, FFmpeg, Node, Playwright and Chromium:
    python3 -B tests/check-web-lane-motion.py --chrome /path/to/chromium
Only a loopback bridge and temporary projects containing synthetic media run.
Add --reverse-profile for the explicit return-to-Draft30 Go/Play controls.
"""
import argparse
import json
import mimetypes
import os
from pathlib import Path
import secrets
import socket
import subprocess as sp
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import session


def verify(chrome, work, reverse=False):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    src = work / "synthetic.mov"
    sp.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
            "testsrc2=size=320x180:rate=60:duration=5", "-c:v", "libx264",
            "-threads", "2", "-movflags", "+faststart", src], check=True, timeout=30)
    data = work / "projects"
    data.mkdir()
    token = secrets.token_hex(32)
    base = f"http://127.0.0.1:{port}"
    session.PORT = port
    ui = session.stage_ui(ROOT, work / "staged", token)
    manifest = ui / "nsh.json"
    config = json.loads(manifest.read_text())
    for rule in config["capabilities"]["network"]["http"]:
        rule["port"] = port
    manifest.write_text(json.dumps(config))
    sp.run(["nsh", "package", ".", "--target", "web", "-o", str(work / "web")],
           cwd=ui, check=True, timeout=90)
    static = next((work / "web").rglob("index.html")).parent
    bridge = sp.Popen(["node", ROOT / "bridge.mjs"], cwd=ROOT, stdout=sp.DEVNULL,
                      env={**os.environ, "STILLFRAME_PORT": str(port), "STILLFRAME_TOKEN": token,
                           "STILLFRAME_DATA": str(data), "STILLFRAME_CAPTURE": str(work / "no-capture"),
                           "STILLFRAME_PYTHON": sys.executable})

    def api(path, body=None):
        request = Request(base + "/api/" + path,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers={"X-Stillframe": token, "Content-Type": "application/json"})
        with urlopen(request, timeout=6) as response:
            return json.load(response)

    try:
        for _ in range(80):
            try:
                api("status")
                break
            except URLError:
                time.sleep(.05)
        else:
            raise RuntimeError("Local bridge did not start.")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chrome, chromium_sandbox=True)
            cases = ("reverse-go", "reverse-play", "reverse-passive", "reverse-invalid") if reverse else (
                "video", "text", "gap", "same-position", "regular")
            for case in cases:
                project = data / str(uuid4())
                project.mkdir()
                os.link(src, project / "screen.mov")  # The disposable source is never written.
                model = {"title": "Timeline QA", "screen": "screen.mov", "duration": 5,
                         "sourceSize": {"width": 320, "height": 180},
                         "segments": [{"start": 0, "end": 2, "rate": 1},
                                      {"start": 2.5, "end": 5, "rate": 1}],
                         "style": {"showCursor": False, "showClicks": False},
                         "captions": [{"start": 3, "end": 4, "text": "Synthetic cue"}] if case == "text" else []}
                manifest = project / "project.json"
                manifest.write_text(json.dumps(model))
                original = manifest.read_bytes()
                api("open", {"id": project.name})
                page = browser.new_page(viewport={"width": 1280, "height": 780})
                page.set_default_timeout(10000)
                posts, held = [], []
                pending = not reverse and case != "text"  # Hold reverse acceptance only after Motion60 is confirmed.

                def route(hop):
                    req = hop.request
                    url = urlsplit(req.url)
                    if not req.url.startswith(base + "/"):
                        return hop.abort()
                    if req.method == "POST":
                        posts.append(url.path)
                    if url.path == "/api/preview" and pending:
                        response = hop.fetch()
                        assert response.status == 200 and response.json()["preview"]["state"] == "running"
                        held.append((hop, response))
                        return
                    if not reverse and url.path == "/api/status" and not pending and not held and "wait=preview" in url.query:
                        response = hop.fetch()
                        if response.json()["preview"]["state"] == "done":
                            held.append((hop, response))
                            return
                        return hop.fulfill(response=response)
                    if url.path.startswith(("/api/", "/media/")):
                        return hop.continue_()
                    asset = static / (url.path.lstrip("/") or "index.html")
                    if asset.is_file() and asset.resolve().is_relative_to(static):
                        return hop.fulfill(path=asset, content_type=mimetypes.guess_type(asset)[0])
                    return hop.fulfill(status=404, body="")
                page.route("**/*", route)
                page.goto(base, wait_until="domcontentloaded")
                ids = page.get_by_test_id

                def position(kind, at, tolerance=.018):
                    return page.wait_for_function("""([kind,at,tol])=>{
                        const v=document.querySelector('video');
                        return v?.readyState>=2 && v.paused && !v.seeking && !v.error &&
                            v.currentSrc.includes('/media/'+kind+'/') &&
                            Math.abs(v.currentTime-at)<tol ? [v.currentTime] : null;
                    }""", arg=[kind, at, tolerance]).json_value()[0]

                if reverse:
                    # Start with a genuinely confirmed Motion60, then keep
                    # a newer profile POST's real acceptance reply pending.
                    ids("tab-Motion").click()
                    ids("render-motion-draft").click()
                    expect(ids("draft")).to_be_enabled(timeout=15000)
                    position("preview", 0)
                    ids("source").click()
                    def go(t):
                        ids("timecode").locator("input").fill(t)
                        ids("jump").click()
                    go("0.5")
                    position("source", .5)
                    page.evaluate("()=>window.sourceNode=document.querySelector('video')")
                    pending = True
                    ids("render-preview").click()
                    for _ in range(120):
                        if held:
                            break
                        page.wait_for_timeout(60)
                    else:
                        raise AssertionError("Did not intercept a real reverse profile response.")
                    expect(ids("draft")).to_be_disabled()
                    if case == "reverse-go":
                        go("1.0")
                        position("source", 1)
                        go("3.5")
                        position("source", 3.5)
                    elif case == "reverse-play":
                        ids("play").click()
                        page.wait_for_function("()=>{const v=document.querySelector('video');return v===window.sourceNode&&!v.paused&&v.currentTime>.75}")
                    elif case == "reverse-invalid":
                        go("5.5")
                        position("source", .5)
                    hold, response = held[0]
                    hold.fulfill(response=response)
                    expect(ids("draft")).to_be_enabled(timeout=15000)
                    if case == "reverse-play":
                        # Actual Source playback, not just the UI toggle,
                        # must continue from the same player and advance.
                        page.wait_for_function("()=>{const v=document.querySelector('video');return v===window.sourceNode&&!v.paused&&v.currentSrc.includes('/media/source/')}")
                        at=page.evaluate("()=>document.querySelector('video').currentTime")
                        page.wait_for_function("t=>{const v=document.querySelector('video');return v===window.sourceNode&&!v.paused&&v.currentSrc.includes('/media/source/')&&v.currentTime>t+.1}",arg=at)
                        ids("play").click()
                        go("3.5")
                        position("source", 3.5)
                    if case in ("reverse-go", "reverse-play"):
                        position("source", 3.5)
                        ids("draft").click()
                        position("preview", 3)
                    else:
                        position("preview", 0)
                    assert posts == ["/api/preview", "/api/preview"], posts
                    assert manifest.read_bytes() == original
                    assert len(list(project.glob("preview-*.mp4"))) == 1
                    print("PASS:", case, flush=True)
                    page.close()
                    continue

                target = 2.25 if case == "gap" else 3.5
                position("source", 0)
                lane = ids("captions" if case == "text" else "clips")
                rect = lane.bounding_box()
                assert rect
                x = round(rect["x"] + rect["width"] * target / 5)
                y = round(rect["y"] + rect["height"] / 2)

                def click():
                    page.evaluate("""()=>window.addEventListener('click',
                        e=>window.trustedLaneClick=e.isTrusted,{once:true,capture:true})""")
                    page.mouse.click(x, y)
                    assert page.evaluate("()=>window.trustedLaneClick") is True
                    return position("source", target)

                if case == "same-position":
                    initial = click()
                if case == "regular":
                    ids("render-preview").click()
                else:
                    ids("tab-Motion").click()
                    ids("render-motion-draft").click()
                for _ in range(120):
                    if held:
                        break
                    page.wait_for_timeout(60)
                else:
                    raise AssertionError("Did not intercept a real preview response.")
                chosen = click()
                if case == "same-position":
                    assert chosen == initial
                if case == "text":
                    expect(page.get_by_text("1 / 1", exact=True)).to_be_visible()
                    expect(page.get_by_text("00:03.00 – 00:04.00", exact=True)).to_be_visible()
                hold, response = held[0]
                hold.fulfill(response=response)
                expect(ids("draft")).to_be_enabled()
                if case in ("same-position", "regular"):
                    position("preview", 0, .00003)
                else:
                    position("source", chosen, .00003)
                    ids("draft").click()
                    position("preview", 2 if case == "gap" else chosen - .5, .00003)
                assert posts == ["/api/preview"], posts
                assert manifest.read_bytes() == original
                assert len(list(project.glob("preview-*.mp4"))) == 1
                print("PASS:", case, flush=True)
                page.close()
            browser.close()
    finally:
        session.stop(bridge, 10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", required=True, type=str)
    parser.add_argument("--reverse-profile", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="stillframe-lane-web-") as tmp:
        verify(args.chrome, Path(tmp), args.reverse_profile)
