"""Real Web/Linux already-selected Source/Draft playback continuity regression.

Run with official NSH .9 on PATH, FFmpeg and Playwright installed:
    python3 -B tests/check-mode-reselection.py --chrome /path/to/chrome-headless-shell
Use --work /fresh/synthetic/output to retain diagnostic media and screenshots.
No actual capture, devices, user project or native playback is tested.
"""
from pathlib import Path
import argparse,copy,hashlib,json,mimetypes,os,re,secrets,shutil,socket,subprocess as sp,sys,time,wave,struct
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
from urllib.error import URLError
from uuid import uuid4
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect, Error as BrowserError
def make_fixture(F):
 W,H=320,180;CW=CH=180;N=360
 def raw(path,w,h,camera=False):
  with path.open('wb') as f:
   chroma=bytes([128])*(w*h//2)
   for n in range(N):
    y=bytearray([65])*w*h
    py=(h//2-16,h//2+16) if camera else (10,44)
    for bit in range(9):
     lo=bit*w//9;hi=(bit+1)*w//9;band=bytes([220 if n&(1<<bit) else 23])*(hi-lo)
     for row in range(*py):y[row*w+lo:row*w+hi]=band
    if not camera:
     x=12+(n*7)%(w-50)
     for row in range(85,113):y[row*w+x:row*w+x+32]=bytes([190])*32
    f.write(y);f.write(chroma)
 raw(F/'screen.yuv',W,H);raw(F/'camera.yuv',CW,CH,True)
 s=bytearray()
 for i in range(N*800):
  l=((i*47)%137)-68;r=((i*71)%173)-86
  if i%2401<131:l+=3300 if i%3 else -2800
  if (i+413)%2939<173:r+=-4300 if i%5 else 2700
  s.extend(struct.pack('<hh',l,r))
 with wave.open(str(F/'diagnostic.wav'),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(s)
 common=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p']
 sp.run(common+['-s',f'{W}x{H}','-r','60','-i',str(F/'screen.yuv'),'-i',str(F/'diagnostic.wav'),'-c:v','libx264','-preset','ultrafast','-threads','2','-crf','12','-g','60','-bf','0','-pix_fmt','yuv420p','-c:a','pcm_s16le','-movflags','+faststart',str(F/'screen.mov')],check=True)
 sp.run(common+['-s',f'{CW}x{CH}','-r','60','-i',str(F/'camera.yuv'),'-c:v','libx264','-preset','ultrafast','-threads','2','-crf','10','-g','60','-bf','0','-pix_fmt','yuv420p','-movflags','+faststart',str(F/'camera.mov')],check=True)
 segments=[{'start':a/60,'end':b/60,'rate':1} for a,b in [(0,31),(72,106),(144,177),(210,350)]]
 p={'title':'Preview mode continuity QA','screen':'screen.mov','camera':'camera.mov','duration':6,'sourceSize':{'width':320,'height':180},'segments':segments,
  'style':{'aspect':'source','padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False,'showCamera':True,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False},
  'masks':[{'kind':'solid','color':'#000000','strength':1,'start':210/60,'end':350/60,'x':.2,'y':.2,'width':.3,'height':.2,'tracking':{'keyframes':[],'lost':[{'start':210/60,'end':350/60}]}}]}
 (F/'project.json').write_text(json.dumps(p))
 for a in F.glob('*.yuv'):a.unlink()
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()})

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--expect-old-pause',action='store_true',help='Diagnostic reference for 0.5.154 only')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
tmp=TemporaryDirectory(prefix='sf-mode-select-') if args.work is None else None
T=Path(tmp.name) if tmp else args.work.resolve()
if not tmp:T.mkdir(parents=True,exist_ok=False)
F=T/'fixture';F.mkdir();make_fixture(F)
R=args.root.resolve();W=T/'web';W.mkdir();projects=W/'projects';projects.mkdir()
sys.path.insert(0,str(R/'scripts'));import session
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);s=p.stat();return {'sha':h(p),'size':s.st_size,'inode':s.st_ino,'mtime':s.st_mtime_ns}
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
token=secrets.token_hex(32);session.PORT=port;ui=session.stage_ui(R,W/'staged',token)
c=json.loads((ui/'nsh.json').read_text())
for rule in c['capabilities']['network']['http']:rule['port']=port
(ui/'nsh.json').write_text(json.dumps(c))
sp.run(['nsh','package','.','--target','web','-o',str(W/'web')],cwd=ui,check=True,timeout=150)
static=next((W/'web').rglob('index.html')).parent
staged={str(p.relative_to(W/'staged')):h(p) for p in (W/'staged').rglob('*') if p.is_file() and p.name!='connection.ts' and '.nsh' not in p.parts and 'node_modules' not in p.parts}
(W/'package.json').write_text(json.dumps({'root':str(R),'port':port,'indexSHA':h(static/'index.html'),'staged':staged},indent=2))
base=f'http://127.0.0.1:{port}';blog=(W/'bridge.log').open('wb')
bridge=sp.Popen(['node',str(R/'bridge.mjs')],cwd=R,stdout=blog,stderr=sp.STDOUT,env={**os.environ,'STILLFRAME_PORT':str(port),'STILLFRAME_TOKEN':token,'STILLFRAME_DATA':str(projects),'STILLFRAME_CAPTURE':str(W/'no-capture'),'STILLFRAME_PYTHON':sys.executable})
def api(path,body=None):
 q=Request(base+'/api/'+path,data=None if body is None else json.dumps(body).encode(),headers={'X-Stillframe':token,'Content-Type':'application/json'})
 with urlopen(q,timeout=8) as r:return json.load(r)
OBS=r"""(()=>{const d=Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype,'currentTime');if(!d?.set||!d.configurable)throw Error('unobservable media clock');const q=[],ev=[],keys=[];const nums=new WeakMap();let next=0;function id(v){if(!nums.has(v))nums.set(v,++next);return nums.get(v)}
function kind(v){return (v.currentSrc||v.src||'').includes('/media/preview/')?'draft':'source'}
Object.defineProperty(HTMLMediaElement.prototype,'currentTime',{...d,set(t){if(this instanceof HTMLVideoElement)q.push({time:t,media:id(this),kind:kind(this)});return d.set.call(this,t)}});
for(const name of ['seeking','seeked','play','pause','ended','loadedmetadata','emptied'])document.addEventListener(name,e=>{let v=e.target;if(v instanceof HTMLVideoElement)ev.push({event:name,media:id(v),kind:kind(v),time:v.currentTime})},true);
for(const name of ['pointerdown','pointerup','pointermove','click','keydown','keyup'])document.addEventListener(name,e=>{if(e.isTrusted)keys.push({event:name,key:e.key??null,target:e.target?.closest('[data-testid]')?.getAttribute('data-testid')??null})},true);
window.qa={q,ev,keys,id,kind}})()"""
READ=r"""(()=>{let v=document.querySelector('video');if(!v)return null;let screen=null,camera=null,top=null,left=null;
if(v.readyState>=2&&v.videoWidth){let c=document.createElement('canvas');c.width=320;c.height=180;let g=c.getContext('2d',{willReadFrequently:true});g.imageSmoothingEnabled=false;g.drawImage(v,0,0,320,180);let b=g.getImageData(0,0,320,180).data;
 screen=0;for(let k=0;k<9;k++)if(b[(26*320+Math.floor((k+.5)*320/9))*4]>125)screen|=1<<k;
 if(window.qa.kind(v)==='draft'){camera=0;for(let k=0;k<9;k++)if(b[(147*320+Math.floor(260+(k+.5)*54/9))*4]>125)camera|=1<<k;}
 top=0;left=0;for(let y=0;y<180;y++)for(let x=0;x<320;x++){let o=(y*320+x)*4,m=Math.max(b[o],b[o+1],b[o+2]);if(y<44)top=Math.max(top,m);if(x<25)left=Math.max(left,m);}
}
return {kind:window.qa.kind(v),rev:new URL(v.currentSrc||v.src||location.href).searchParams.get('rev'),instance:window.qa.id(v),screen,camera,time:v.currentTime,ready:v.readyState,paused:v.paused,seeking:v.seeking,error:v.error?.code??null,dimensions:[v.videoWidth,v.videoHeight],top,left,setters:window.qa.q.length,events:window.qa.ev.length,keys:window.qa.keys.length}})"""
results={}
try:
 for _ in range(150):
  try:api('status');break
  except URLError:time.sleep(.08)
 else:raise RuntimeError('bridge unavailable')
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=str(args.chrome.resolve()),chromium_sandbox=True)
  cdp=browser.new_browser_cdp_session();info=cdp.send('Browser.getVersion');pid=next(int(x['id']) for x in cdp.send('SystemInfo.getProcessInfo')['processInfo'] if x['type']=='browser');proc=Path('/proc')/str(pid);assert (proc/'exe').resolve()==args.chrome.resolve()
  cmd=[x.decode(errors='replace') for x in (proc/'cmdline').read_bytes().split(b'\0') if x];bad=[x.split('=',1)[0] for x in cmd if x.split('=',1)[0] in ['--no-sandbox','--disable-setuid-sandbox','--disable-namespace-sandbox','--disable-seccomp-filter-sandbox']];assert not bad
  (W/'browser-proof.json').write_text(json.dumps({'product':info['product'],'revision':info['revision'],'chromiumSandbox':True,'sandboxDisablingFlags':bad,'ownedPIDArgCount':len(cmd)},indent=2));cdp.detach()
  for case in args.cases:
   folder=projects/str(uuid4());folder.mkdir();out=W/case;out.mkdir()
   for n in ('screen.mov','camera.mov'):os.link(F/n,folder/n)
   spec=json.loads((F/'project.json').read_text());defaults=json.loads(sp.check_output(['node','--input-type=module','-e',"import {DEFAULT_STYLE} from './Core/timeline.mjs';console.log(JSON.stringify(DEFAULT_STYLE))"],cwd=R,text=True));spec['style']={**defaults,**spec['style']}
   (folder/'project.json').write_text(json.dumps(spec));initial=api('open',{'id':folder.name})['project'];fixtures={n:pin(folder/n) for n in ('screen.mov','camera.mov','project.json')}
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};cases=[];hold={'active':False,'post':False};held=[];heldPost=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
    if hold['post'] and req.method=='POST' and u.path=='/api/preview':
     res=hop.fetch(timeout=15000)
     assert res.status==200
     heldPost.append((hop,res));return
    if hold['active'] and u.path.startswith('/media/preview/'):
     # Hold an actual authenticated response, not fabricated media or status.
     res=hop.fetch(timeout=15000);data=res.body();original=(out/'motion60-again.mp4').read_bytes()
     assert res.status in (200,206)
     if res.status==206:
      m=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',res.headers['content-range']);assert m
      lo,hi,total=map(int,m.groups());assert total==len(original) and data==original[lo:hi+1]
     else:lo,hi,total=0,len(original)-1,len(original);assert data==original
     held.append((hop,res,{'status':res.status,'lo':lo,'hi':hi,'total':total,'sha':hashlib.sha256(data).hexdigest(),'bytes':len(data)}));return
    if u.path.startswith(('/api/','/media/')):return hop.continue_()
    path=static/(u.path.lstrip('/') or 'index.html')
    if path.is_file() and path.resolve().is_relative_to(static):return hop.fulfill(path=path,content_type=mimetypes.guess_type(path)[0])
    return hop.fulfill(status=404,body='')
   page.route('**/*',route);page.on('response',lambda r:statuses.append([urlsplit(r.url).path,r.status]) if r.request.method=='POST' else None);page.goto(base,wait_until='domcontentloaded')
   def read():return page.evaluate(READ)
   def until(f,desc,n=45):
    end=time.monotonic()+n
    while time.monotonic()<end:
     v=f()
     if v:return v
     page.wait_for_timeout(55)
    raise AssertionError((case,desc,read(),len(posts)))
   def stable(kind,t=None,rev=None):
    z=until(lambda:q if (q:=read()) and q['kind']==kind and (rev is None or q['rev']==rev) and q['ready']>=2 and q['paused'] and not q['seeking'] and q['error'] is None and (t is None or abs(q['time']-t)<.009) else None,('stable',kind,t))
    page.wait_for_timeout(130);q=read()
    assert all(q[k]==z[k] for k in ('instance','kind','rev','time','screen','camera')) and q['paused'] and not q['seeking'],(z,q)
    return q
   def go(t,kind):
    ids('timecode').locator('input').fill(str(t));ids('jump').click();return stable(kind,t)
   def actiontrace(before):
    return {'setters':page.evaluate('(n)=>window.qa.q.slice(n)',before['setters']),'events':page.evaluate('(n)=>window.qa.ev.slice(n)',before['events']),'trusted':page.evaluate('(n)=>window.qa.keys.slice(n)',before['keys'])}
   def render(name,kind='preview',profile='motion60'):
    n=len(posts);old=api('status')[kind]
    if kind=='preview':
     if profile=='motion60':ids('tab-Motion').click();ids('render-motion-draft').click()
     else:ids('render-preview').click()
    else:ids('export-mp4').click()
    def done():
     j=api('status')[kind]
     if len(posts)<=n or j==old:return None
     b=posts[n]
     if kind=='preview' and profile=='motion60' and j.get('attempt')!=b['requestId']:return None
     if kind=='export' and (j.get('requestId')!=b['requestId'] or j.get('requestSlot')!=b['slot']):return None
     if j['state']=='error':raise RuntimeError((name,j.get('message')))
     return j if j['state']=='done' else None
    j=until(done,('actual accepted',name),120);src=folder/('preview-'+j['rev']+'.mp4') if kind=='preview' else Path(j['path']);assert src.parent==folder and src.is_file()
    dst=out/(name+'.mp4');shutil.copyfile(src,dst);outputs[name]={'name':dst.name,'sha':h(dst),'size':dst.stat().st_size}
    if kind=='export':saved[src.name]=pin(src)
    else:stable('draft',rev=j['rev'])
    expect(ids('export-mp4')).to_be_enabled(timeout=30000)
   def active(kind,at):
    goal=go(at,kind)
    ids('play').click()
    z=until(lambda:q if (q:=read()) and q['kind']==kind and not q['paused'] and q['time']>at+.12 and q['ready']>=2 and not q['seeking'] else None,('playing',kind,at))
    return goal,z
   def reselect(name,kind,at,method='pointer'):
    goal,begin=active(kind,at)
    btn=ids('source' if kind=='source' else 'draft');n=len(posts)
    before=read()
    if method=='keyboard':
     btn.focus()
     page.keyboard.press('Enter')
    else:btn.click()
    page.wait_for_timeout(280)
    after=read();trace=actiontrace(before)
    assert after['instance']==before['instance'] and after['rev']==before['rev'] and after['kind']==kind and len(posts)==n
    assert not trace['setters'] and not any(e['event'] in ('loadedmetadata','emptied','seeking','seeked') for e in trace['events']),trace
    assert any(e['target']==('source' if kind=='source' else 'draft') and e['event']==('keydown' if method=='keyboard' else 'click') for e in trace['trusted']),trace
    # No natural EOF may satisfy a same-mode activation test.
    assert after['time'] < (6 if kind=='source' else 238/60)-.02 and not any(e['event']=='ended' for e in trace['events']),(name,before,after,trace)
    assert after['paused']==args.expect_old_pause,(name,before,after,trace)
    if after['paused']:
     assert any(e['event']=='pause' for e in trace['events']),trace
    else:
     assert after['time']>before['time']+.08 and not any(e['event']=='pause' for e in trace['events']),trace
     ids('play').click()
    end=stable(kind)
    print('RESELECT',case,name,'before',before['time'],'after',after['time'],'paused',after['paused'],flush=True)
    return {'initial':goal,'begin':begin,'before':before,'after':after,'end':end,'method':method,**trace}
   def actual_switch(name,from_kind,at):
    goal,begin=active(from_kind,at)
    btn=ids('draft' if from_kind=='source' else 'source');n=len(posts);before=read()
    btn.click();after=stable('draft' if from_kind=='source' else 'source')
    trace=actiontrace(before)
    assert after['kind']!=before['kind'] and after['paused'] and len(posts)==n and any(e['event']=='loadedmetadata' for e in trace['events']),trace
    print('SWITCH',case,name,after['time'],after['kind'],flush=True)
    return {'before':before,'after':after,**trace}
   stable('source',0)
   ids('export-fps').get_by_role('combobox').click();opt=page.get_by_role('option',name='60 fps',exact=True)
   if opt.count()==1:opt.click()
   else:page.get_by_text('60 fps',exact=True).click()
   r={}
   r['source-before']=reselect('source-before','source',.2)
   render('motion60')
   r['motion-pointer']=reselect('motion-pointer','draft',.15)
   r['motion-keyboard']=reselect('motion-keyboard','draft',.15,'keyboard')
   # Different actual selector continues to pause by design.
   r['draft-to-source']=actual_switch('draft-to-source','draft',.15)
   r['source-to-draft']=actual_switch('source-to-draft','source',.1)
   # Verify paused masked target physically and select the same mode while
   # playing in the mask interval (underlying screen must remain black).
   q=go(1.8,'draft');assert q['screen']==0 and q['top']<=1 and q['left']<=1,q
   r['mask']=reselect('mask','draft',1.72)
   assert all(r['mask'][k]['screen']==0 and r['mask'][k]['top']<=1 and r['mask'][k]['left']<=1 for k in ('before','after')),r['mask']
   render('manual60','export')
   render('draft30',profile='draft30')
   r['draft30']=reselect('draft30','draft',.15)
   ids('source').click();stable('source');r['source-with-draft']=reselect('source-with-draft','source',.2,'keyboard')
   ids('draft').click();stable('draft')
   # Deliberate same-mode paused activation has no media or disk mutation.
   q=go(.2,'draft');n=len(posts);ids('draft').click();z=stable('draft',q['time']);tr=actiontrace(q)
   assert q['instance']==z['instance'] and not tr['setters'] and not tr['events'] and len(posts)==n
   r['paused-reselect']={'before':q,'after':z,**tr}
   # Refresh into actual Motion60 and reselect a moving frame, screenshot
   # before the deliberate Pause, and report the physical current state.
   render('motion60-again')
   q,b=active('draft',.2);ids('draft').click();page.wait_for_timeout(180);x=read()
   assert x['paused']==args.expect_old_pause and x['kind']=='draft' and x['time']<238/60-.02
   assert not any(e['event']=='ended' for e in actiontrace(b)['events'])
   page.screenshot(path=out/'mode-reselected.png')
   if not x['paused']:ids('play').click()
   final=stable('draft')
   r['screenshot']={'before':b,'after':x,'final':final}
   # Selected Draft is not yet confirmed to have loaded: keep the old
   # pause behavior, even when the app has received a Play request.
   ids('source').click();stable('source');go(.2,'source')
   hold['active']=True;ids('draft').click()
   until(lambda:bool(held),'actual authenticated held Draft media')
   pending=read();assert pending['kind']=='draft' and pending['ready']<2
   ids('play').click();expect(ids('play')).to_have_text('Pause')
   ids('draft').click();expect(ids('play')).to_have_text('Play')
   hold['active']=False;mediaHeld=[]
   while held:
    route,response,summary=held.pop(0)
    try:route.fulfill(response=response);outcome='fulfilled'
    except BrowserError:outcome='browser request canceled'
    mediaHeld.append({**summary,'outcome':outcome})
   afterLoad=stable('draft',.2);assert afterLoad['paused']
   r['unloaded-control']={'before':pending,'after':afterLoad,'held':mediaHeld}
   print('UNLOADED same selector paused, held verified and released',case,afterLoad['time'],flush=True)
   # A real preview POST response is held while the editor still owns
   # the job. A same Source activation is still an explicit pause/choice.
   ids('source').click();stable('source');go(.2,'source')
   old=api('status')['preview'];n=len(posts);hold['post']=True
   ids('render-preview').click() # return from confirmed Motion60 to regular Draft30
   until(lambda:bool(heldPost),'real held preview POST')
   assert not ids('draft').is_enabled(), 'pending preview must disable Draft'
   ids('play').click()
   before=until(lambda:q if (q:=read()) and q['kind']=='source' and not q['paused'] and q['time']>.30 else None,'Source playing while response held')
   ids('source').click();z=stable('source');assert z['paused']
   trace=actiontrace(before);assert any(e['event']=='pause' for e in trace['events']) and not trace['setters']
   hold['post']=False
   route,response=heldPost.pop(0);route.fulfill(response=response)
   def donePending():
    j=api('status')['preview']
    if len(posts)<=n or j==old or j.get('attempt')!=posts[n]['requestId']:return None
    if j['state']=='error':raise RuntimeError(j.get('message'))
    return j if j['state']=='done' else None
   j=until(donePending,'real held preview complete',120)
   expect(ids('draft')).to_be_enabled(timeout=30000);afterPending=stable('source')
   assert afterPending['instance']==z['instance'] and afterPending['time']==z['time']
   src=folder/('preview-'+j['rev']+'.mp4');dst=out/'draft30-pending.mp4';assert src.is_file()
   shutil.copyfile(src,dst);outputs['draft30-pending']={'name':dst.name,'sha':h(dst),'size':dst.stat().st_size}
   r['pending-control']={'before':before,'paused':z,'after':afterPending,**trace}
   print('PENDING same Source paused and retained after real Draft30 completion',case,z['time'],afterPending['time'],flush=True)
   assert api('project')['project']==initial and all(pin(folder/n)==v for n,v in fixtures.items()) and all(pin(folder/n)==v for n,v in saved.items())
   assert [p['path'] for p in posts]==['/api/preview','/api/export','/api/preview','/api/preview','/api/preview'],posts
   until(lambda:len(statuses)==5 and all(s==200 for _,s in statuses),'5 deliberate real HTTP200')
   results[case]={'folder':folder.name,'fixturePins':fixtures,'savedPins':saved,'outputs':outputs,'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'observations':r,'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
