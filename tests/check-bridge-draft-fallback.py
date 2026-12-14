"""End-to-end authenticated bridge regression; use only generated media."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
ENCODER = r'''
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
root = Path(os.environ["FAULT_ROOT"])
if "-/filter_complex" in args:
    fast = "-noaccurate_seek" in args
    mode = (root/"mode").read_text()
    dest = Path(args[-1])
    decoder_threads = int(args[args.index("-threads:v")+1]) if "-threads:v" in args else 0
    if decoder_threads:
        assert args.index("-threads:v")<args.index("-i")
    with (root/"attempts").open("a") as f:
        print(json.dumps({"fast":fast,"mode":mode,"temp":str(dest),"decoderThreads":decoder_threads}),file=f)
    if fast and mode == "short-audio":
        dest.write_bytes((root/"truncated-audio.mp4").read_bytes())
        sys.exit(0)
    if (fast and mode in {"hold", "recover"}) or mode == "fail":
        dest.write_bytes(b"deliberately incomplete synthetic file")
        if mode == "hold":
            (root/"ready").touch()
            for _ in range(600):
                if (root/"release").exists():
                    break
                time.sleep(.02)
            else:
                sys.exit(12)
        sys.exit(9)
ffmpeg = os.environ["REAL_FFMPEG"]
os.execv(ffmpeg,[ffmpeg,*args])
'''


def until(action, seconds=20):
    end = time.monotonic()+seconds
    while time.monotonic()<end:
        result=action()
        if result:
            return result
        time.sleep(.025)
    raise RuntimeError("A test barrier or bridge state timed out.")


def center(movie, x=160, y=90):
    data=sp.check_output(["ffmpeg","-v","error","-i",movie,"-frames:v","1","-vf","scale=320:180",
                          "-threads","1","-f","rawvideo","-pix_fmt","rgb24","-"])
    at=(y*320+x)*3
    return tuple(data[at:at+3])


def run():
    camera="--camera" in sys.argv[1:]
    av=camera or "--av" in sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="stillframe-bridge-draft-") as folder:
        tmp=Path(folder)
        project_id=str(uuid4())
        project=tmp/"data"/project_id
        project.mkdir(parents=True)
        ffmpeg=shutil.which("ffmpeg")
        wrapper=tmp/"encoder"
        wrapper.write_text("#!"+sys.executable+"\n"+ENCODER)
        wrapper.chmod(0o700)
        mode=tmp/"mode"
        mode.write_text("normal")
        multi = "--multi" in sys.argv[1:]
        duration, shift = (46, 20) if multi else (24, 0)
        geometry, box = ("1920x1080", "x=816:y=396:w=288:h=288") if multi else ("320x180", "x=136:y=66:w=48:h=48")
        sp.run([ffmpeg,"-v","error","-f","lavfi","-i",
                f"color=black:s={geometry}:r=60:d={duration},drawbox={box}:c=red:t=fill",
                *(["-f","lavfi","-i",f"sine=f=997:r=48000:d={duration}","-c:a","aac"] if av else []),
                "-c:v","libx264","-g","60","-threads","3","-preset","veryfast",project/"screen.mov"],check=True)
        spec={"screen":"screen.mov","duration":duration,"style":{"padding":0,"cornerRadius":0,"showCursor":False,
              "showClicks":False,"aspect":"source"},"segments":[{"start":20.2,"end":21.8,"rate":1}]}
        if multi:
            # Same output duration as single-cut fixture, with a deleted 0.6s gap.
            spec["segments"]=[{"start":20.2+shift,"end":21.0+shift,"rate":1},
                              {"start":21.6+shift,"end":22.4+shift,"rate":1}]
        if av:
            sp.run([ffmpeg,"-v","error","-f","lavfi","-i",f"sine=f=1703:r=48000:d={23.7+shift}",
                    "-c:a","aac",project/"mic.m4a"],check=True)
            sp.run([ffmpeg,"-v","error","-f","lavfi","-i","color=red:s=320x180:r=30:d=1.6",
                    "-f","lavfi","-i","sine=f=997:r=48000:d=0.42","-c:v","libx264",
                    "-c:a","aac",tmp/"truncated-audio.mp4"],check=True)
            spec["mic"]="mic.m4a"
        if camera:
            sp.run([ffmpeg,"-v","error","-f","lavfi","-i",f"color=lime:s=160x90:r=24:d={23.4+shift}",
                    "-c:v","libx264",project/"camera.mov"],check=True)
            spec["camera"]="camera.mov"
            spec["style"].update(cameraPosition="top-left",cameraShape="square",cameraScale=.25)
        (project/"project.json").write_text(json.dumps(spec))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        token=secrets.token_hex(32)
        env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
             "STILLFRAME_DATA":str(project.parent),"STILLFRAME_PYTHON":sys.executable,
             "STILLFRAME_FFMPEG":str(wrapper),
             "REAL_FFMPEG":ffmpeg,"FAULT_ROOT":str(tmp)}
        env["STILLFRAME_LIMIT_DRAFT_DECODER"]="1"
        env.pop("STILLFRAME_FAST_DRAFT",None)
        env.pop("STILLFRAME_FAST_DRAFT_AUDIO",None)
        env.pop("STILLFRAME_FAST_DRAFT_CAMERA",None)
        if not camera:
            env["STILLFRAME_FAST_DRAFT_CAMERA"]="0"
        def api(route, body=None, status=200):
            req=Request(base+"/api/"+route,headers={"X-Stillframe":token,"Content-Type":"application/json"},
                        data=None if body is None else json.dumps(body).encode())
            try:
                with urlopen(req,timeout=3) as res:
                    assert res.status==status
                    return json.load(res)
            except HTTPError as e:
                assert e.code==status, (route,e.code,e.read())
                return None
        def media(url, status=200):
            try:
                with urlopen(url,timeout=3) as res:
                    assert res.status==status
                    return res.read()
            except HTTPError as e:
                assert e.code==status, e.code
                return None
        def started():
            try:
                return api("status")
            except URLError:
                return False
        def job(key, desired):
            def check():
                current=api("status")[key]
                if current["state"] in {"done","error"} and current["state"]!=desired:
                    raise RuntimeError(current)
                return current if current["state"]==desired else False
            return until(check)
        def fetch_frame(job_info, name):
            path=tmp/(name+".mp4")
            path.write_bytes(media(job_info["url"]))
            return center(path)
        def assert_camera(path):
            if camera:
                pixel=center(path,30,30)
                assert pixel[1]>175 and max(pixel[0],pixel[2])<55, pixel
        def digest_video(path):
            return sp.check_output([ffmpeg,"-v","error","-i",path,"-map","0:v:0","-f","framemd5","-"])
        def pcm(path):
            return sp.check_output([ffmpeg,"-v","error","-i",path,"-map","0:a:0","-f","s32le","-"])

        flags={"width":320,"height":180,"fps":30}
        bridge=sp.Popen(["node",ROOT/"bridge.mjs"],env=env)
        try:
            until(started)
            api("open",{"id":project_id})
            # Fast attempt faults once; the authenticated client receives only sequential success.
            mode.write_text("recover")
            api("preview",flags)
            first=job("preview","done")
            red=fetch_frame(first,"original")
            assert red[0]>175 and max(red[1:])<55, red
            assert_camera(tmp/"original.mp4")
            calls=[json.loads(line) for line in (tmp/"attempts").read_text().splitlines()]
            assert [x["fast"] for x in calls]==[True,False], calls
            assert [x["decoderThreads"] for x in calls]==[0,0], calls
            if av:
                reference=pcm(tmp/"original.mp4")
                images=digest_video(tmp/"original.mp4")
                assert len(reference)>550000
                for fault, expected_route in [("normal",[True]),("short-audio",[True,False])]:
                    mode.write_text(fault)
                    before=len((tmp/"attempts").read_text().splitlines())
                    api("preview",flags)
                    good=job("preview","done")
                    assert good["rev"]!=first["rev"]
                    assert fetch_frame(good,fault)==red
                    assert pcm(tmp/(fault+".mp4"))==reference
                    assert digest_video(tmp/(fault+".mp4"))==images
                    fresh=[json.loads(line) for line in (tmp/"attempts").read_text().splitlines()[before:]]
                    assert [x["fast"] for x in fresh]==expected_route,fresh
                    assert [x["decoderThreads"] for x in fresh]==[0 for _ in expected_route],fresh
                    first=good
            # The bridge serializes renders; an edit can commit during render A, but B queues
            # by retry after A is discarded. Hold an actual partial fast output deterministically.
            mode.write_text("hold")
            api("preview",flags)
            until(lambda: (tmp/"ready").is_file())
            a=json.loads((tmp/"attempts").read_text().splitlines()[-1])
            assert a["fast"] and Path(a["temp"]).is_file()
            snapshot, = list(project.glob(".render-*.json"))
            stale_rev = snapshot.stem.removeprefix(".render-")
            stale_url = first["url"].replace("rev="+first["rev"], "rev="+stale_rev)
            assert stale_rev != first["rev"] and len(stale_rev) == 16
            media(stale_url,status=404)
            assert api("status")["preview"]=={"state":"running","progress":0}
            if "--wait-status" in sys.argv[1:]:
                # Always authenticate before waiting; one client must not slow
                # plain progress reads while a preview render is held.
                unauthorized=Request(base+"/api/status?wait=preview")
                try:
                    urlopen(unauthorized,timeout=2)
                    raise AssertionError("Unauthenticated preview wait should return 403.")
                except HTTPError as e:
                    assert e.code==403
                attempts=len((tmp/"attempts").read_text().splitlines())
                start=time.monotonic()
                with ThreadPoolExecutor(max_workers=2) as pool:
                    waiter=pool.submit(api,"status?wait=preview")
                    # The normal status route returns while the waiter is pending.
                    assert api("status")["preview"]["state"]=="running"
                    assert not waiter.done()
                    result=waiter.result(timeout=3)
                assert result["waitPreview"] is True and result["preview"]["state"]=="running"
                assert .45 <= time.monotonic()-start < 2.8
                assert len((tmp/"attempts").read_text().splitlines())==attempts
            marker=dict(start=20.2+shift,end=21.8+shift,x=.40,y=.33,width=.20,height=.34,kind="solid",color="#171717")
            masked={**spec,"masks":[marker]}
            api("project",{"projectId":project_id,"project":masked})
            api("preview",flags,status=409)
            media(first["url"],status=404)
            mode.write_text("normal")
            (tmp/"release").touch()
            job("preview","idle")
            media(stale_url,status=404)
            assert not (project/f"preview-{stale_rev}.mp4").exists()
            assert all(p.name=="preview-"+first["rev"]+".mp4" for p in project.glob("preview-*.mp4"))
            print("Draft disk after edit + in-flight discard:",
                  [(p.name,p.stat().st_size) for p in project.glob("preview-*.mp4")],flush=True)
            # A masked failure is not allowed to resurrect the earlier unmasked draft.
            mode.write_text("fail")
            api("preview",flags)
            result=job("preview","error")
            assert "url" not in result
            media(first["url"],status=404)
            mode.write_text("normal")
            api("preview",flags)
            current=job("preview","done")
            assert current["rev"] not in {first["rev"],stale_rev}
            if "--wait-status" in sys.argv[1:]:
                assert api("status?wait=preview")["preview"] == current
            assert max(fetch_frame(current,"masked"))<45
            assert_camera(tmp/"masked.mp4")
            last=json.loads((tmp/"attempts").read_text().splitlines()[-1])
            assert not last["fast"] and not last["decoderThreads"]
            if av:
                assert pcm(tmp/"masked.mp4")==reference
            media(first["url"],status=404)
            # Repeated encoder failure and recovery must not accumulate inaccessible
            # scratch drafts. This fixture uses only generated local video.
            original_files = [p for p in (project/"screen.mov",project/"project.json",project/"camera.mov",project/"mic.m4a") if p.is_file()]
            existing_manual_export = project/"Manual export.mp4"
            shutil.copyfile(tmp/"masked.mp4",existing_manual_export)
            original_files.append(existing_manual_export)
            unchanged={p:hashlib.sha256(p.read_bytes()).digest() for p in original_files}
            last_frame=max(fetch_frame(current,"before-cleanup"))
            for index in range(2):
                mode.write_text("fail")
                api("preview",flags)
                assert "url" not in job("preview","error")
                assert not list(project.glob("preview-*.mp4"))
                mode.write_text("normal")
                api("preview",flags)
                current=job("preview","done")
                name=f"after-cleanup-{index}"
                assert max(fetch_frame(current,name))==last_frame
                assert digest_video(tmp/(name+".mp4"))==digest_video(tmp/"masked.mp4")
                if av:
                    assert pcm(tmp/(name+".mp4"))==reference
            assert all(hashlib.sha256(p.read_bytes()).digest()==expected for p,expected in unchanged.items())
            leftovers=[p for p in project.glob("preview-*.mp4") if p.name!="preview-"+current["rev"]+".mp4"]
            print("Draft disk after two failures and replacements:",[(p.name,p.stat().st_size) for p in leftovers],flush=True)
            assert not leftovers, "Superseded drafts remain on disk after a failed refresh and a new successful draft."
            # Draft-level manual export still reads sequentially, even with experiment env set.
            api("project",{"projectId":project_id,"project":spec})
            api("export",{**flags,"kind":"mp4","quality":"draft"})
            out=job("export","done")
            assert center(Path(out["path"]))==red
            assert_camera(Path(out["path"]))
            last=json.loads((tmp/"attempts").read_text().splitlines()[-1])
            assert not last["fast"] and not last["decoderThreads"]
            if av:
                assert pcm(Path(out["path"]))==reference
            if av and not camera:
                # Without the camera option, a hidden camera stays ineligible.
                shutil.copyfile(project/"screen.mov",project/"camera.mov")
                api("open",{"id":project_id})
                # Initialize a separate, capture-shaped fixture to avoid changing immutable asset fields by API.
                cam_id=str(uuid4())
                cam_dir=project.parent/cam_id
                cam_dir.mkdir()
                for name in ("screen.mov","mic.m4a","camera.mov"):
                    shutil.copyfile(project/name,cam_dir/name)
                (cam_dir/"project.json").write_text(json.dumps({**spec,"camera":"camera.mov",
                    "style":{**spec["style"],"showCamera":False}}))
                api("open",{"id":cam_id})
                api("preview",flags)
                job("preview","done")
                assert not json.loads((tmp/"attempts").read_text().splitlines()[-1])["fast"]
                api("open",{"id":project_id})
            if "--headless" in sys.argv[1:]:
                import importlib.util
                session_spec=importlib.util.spec_from_file_location("sf_session",ROOT/"scripts/session.py")
                session=importlib.util.module_from_spec(session_spec)
                session_spec.loader.exec_module(session)
                session.PORT=port
                ui=session.stage_ui(ROOT,tmp/"headless",token)
                manifest=ui/"nsh.json"
                config=json.loads(manifest.read_text())
                for rule in config["capabilities"]["network"]["http"]:
                    rule["port"]=port
                manifest.write_text(json.dumps(config))
                test_code="""
