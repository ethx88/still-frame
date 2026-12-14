"""Playback streaming and graceful stop on synthetic media; never touches a real project."""
import contextlib, hashlib, http.client, json, os, secrets, shutil, socket, struct, subprocess as sp, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
root=Path(sys.argv[1])
mode=sys.argv[2]
with tempfile.TemporaryDirectory(prefix="sf-playback-range-") as tmp, contextlib.ExitStack() as cleanup:
 t=Path(tmp)
 project=t/"data"/str(uuid4())
 project.mkdir(parents=True)
 video=project/"screen.mov"
 source=project/"project.json"
 manual=project/"Manual export.mp4"
 ffmpeg=shutil.which("ffmpeg")
 sp.run([ffmpeg,"-v","error","-f","lavfi","-i","testsrc2=s=160x90:r=30:d=2","-c:v","libx264","-threads","2",str(video)],check=True)
 shutil.copyfile(video,manual)
 source.write_text(json.dumps({"screen":"screen.mov","duration":2,"segments":[{"start":0,"end":2,"rate":1}],"style":{"aspect":"source","padding":0,"cornerRadius":0,"showCursor":False,"showClicks":False}}))
 def digests(): return [hashlib.sha256(p.read_bytes()).hexdigest() for p in [video,source,manual]]
 original=digests()
 wrapper=t/"encoder"
 wrapper.write_text("#!"+sys.executable+"""
import os,sys
from pathlib import Path
if Path(os.environ["FLAG"]).exists() and "-/filter_complex" in sys.argv:
 sys.exit("Synthetic refresh failure")
os.execv(os.environ["REAL"],[os.environ["REAL"],*sys.argv[1:]])
""")
 wrapper.chmod(0o700)
 def launch():
  with socket.socket() as sock:
   sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]
  token=secrets.token_hex(32)
  env={**os.environ,"STILLFRAME_PORT":str(port),"STILLFRAME_TOKEN":token,"STILLFRAME_DATA":str(project.parent),
       "STILLFRAME_PYTHON":sys.executable,"STILLFRAME_FFMPEG":str(wrapper),"REAL":ffmpeg,"FLAG":str(t/"fail")}
  p=sp.Popen(["node",str(root/"bridge.mjs")],env=env)
  def end():
   if p.poll() is None:
    p.terminate()
    try: p.wait(12)
    except sp.TimeoutExpired: p.kill();p.wait()
  cleanup.callback(end)
  def call(route,body=None):
   c=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
   try:
    c.request("GET" if body is None else "POST","/api/"+route,body=None if body is None else json.dumps(body),headers={"X-Stillframe":token,"Content-Type":"application/json","Connection":"close"})
    r=c.getresponse()
    assert r.status==200,(route,r.status)
    return json.load(r)
   finally: c.close()
  until(lambda: online(call),10)
  assert call("open",{"id":project.name})["preview"]["state"]=="idle"
  return p,port,call
 def online(call):
  try: return call("status")
  except OSError: return None
 def until(fn,timeout=18):
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   r=fn()
   if r: return r
   time.sleep(.04)
  raise AssertionError("Timed out.")
 def draft(call,state="done"):
  call("preview",{"width":160,"height":90,"fps":30})
  def step():
   job=call("status")["preview"]
   assert job["state"] in ("running",state),job
   return job if job["state"]==state else None
  return until(step)
 def paused(port,job,begin,end):
  c=http.client.HTTPConnection("127.0.0.1",port,timeout=4)
  c.connect()
  c.sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,16384)
  url=urlsplit(job["url"])
  c.request("GET",url.path+"?"+url.query,headers={"Range":f"bytes={begin}-{end}","Connection":"close"})
  r=c.getresponse()
  assert r.status==206 and int(r.getheader("Content-Length"))==end-begin+1
  cleanup.callback(c.close)
  return r
 p,port,call=launch(); a=draft(call)
 path=project/f"preview-{a['rev']}.mp4"
 # A legal ignored MP4 free box keeps the synthetic response larger than the
 # socket buffers, without making encoding load part of this lifecycle test.
 payload=b"stillframe-range-"*(600000)
 with path.open("ab") as f: f.write(struct.pack(">I4s",len(payload)+8,b"free")+payload)
 expected=path.read_bytes()[7:]
 r=paused(port,a,7,path.stat().st_size-1)
 first=r.read(4096); assert first==expected[:4096]
 if mode=="refresh":
  (t/"fail").touch()
  failed=draft(call,"error")
  assert "url" not in failed and not path.exists()
  assert first+r.read()==expected
  (t/"fail").unlink()
  b=draft(call); assert b["rev"]!=a["rev"]
  assert paused(port,b,0,1023).read()==(project/f"preview-{b['rev']}.mp4").read_bytes()[:1024]
  print("PASS: failed refresh retired old name, active range completed byte-exactly, and retry served correct range.",flush=True)
 else:
  start=time.monotonic(); p.terminate(); p.wait(12)
  elapsed=time.monotonic()-start
  assert p.returncode==0 and elapsed<2, (p.returncode,elapsed)
  try:
   rest=r.read()
  except http.client.IncompleteRead as exc:
   assert first+exc.partial==expected[:len(first)+len(exc.partial)]
   outcome="canceled"
  else:
   assert first+rest==expected
   outcome="completed"
  assert not path.exists()
  _,port2,call2=launch(); new=draft(call2)
  assert paused(port2,new,0,1023).read()==(project/f"preview-{new['rev']}.mp4").read_bytes()[:1024]
  print(f"PASS: quit stopped in {elapsed:.3f}s, range {outcome}, restart served valid preview.",flush=True)
 assert digests()==original
