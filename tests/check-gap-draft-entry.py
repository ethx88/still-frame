"""Real Web/Linux Source gap to Motion Draft60 picture and load-ownership regression.

Run with official NSH .9 on PATH, FFmpeg and Playwright installed:
    python3 -B tests/check-gap-draft-entry.py --chrome /path/to/chrome-headless-shell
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
 W,H=320,180;CW=CH=180;N=300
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
 segments=[{'start':a/60,'end':b/60,'rate':1} for a,b in [(0,31),(72,106),(144,177),(210,270)]]
 p={'title':'Gap to Draft motion QA','screen':'screen.mov','camera':'camera.mov','duration':5,'sourceSize':{'width':320,'height':180},'segments':segments,
  'style':{'aspect':'source','padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False,'showCamera':True,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False},
  'masks':[{'kind':'solid','color':'#000000','strength':1,'start':210/60,'end':270/60,'x':.2,'y':.2,'width':.3,'height':.2,'tracking':{'keyframes':[],'lost':[{'start':210/60,'end':270/60}]}}]}
 (F/'project.json').write_text(json.dumps(p))
 for a in F.glob('*.yuv'):a.unlink()
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()})

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
tmp=TemporaryDirectory(prefix='sf-gap-entry-') if args.work is None else None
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
   posts=[];statuses=[];outputs={};saved={};cases=[];hold={'active':False};held=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
    if hold['active'] and u.path.startswith('/media/preview/'):
     # Hold an actual authenticated response, not fabricated media or status.
     res=hop.fetch(timeout=15000);data=res.body();original=(out/'motion60.mp4').read_bytes()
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
   def entry(name,t,shot=False):
    before=stable('source');n=len(posts)
    ids('draft').click()
    z=stable('draft',t)
    trace=actiontrace(before)
    # Explicit entry loads the new video; exactly one genuine seek setter.
    assert len(trace['setters'])==1 and trace['setters'][0]['kind']=='draft' and not any(e['event']=='play' for e in trace['events']) and len(posts)==n,(name,before,z,trace)
    assert any(e['event']=='loadedmetadata' and e['kind']=='draft' for e in trace['events']),trace
    assert any(e['event']=='click' for e in trace['trusted']),trace
    print('ENTRY',case,name,'source',before['time'],'target',t,'actual',z['time'],'IDs',z['screen'],z['camera'],'seek',trace['setters'][0]['time'],flush=True)
    if shot:page.screenshot(path=out/(name+'.png'))
    return {'before':before,'after':z,'expectedOutput':t,**trace}
   def drag_gap(name,start_output,start_source,retained,removed,lo,hi):
    z=go(start_output,'draft');n=len(posts)
    track=ids('scrubber').bounding_box();thumb=page.get_by_role('slider',name='Source playhead').bounding_box()
    assert track and thumb,(track,thumb)
    cx=thumb['x']+thumb['width']/2;cy=thumb['y']+thumb['height']/2
    scale=(track['width']-thumb['width'])/5
    x=lambda t:cx+(t-start_source)*scale
    page.mouse.move(cx,cy);page.mouse.down();page.mouse.move(x(retained),cy,steps=2);page.wait_for_timeout(210)
    held=stable('draft')
    assert abs(held['time']-z['time'])>.03,(name,z,held,track,thumb)
    page.mouse.move(x(removed),cy,steps=1);page.wait_for_timeout(200)
    gap=stable('draft')
    assert all(held[k]==gap[k] for k in ('time','screen','camera','setters','instance')),(name,held,gap)
    page.mouse.up()
    released=stable('source')
    assert lo<released['time']<hi and len(posts)==n,(name,released,lo,hi)
    trace=actiontrace(z)
    assert not any(e['event']=='play' for e in trace['events']) and any(e['event']=='pointerdown' for e in trace['trusted']) and any(e['event']=='pointerup' for e in trace['trusted'])
    print('DRAG',case,name,'held draft',held['time'],'gap still',gap['time'],'released source',released['time'],'seek count',len(trace['setters']),flush=True)
    return {'name':name,'initial':z,'held':held,'gapHeld':gap,'released':released,'geometry':{'track':track,'thumb':thumb,'retained':retained,'removed':removed},**trace}
   def hold_enter():
    ids('source').click();stable('source');before=go(2.0,'source')
    assert not held;hold['active']=True;ids('draft').click()
    until(lambda:len(held)>0,'held real authenticated media response')
    q=read();assert q['kind']=='draft' and q['ready']<2,(q,held[0][2])
    return before,q
   def release_held():
    hold['active']=False;res=[]
    while held:
     route,response,summary=held.pop(0)
     try:route.fulfill(response=response);outcome='fulfilled'
     except BrowserError:outcome='browser request canceled'
     res.append({**summary,'outcome':outcome})
    return res
   def race_controls():
    r={};n=len(posts);before,pending=hold_enter()
    original=page.viewport_size;page.set_viewport_size({'width':1024,'height':660} if case=='wide' else {'width':1280,'height':780})
    page.wait_for_timeout(180);page.set_viewport_size(original);page.wait_for_timeout(120)
    waiting=read();assert waiting['kind']=='draft' and waiting['ready']<2 and waiting['setters']==before['setters'],(before,pending,waiting)
    actual=release_held();z=stable('draft',65/60);trace=actiontrace(before)
    assert len(trace['setters'])==1 and len(posts)==n and not any(e['event']=='play' for e in trace['events']),trace
    r['resize']={'before':before,'pending':pending,'waiting':waiting,'after':z,'held':actual,**trace}
    print('HELD resize',case,z['time'],z['screen'],z['camera'],trace['setters'],flush=True)
    before,pending=hold_enter()
    ids('source').click();z=stable('source',2.4);actual=release_held();page.wait_for_timeout(250);end=stable('source',2.4);trace=actiontrace(before)
    assert [z['screen'],end['screen']]==[144,144] and z['instance']==end['instance'] and not any(x['kind']=='draft' for x in trace['setters']) and len(posts)==n and not any(x['event']=='play' for x in trace['events']),(z,end,trace)
    r['source-override']={'before':before,'pending':pending,'after':end,'held':actual,**trace}
    print('HELD source override',case,end['time'],end['screen'],trace['setters'],flush=True)
    before,pending=hold_enter()
    ids('timecode').locator('input').fill('0.079');ids('jump').click()
    page.wait_for_timeout(120);beforeRelease=read();actual=release_held();z=stable('draft',.079);trace=actiontrace(before)
    assert [z['screen'],z['camera']]==[4,4] and 1<=len(trace['setters'])<=2 and all(abs(x['time']-.079)<.001 for x in trace['setters']) and len(posts)==n and not any(x['event']=='play' for x in trace['events']),(z,beforeRelease,trace)
    r['go-override']={'before':before,'pending':pending,'beforeRelease':beforeRelease,'after':z,'held':actual,**trace}
    print('HELD Go override',case,z['time'],z['screen'],trace['setters'],flush=True)
    return r
   def project_change_control():
    # The transport-only phase has not mutated the project. The following
    # two writes are a deliberate user edit and Undo, not transport effects.
    assert api('project')['project']==initial and all(pin(folder/n)==v for n,v in fixtures.items())
    assert all(pin(folder/n)==v for n,v in saved.items())
    p0=len(posts);before,pending=hold_enter()
    ids('tab-Frame').click();switch=ids('shadow');switch.scroll_into_view_if_needed()
    assert switch.get_attribute('aria-checked')=='false'
    switch.click()
    target=copy.deepcopy(initial);target['style']['shadow']=True
    until(lambda:api('project')['project']==target,'explicit edit persisted',20)
    z=stable('source',2.4)
    assert z['screen']==144 and not api('status').get('preview',{}).get('url'),(z,api('status').get('preview'))
    responses=release_held();page.wait_for_timeout(220);end=stable('source',2.4);trace=actiontrace(before)
    assert end['screen']==144 and not any(x['kind']=='draft' for x in trace['setters']) and not any(x['event']=='play' for x in trace['events'])
    expect(ids('undo')).to_be_enabled(timeout=20000);beforeUndo=stable('source',2.4);ids('undo').click()
    until(lambda:api('project')['project']==initial,'explicit Undo persisted',20)
    restored=stable('source',2.4);undoTrace=actiontrace(beforeUndo)
    assert restored['screen']==144 and not any(x['kind']=='draft' for x in undoTrace['setters']) and not any(x['event']=='play' for x in undoTrace['events'])
    assert [q['path'] for q in posts[p0:]]==['/api/project','/api/project'] and all(pin(folder/n)==v for n,v in fixtures.items() if n!='project.json') and all(pin(folder/n)==v for n,v in saved.items())
    print('HELD project edit/Undo',case,'actual source',restored['time'],restored['screen'],'explicit 2 writes',flush=True)
    return {'before':before,'pending':pending,'afterEdit':end,'held':responses,'editTrace':trace,'afterUndo':restored,'undoTrace':undoTrace,'beforeProjectPin':fixtures['project.json'],'afterUndoProjectPin':pin(folder/'project.json'),'intendedWrites':2,'proxyProjectRestored':True}
   stable('source',0)
   ids('export-fps').get_by_role('combobox').click();opt=page.get_by_role('option',name='60 fps',exact=True)
   if opt.count()==1:opt.click()
   else:page.get_by_text('60 fps',exact=True).click()
   render('motion60')
   # Round-up seam at 31/60. Then visible down seam 65/60, then masked down 98/60.
   dr1=drag_gap('up',.2,.2,.36,.85,31/60,1.2)
   en1=entry('gap-up',31/60,True)
   dr2=drag_gap('down',.75,1.2+(.75-31/60),1.60,2.0,106/60,2.4)
   en2=entry('gap-down',65/60,True)
   dr3=drag_gap('mask',1.25,2.4+(1.25-65/60),2.82,3.20,177/60,3.5)
   en3=entry('gap-mask',98/60,True)
   # Source kept off-grid, removed tail and then an actual manual export.
   ids('source').click();stable('source');go(.079,'source');kept=entry('kept-offgrid',.079)
   ids('source').click();stable('source');go(4.8,'source');tail=entry('removed-tail',158/60)
   render('manual60','export')
   # Same exact retained source point, but not a removed-gap entry.
   # Preserve the prior semantics; the new token must not attach to it.
   ids('source').click();stable('source');go(2.4,'source');keptExact=entry('kept-exact-control',65/60)
   races=race_controls()
   projectControl=project_change_control()
   # Ordinary Draft30 retains existing entry clock at the same removed gap.
   render('draft30',profile='draft30')
   ids('source').click();stable('source');go(2.0,'source')
   d30=entry('draft30-gap',65/60)
   assert api('project')['project']==initial and all(pin(folder/n)==v for n,v in fixtures.items() if n!='project.json') and pin(folder/'project.json')==projectControl['afterUndoProjectPin'] and all(pin(folder/n)==v for n,v in saved.items())
   assert [p['path'] for p in posts]==['/api/preview','/api/export','/api/project','/api/project','/api/preview'],posts
   until(lambda:len(statuses)==5 and all(s==200 for _,s in statuses),'5 real HTTP200 (3 render/export,2 explicit edit/Undo)')
   assert [en1['after']['screen'],en1['after']['camera']]==[72,72],en1
   assert [en2['after']['screen'],en2['after']['camera']]==[144,144],en2
   assert [en3['after']['screen'],en3['after']['camera']]==[0,210] and en3['after']['top']<=1 and en3['after']['left']<=1,en3
   assert [races['resize']['after']['screen'],races['resize']['after']['camera']]==[144,144],races['resize']
   assert [keptExact['after']['screen'],keptExact['after']['camera']]==[105,105] and keptExact['setters'][0]['time']==1.083
   assert [kept['after']['screen'],kept['after']['camera']]==[4,4] and kept['setters'][0]['time']==.079
   assert [tail['after']['screen'],tail['after']['camera']]==[0,269]
   assert [d30['after']['screen'],d30['after']['camera']]==[144,144] and d30['setters'][0]['time']==1.083
   assert [en1['setters'][0]['time'],en2['setters'][0]['time'],en3['setters'][0]['time']]==[.517,1.084,1.634]
   assert races['resize']['setters'][0]['time']==1.084
   assert [len(d['setters']) for d in [dr1,dr2,dr3]]==[4,4,4]
   results[case]={'folder':folder.name,'fixturePins':fixtures,'savedPins':saved,'outputs':outputs,'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'drags':[dr1,dr2,dr3],'entries':{'up':en1,'down':en2,'mask':en3,'kept':kept,'tail':tail,'draft30':d30,'keptExact':keptExact},'races':races,'projectControl':projectControl,'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
