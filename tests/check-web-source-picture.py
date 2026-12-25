"""Real NSH Web Source metadata/picture distinction and manual Draft recovery.

Requires NSH .9, FFmpeg with H.264/HEVC encoders, Playwright and Chromium.
Run on the authorized Linux test host, not against a user's recording:
    python3 -B tests/check-web-source-picture.py --chrome /path/to/chromium --require-blank
Use --compact to also check the 1024×660 note layout. The zero-sized HEVC
fixture observed on the pinned browser is required only with --require-blank.
The note is keyed to dimensions reported at metadata load; a later resize
can produce pictures without another NSH onLoad.
"""
import argparse
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4
import wave

from playwright.sync_api import Error as BrowserError, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run_fixture(work):
    """A short numbered raw video and low-level diagnostic impulses, not music."""
    w, h, fps, seconds = 320, 180, 30, 3
    raw = work / "numbered.yuv"
    chroma = bytes([128]) * (w * h // 2)
    with raw.open("wb") as out:
        for n in range(fps * seconds):
            frame = bytearray([62]) * (w * h)
            x = 16 + (n * 7) % 260
            for y in range(24, 66):
                frame[y*w+x:y*w+x+32] = bytes([188])*32
            for b in range(7):
                lo, hi = b*w//7, (b+1)*w//7
                band = bytes([220 if n & (1 << b) else 24]) * (hi-lo)
                for y in range(140, 174):
                    frame[y*w+lo:y*w+hi] = band
            out.write(frame); out.write(chroma)
    audio = work / "diagnostic.wav"
    samples = bytearray(48000 * seconds * 4)
    for t in (2400, 24240, 62000, 114000):
        for j in range(200):
            k = (t+j)*4
            samples[k:k+2] = int(4500 if j % 3 else -3500).to_bytes(2, "little", signed=True)
    with wave.open(str(audio), "wb") as wav:
        wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(48000)
        wav.writeframes(samples)
    result = {}
    for name, args in (
        ("h264", ["-c:v", "libx264", "-preset", "ultrafast", "-threads", "2"]),
        ("hevc", ["-c:v", "libx265", "-preset", "ultrafast",
                  "-x265-params", "pools=2:frame-threads=2:log-level=error", "-tag:v", "hvc1"]),
    ):
        p = work / (name + ".mov")
        sp.run(["ffmpeg","-nostdin","-v","error","-f","rawvideo","-pix_fmt","yuv420p",
                "-s",f"{w}x{h}","-r",str(fps),"-i",raw,"-i",audio,*args,"-pix_fmt","yuv420p",
                "-c:a","pcm_s16le","-movflags","+faststart",p],check=True,timeout=60)
        result[name] = p
    raw.unlink()
    return result


def verify(root, chrome, work, compact, require_blank):
    sys.path.insert(0, str(root / "scripts"))
    import session
    media = run_fixture(work)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    token = secrets.token_hex(32)
    base = f"http://127.0.0.1:{port}"
    session.PORT = port
    ui = session.stage_ui(root, work / "staged", token)
    manifest = ui / "nsh.json"
    config = json.loads(manifest.read_text())
    for rule in config["capabilities"]["network"]["http"]:
        rule["port"] = port
    manifest.write_text(json.dumps(config))
    sp.run(["nsh","package",".","--target","web","-o",str(work/"web")],
           cwd=ui,check=True,timeout=120)
    static = next((work / "web").rglob("index.html")).parent
    projects = work / "projects"; projects.mkdir()
    bridge = sp.Popen(["node", root/"bridge.mjs"],cwd=root,stdout=sp.DEVNULL,
                      env={**os.environ,"STILLFRAME_PORT":str(port),"STILLFRAME_TOKEN":token,
                           "STILLFRAME_DATA":str(projects),"STILLFRAME_CAPTURE":str(work/"no-capture"),
                           "STILLFRAME_PYTHON":sys.executable})
    def api(path, body=None):
        req = Request(base+"/api/"+path,data=None if body is None else json.dumps(body).encode(),
                      headers={"X-Stillframe":token,"Content-Type":"application/json"})
        with urlopen(req,timeout=6) as r:return json.load(r)

    try:
        for _ in range(100):
            try:api("status");break
            except URLError:time.sleep(.05)
        else:raise RuntimeError("Bridge did not start.")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(chrome),chromium_sandbox=True)
            saw_blank = False
            for case in ("hevc", "delayed-h264", "missing-h264", "lost-mask"):
                folder = projects/str(uuid4());folder.mkdir()
                codec = "hevc" if case in ("hevc","lost-mask") else "h264"
                source = folder/"screen.mov";shutil.copyfile(media[codec],source)
                spec = {"title":"Source picture regression","screen":"screen.mov","duration":3,
                        "sourceSize":{"width":320,"height":180},"segments":[{"start":0,"end":3,"rate":1}],
                        "style":{"aspect":"source","padding":0,"cornerRadius":0,"shadow":False,
                                 "showCursor":False,"showClicks":False}}
                if case=="lost-mask":
                    spec["masks"]=[{"kind":"solid","color":"#000000","start":0,"end":3,
                                     "x":.2,"y":.2,"width":.3,"height":.2,
                                     "tracking":{"keyframes":[],"lost":[{"start":0,"end":3}]}}]
                path=folder/"project.json";path.write_text(json.dumps(spec))
                initial=api("open",{"id":folder.name})["project"]
                original=source.read_bytes();pinned=(source.stat().st_ino,source.stat().st_mtime_ns)
                unavailable=folder/"held.mov"
                if case=="missing-h264":source.rename(unavailable)
                page=browser.new_page(viewport={"width":1024,"height":660} if compact else {"width":1280,"height":780})
                page.set_default_timeout(15000)
                # Capture genuine metadata event dimensions before the NSH target
                # listener. A later resize is not another loadedmetadata event.
                page.add_init_script("""(()=>{const sizes=new WeakMap();
                  document.addEventListener('loadedmetadata',e=>{const v=e.target;
                    if(v instanceof HTMLVideoElement)sizes.set(v,{src:v.currentSrc,width:v.videoWidth,height:v.videoHeight});},true);
                  document.addEventListener('emptied',e=>{if(e.target instanceof HTMLVideoElement)sizes.delete(e.target);},true);
                  window.qaLoadSize=v=>{const s=sizes.get(v);return s&&s.src===v.currentSrc?[s.width,s.height]:null};})()""")
                posts,held,statuses=[],[],[]
                hold=case=="delayed-h264"
                page.on("response",lambda r:statuses.append((urlsplit(r.url).path,r.status))
                        if "/media/" in r.url else None)
                def route(hop):
                    req=hop.request;url=urlsplit(req.url)
                    if not req.url.startswith(base+"/"):return hop.abort()
                    if req.method=="POST":posts.append(url.path)
                    if hold and url.path.startswith("/media/source/"):
                        res=hop.fetch(timeout=25000);body=res.body()
                        assert res.status in (200,206)
                        if res.status==206:
                            m=re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",res.headers["content-range"])
                            assert m;lo,hi,total=map(int,m.groups())
                            assert total==len(original) and body==original[lo:hi+1]
                        else:assert body==original
                        held.append((hop,res));return
                    if url.path.startswith(("/api/","/media/")):return hop.continue_()
                    asset=static/(url.path.lstrip("/") or "index.html")
                    if asset.is_file() and asset.resolve().is_relative_to(static):
                        return hop.fulfill(path=asset,content_type=mimetypes.guess_type(asset)[0])
                    return hop.fulfill(status=404,body="")
                page.route("**/*",route);page.goto(base,wait_until="domcontentloaded")
                ids=page.get_by_test_id;note=ids("source-picture-note")
                def read():
                    return page.evaluate("""()=>{const v=document.querySelector('video');if(!v)return null;
                      let id=null;if(v.readyState>=2&&v.videoWidth){let c=document.createElement('canvas');c.width=320;c.height=180;
                      let g=c.getContext('2d');g.imageSmoothingEnabled=false;g.drawImage(v,0,0,320,180);
                      id=0;for(let b=0;b<7;b++)if(g.getImageData(Math.floor((b+.5)*320/7),155,1,1).data[0]>125)id|=1<<b;}
                      return {kind:v.currentSrc.includes('/media/preview/')?'draft':'source',ready:v.readyState,
                       width:v.videoWidth,height:v.videoHeight,id,time:v.currentTime,paused:v.paused,seeking:v.seeking,
                       error:v.error?.code??null,frames:v.getVideoPlaybackQuality?.().totalVideoFrames??null,loadSize:window.qaLoadSize(v)};}""")
                def until(f,timeout=45):
                    end=time.monotonic()+timeout
                    while time.monotonic()<end:
                        v=f()
                        if v:return v
                        page.wait_for_timeout(50)
                    raise AssertionError((case,"Timed out",read(),posts))
                def loaded(kind):
                    return until(lambda:q if (q:=read()) and q["kind"]==kind and q["ready"]>=2 and q["loadSize"] is not None and not q["error"] else None)
                def absent():
                    expect(note).to_have_count(0)
                def shown(copy):
                    expect(note).to_have_text("Source picture size not reported at load. If blank, "+copy)
                    assert note.get_attribute("aria-live")=="polite"
                    box=note.bounding_box();stage=ids("stage").bounding_box()
                    assert box and stage and box["y"]>=stage["y"]+stage["height"]-1
                    assert note.evaluate("e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1")
                def seek(t):
                    ids("timecode").locator("input").fill(str(t));ids("jump").click()
                    return until(lambda:q if (q:=read()) and q["paused"] and not q["seeking"] and abs(q["time"]-t)<.018 else None)
                expect(ids("render-preview")).to_be_enabled()
                if case=="delayed-h264":
                    until(lambda:held)
                    page.wait_for_timeout(600);absent()
                    assert read()["ready"]==0 and not posts
                    hold=False
                    for hop,res in held:hop.fulfill(response=res)
                    q=loaded("source");assert q["loadSize"]==[320,180] and q["width"]==320 and q["height"]==180 and q["id"]==0
                    absent()
                elif case=="missing-h264":
                    expect(ids("reload-video")).to_be_visible();absent()
                    expect(ids("play")).to_be_disabled()
                    assert any("/source/" in p and s==404 for p,s in statuses)
                    unavailable.rename(source);ids("reload-video").click()
                    q=loaded("source");assert q["loadSize"]==[320,180] and q["width"]==320 and q["id"]==0
                    absent()
                else:
                    q=loaded("source")
                    missing_at_load=min(q["loadSize"])<=0
                    if missing_at_load:shown("use Render preview.")
                    else:absent()
                    # The persistent blank assertion is specific to the pinned
                    # browser fixture. Other hosts may later present pictures;
                    # only their actual metadata dimensions determine the note.
                    if require_blank and missing_at_load and q["width"]==q["height"]==0:
                        assert q["id"] is None and q["frames"]==0
                        ids("mute-player").click();ids("play").click()
                        q=until(lambda:q if (q:=read()) and q["time"]>.5 else None)
                        assert q["width"]==q["height"]==0 and q["frames"]==0 and not q["error"]
                        saw_blank=True;ids("play").click()
                    elif q["width"]>0 and q["height"]>0:
                        assert q["id"] is not None
                    if case=="lost-mask":
                        expect(ids("lost-screen")).to_be_visible()
                        g=ids("guide-0").bounding_box();p=ids("mask-plane").bounding_box()
                        assert g and p and abs(g["width"]-p["width"])<1 and abs(g["height"]-p["height"])<1
                    assert not posts
                    ids("render-preview").click();expect(ids("draft")).to_be_enabled(timeout=30000)
                    q=loaded("draft");assert q["width"]>0
                    absent();q=seek(.4);assert q["id"]==(0 if case=="lost-mask" else 12)
                    if case=="lost-mask":
                        job=api("status")["preview"];movie=folder/f"preview-{job['rev']}.mp4"
                        rgb=sp.check_output(["ffmpeg","-v","error","-i",movie,"-an","-vf","scale=64:36:flags=neighbor","-threads","1","-f","rawvideo","-pix_fmt","rgb24","-"],timeout=30)
                        assert len(rgb)==90*64*36*3 and max(rgb)==0
                    # A real old Source response held while the existing
                    # Draft is explicitly reselected cannot reclaim the view.
                    held.clear();hold=True;ids("source").click();until(lambda:held);absent()
                    ids("draft").click();loaded("draft");hold=False
                    for hop,res in held:
                        try:hop.fulfill(response=res)
                        except BrowserError:pass  # Browser canceled the superseded request.
                    page.wait_for_timeout(300);q=loaded("draft");assert q["paused"]
                    absent();ids("source").click();q=loaded("source")
                    if min(q["loadSize"])<=0:shown("choose Draft.")
                    else:absent()
                    if case=="lost-mask":expect(ids("lost-screen")).to_be_visible()
                assert posts==(["/api/preview"] if case in ("hevc","lost-mask") else []),posts
                assert source.read_bytes()==original and (source.stat().st_ino,source.stat().st_mtime_ns)==pinned
                assert api("status")["project"]==initial
                page.close();print("PASS",case,flush=True)
            browser.close()
            if require_blank:assert saw_blank,"This browser did not expose the audio-ready/zero-picture HEVC fixture."
    finally:session.stop(bridge,10)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--chrome",type=Path,required=True)
    p.add_argument("--root",type=Path,default=ROOT,help="An exact alternate source tree for differential QA.")
    p.add_argument("--compact",action="store_true")
    p.add_argument("--require-blank",action="store_true")
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="sf-web-source-picture-") as d:
        verify(args.root.resolve(),args.chrome.resolve(),Path(d),args.compact,args.require_blank)


if __name__=="__main__":main()
