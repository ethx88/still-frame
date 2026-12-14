"""Record graceful restart scratch retention against synthetic media only."""
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError
from uuid import uuid4
import argparse,hashlib,json,os,secrets,socket,subprocess as sp,sys,tempfile,time
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
cli.add_argument("--diagnose",action="store_true",help="Report expected retained counts without asserting zero.")
args=cli.parse_args()
root=args.root.resolve()
@contextmanager
def bridge(project):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    token=secrets.token_hex(32)
    env={**os.environ,"STILLFRAME_TOKEN":token,"STILLFRAME_PORT":str(port),
        "STILLFRAME_DATA":str(project.parent),"STILLFRAME_PYTHON":sys.executable}
    def call(route,payload=None):
        body=None if payload is None else json.dumps(payload).encode()
        req=Request(f"http://127.0.0.1:{port}/api/{route}",data=body,headers={
            "X-Stillframe":token,"Content-Type":"application/json","Connection":"close"})
        with urlopen(req,timeout=3) as response: return json.load(response)
    with sp.Popen(["node",str(root/"bridge.mjs")],env=env) as proc:
        try:
            end=time.monotonic()+10
            while True:
                try:
                    call("status")
                    break
                except URLError:
                    if time.monotonic()>end: raise
                    time.sleep(.04)
            yield call
        finally:
            proc.terminate()
            proc.wait(timeout=12)
with tempfile.TemporaryDirectory(prefix="sf-closed-preview-") as tmp:
    project=Path(tmp)/str(uuid4())
    project.mkdir()
    video=project/"screen.mov"
    spec=project/"project.json"
    sp.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=160x90:r=30:d=1.5","-c:v","libx264",
        "-threads","2",str(video)],check=True,timeout=15)
    spec.write_text(json.dumps({"screen":"screen.mov","duration":1.5,"segments":[{"start":0,"end":1.5,"rate":1}],
        "style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}))
    manual=project/"Manual export.mp4"
    sp.run(["ffmpeg","-v","error","-i",str(video),"-c","copy",str(manual)],check=True,timeout=15)
    untouched=lambda: [hashlib.sha256(p.read_bytes()).hexdigest() for p in (video,spec,manual)]
    original=untouched()
    for session in range(3):
        with bridge(project) as call:
            assert call("open",{"id":project.name})["preview"]["state"]=="idle"
            call("preview",{"width":160,"height":90,"fps":30})
            end=time.monotonic()+15
            while True:
                job=call("status")["preview"]
                if job["state"]=="done": break
                assert job["state"]=="running" and time.monotonic()<end,job
                time.sleep(.04)
        assert untouched()==original
        copies=list(project.glob("preview-*.mp4"))
        if not args.diagnose: assert not copies, (session,copies)
        print("session",session+1,"retained files",len(copies),"total bytes",sum(p.stat().st_size for p in copies),flush=True)