import {expect,open,test} from "nsh/test";
test("preview button recovers from encoder failure", async()=>{
 const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
 await app.waitFor("editor");
 await app.press("render-preview");
 await app.waitFor("Edited preview ready.",{timeout:30000});
 expect(app.shows("editor")).toBe(true);
});
"""
                (ui/"preview.test.tsx").write_text(test_code)
                mode.write_text("recover")
                if camera:
                    # The button uses the bridge's default dimensions, not the
                    # small explicit dimensions used in the fault matrix above.
                    api("preview",{})
                    fetch_frame(job("preview","done"),"ui-size-reference")
                    assert_camera(tmp/"ui-size-reference.mp4")
                    ui_images=digest_video(tmp/"ui-size-reference.mp4")
                count=len((tmp/"attempts").read_text().splitlines())
                sp.run(["nsh","test","--release","preview.test.tsx"],cwd=ui,check=True,timeout=60)
                new=[json.loads(line) for line in (tmp/"attempts").read_text().splitlines()[count:]]
                assert [x["fast"] for x in new]==[True,False],new
                assert [x["decoderThreads"] for x in new]==[0,0],new
                pixel=fetch_frame(job("preview","done"),"headless")
                assert pixel[0]>175 and max(pixel[1:])<55,pixel
                if av:
                    assert pcm(tmp/"headless.mp4")==reference
                if camera:
                    assert digest_video(tmp/"headless.mp4")==ui_images
                assert_camera(tmp/"headless.mp4")
                print("PASS: actual headless preview button reports ready only after fallback.")
            print("PASS: authenticated preview fallback, stale mask revision, failed draft and manual export.")
            print("PASS: screen decoder budget is absent on HD previews, fallback, masks and manual export.")
        finally:
            bridge.terminate()
            try:
                bridge.wait(timeout=10)
            except sp.TimeoutExpired:
                bridge.kill()
                bridge.wait()


if __name__=="__main__":
    run()
