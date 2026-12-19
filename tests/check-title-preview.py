"""Check that saving only a project title preserves the correct draft in flight and at rest."""
import argparse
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

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import session

WRAPPER=r'''
import json, os, sys, time
from pathlib import Path
root=Path(os.environ["SF_TITLE_TEST"])
args=sys.argv[1:]
if "-/filter_complex" in args:
    mode=(root/"mode").read_text()
    with (root/"renders").open("a") as f:
        print(json.dumps({"mode":mode,"output":str(Path(args[-1]))}),file=f)
    number=len((root/"renders").read_text().splitlines())
    if mode=="hold" or (mode=="hold-ui" and number!=8):
        (root/"entered").touch()
        end=time.monotonic()+20
        if mode=="hold-ui":
            expected_title={5:"In flight title",6:"Watching source",7:"Release failing draft"}.get(number)
            assert expected_title is not None
        while time.monotonic()<end:
            if mode=="hold" and (root/"release").is_file():
                break
            if mode=="hold-ui":
                spec=json.loads(Path(args[args.index("-i")+1]).with_name("project.json").read_text())
                if spec.get("title")==expected_title:
                    if number==7:
                        print("Synthetic refresh encoder failure.",file=sys.stderr)
                        sys.exit(19)
                    break
            time.sleep(.025)
        else:
            sys.exit(19)
os.execv(os.environ["SF_REAL_FFMPEG"],[os.environ["SF_REAL_FFMPEG"],*args])
'''

HEADLESS=r'''
import {expect,open,test} from "nsh/test";
test("rename while rendering and while viewing without replacing the draft",async()=>{
 const app=await open("./main.tsx",{platform:"macos",width:1120,height:720,network:"live"});
 // Wait for the live Draft to allow title edits, not for a particular percentage.
 const waitForRenameableDraft = () => app.waitUntil(() =>
   app.shows("id:render-progress") && app.enabled("id:project-title"));
 await app.waitFor("editor");
 await app.press("render-preview");
 await waitForRenameableDraft();
 await app.clear("project-title");
 await app.type("project-title","In flight title");
 await app.press("save");
 await app.waitFor("Edited preview ready.",{timeout:15000});
 expect(app.enabled("draft")).toBe(true);
 await app.type("timecode","00:00.400");
 await app.press("jump");
 await app.waitFor("00:00.40 / 00:02.00");
 await app.clear("project-title");
 await app.type("project-title","Finished title");
 await app.press("save");
 await app.waitFor("Project saved.");
 expect(app.enabled("draft")).toBe(true);
 expect(app.shows("Rendered draft")).toBe(true);
 expect(app.shows("00:00.40 / 00:02.00")).toBe(true);
 await app.press("play");
 await app.waitFor("Pause");
 await app.clear("project-title");
 await app.type("project-title","Playing title");
 await app.press("save");
 await app.waitFor("Project saved.");
 expect(app.shows("Pause")).toBe(true);
 expect(app.shows("Rendered draft")).toBe(true);

 await app.press("render-preview");
 await waitForRenameableDraft();
 await app.press("source");
 await app.type("timecode","1.20");
 await app.press("jump");
 await app.press("play");
 expect(app.shows("Pause")).toBe(true);
 await app.clear("project-title");
 await app.type("project-title","Watching source");
 await app.press("save");
 await app.waitFor("Edited preview ready.",{timeout:15000});
 expect(app.shows("Source · frame guide")).toBe(true);
 expect(app.shows("00:01.20 / 00:02.00")).toBe(true);
 expect(app.shows("Pause")).toBe(true);
 await app.press("draft");
 expect(app.shows("Rendered draft")).toBe(true);
 expect(app.shows("00:01.20 / 00:02.00")).toBe(true);

 await app.press("render-preview");
 await waitForRenameableDraft();
 await app.clear("project-title");
 await app.type("project-title","Release failing draft");
 await app.press("save");
 await app.waitFor("Preview failed: FFmpeg failed: Synthetic refresh encoder failure.",{timeout:15000});
 expect(app.enabled("draft")).toBe(false);
 expect(app.shows("Source · frame guide")).toBe(true);
 expect(app.shows("00:01.20 / 00:02.00")).toBe(true);
 await app.press("render-preview");
 await app.waitFor("Edited preview ready.",{timeout:15000});
 expect(app.enabled("draft")).toBe(true);
 expect(app.shows("Rendered draft")).toBe(true);
});
'''

def until(action, seconds=22):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=action()
        if value:
            return value
        time.sleep(.04)
    raise RuntimeError("Title preview test timed out.")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--diagnose",action="store_true",help="Expect the pre-fix invalidation on pure title edits.")
    cli.add_argument("--headless",action="store_true",help="Also reproduce through the real NSH UI and bridge.")
    cli.add_argument("--root",type=Path,default=ROOT)
    args=cli.parse_args()
    if args.diagnose and args.headless:
        cli.error("--diagnose and --headless are mutually exclusive.")
    root=args.root.resolve()
    with tempfile.TemporaryDirectory(prefix="sf-preview-title-") as folder:
        tmp=Path(folder)
        data=tmp/"data"
        project_id=str(uuid4())
        project=data/project_id
        project.mkdir(parents=True)
        ffmpeg=shutil.which("ffmpeg")
        sp.run([ffmpeg,"-v","error","-f","lavfi","-i",
                "color=red:s=320x180:r=30:d=2","-f","lavfi","-i","sine=f=997:r=48000:d=2",
                "-c:v","libx264","-threads","2","-c:a","aac",project/"screen.mov"],check=True)
        spec={"title":"Original title","screen":"screen.mov","duration":2,
              "segments":[{"start":0,"end":2,"rate":1}],
              "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}
        (project/"project.json").write_text(json.dumps(spec))
        wrapper=tmp/"ffmpeg-wrapper"
        wrapper.write_text("#!"+sys.executable+"\n"+WRAPPER)
        wrapper.chmod(0o700)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        base=f"http://127.0.0.1:{port}"
        token=secrets.token_hex(32)
        env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
             "STILLFRAME_DATA":str(data),"STILLFRAME_PYTHON":sys.executable,
             "STILLFRAME_FFMPEG":str(wrapper),"SF_TITLE_TEST":str(tmp),"SF_REAL_FFMPEG":ffmpeg}
        bridge=sp.Popen(["node",root/"bridge.mjs"],cwd=root,env=env)
        def api(route,payload=None):
            req=Request(base+"/api/"+route,data=None if payload is None else json.dumps(payload).encode(),
                        headers={"X-Stillframe":token,"Content-Type":"application/json"})
            with urlopen(req,timeout=3) as r:
                return json.load(r)
        def online():
            try:
                return api("status")
            except URLError:
                return False
        def finished(expect):
            def check():
                job=api("status")["preview"]
                assert job["state"] in ("running",expect),job
                return job if job["state"]==expect else False
            return until(check)
        def current():
            return api("status")["project"]
        def save(edit):
            return api("project",{"projectId":project_id,"project":edit})
        def rename(title):
            return save({**current(),"title":title}) if args.diagnose else api("project-title",{"title":title,"projectId":project_id})
        def expect_title(title):
            assert current()["title"]==title
            assert json.loads((project/"project.json").read_text())["title"]==title
        def get(info,name):
            path=tmp/(name+".mp4")
            with urlopen(info["url"],timeout=3) as res:
                path.write_bytes(res.read())
            return path
        def no_media(url):
            try:
                with urlopen(url,timeout=3):
                    raise AssertionError("Invalidated draft remained available.")
            except HTTPError as e:
                assert e.code==404
        def first_pixel(path):
            data=sp.check_output([ffmpeg,"-v","error","-i",path,"-vf","scale=320:180",
                                  "-frames:v","1","-threads","1","-pix_fmt","rgb24","-f","rawvideo","-"])
            i=(90*320+160)*3
            return tuple(data[i:i+3])
        def digest(path):
            return (
                sp.check_output([ffmpeg,"-v","error","-i",path,"-map","0:v:0","-f","framemd5","-"]),
                sp.check_output([ffmpeg,"-v","error","-i",path,"-map","0:a:0","-f","s32le","-"]),
            )
        def renders():
            return [json.loads(x) for x in (tmp/"renders").read_text().splitlines()]
        size={"width":320,"height":180,"fps":30}
        def begin_hold():
            (tmp/"mode").write_text("hold")
            for name in ("entered","release"):
                (tmp/name).unlink(missing_ok=True)
            api("preview",size)
            until(lambda:(tmp/"entered").exists())
        try:
            until(online)
            api("open",{"id":project_id})
            (tmp/"mode").write_text("normal")
            api("preview",size)
            initial=finished("done")
            reference=get(initial,"initial")
            assert first_pixel(reference)[0]>190
            if not args.diagnose:
                for payload,code in (
                    ({"title":"Wrong project","projectId":str(uuid4())},409),
                    ({"title":"Unexpected fields","projectId":project_id,"segments":[]},400),
                ):
                    try:
                        api("project-title",payload)
                        raise AssertionError("Unexpected rename succeeded.")
                    except HTTPError as e:
                        assert e.code==code,e.code
                assert api("status")["preview"]==initial
                expect_title("Original title")
            since=time.monotonic()
            reply=rename("Title after publication")
            expect_title("Title after publication")
            if args.diagnose:
                assert reply["preview"]["state"]=="idle"
                no_media(initial["url"])
                print("REPRO: renaming a project invalidates a completed 2-second draft.")
            else:
                assert reply["preview"]==initial and len(renders())==1
                assert reference.read_bytes()==get(initial,"after-rename").read_bytes()
                print("PASS: the completed draft is unchanged after rename; no new renderer.",round(time.monotonic()-since,3))
            begin_hold()
            rename("Title during rendering")
            expect_title("Title during rendering")
            (tmp/"release").touch()
            if args.diagnose:
                finished("idle")
                assert not list(project.glob("preview-*.mp4"))
                assert len(renders())==2
                print("REPRO: renaming while a draft is held discards the validated output.")
                return
            info=finished("done")
            expect_title("Title during rendering")
            assert digest(get(info,"rename-during"))==digest(reference) and len(renders())==2
            begin_hold()
            # The project revision cannot be a blanket exception: both title
            # and actual mask content change while the renderer holds old data.
            save({**current(),"title":"Title plus opaque mask","masks":[
                {"start":0,"end":2,"kind":"solid","color":"#000000","x":.35,"y":.3,"width":.3,"height":.4}]})
            no_media(info["url"])
            (tmp/"release").touch()
            finished("idle")
            expect_title("Title plus opaque mask")
            until(lambda:not list(project.glob("preview-*.mp4")))
            assert len(renders())==3
            (tmp/"mode").write_text("normal")
            api("preview",size)
            opaque=finished("done")
            assert max(first_pixel(get(opaque,"masked")))<30
            expect_title("Title plus opaque mask")
            api("open",{"id":project_id})
            expect_title("Title plus opaque mask")
            rename("Name after mask edit")
            expect_title("Name after mask edit")
            assert current()["masks"] and len(renders())==4
            print("PASS: a name-only in-flight save retains the right output; a simultaneous content edit invalidates it.")
            if args.headless:
                save(spec)
                (tmp/"mode").write_text("hold-ui")
                session.PORT=port
                ui=session.stage_ui(root,tmp/"app",token)
                manifest=ui/"nsh.json"
                cfg=json.loads(manifest.read_text())
                for rule in cfg["capabilities"]["network"]["http"]:
                    rule["port"]=port
                manifest.write_text(json.dumps(cfg))
                (ui/"title.test.tsx").write_text(HEADLESS)
                sp.run(["nsh","test","--release","title.test.tsx"],cwd=ui,check=True,timeout=55)
                retried=finished("done")
                assert first_pixel(get(retried,"retry-after-failure"))[0]>190 and len(renders())==8
                expect_title("Release failing draft")
                api("open",{"id":project_id})
                expect_title("Release failing draft")
        finally:
            session.stop(bridge,10)

if __name__=="__main__":
    main()
