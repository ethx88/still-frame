"""Real Web/Linux Source Motion longest-gap picture inspection regression.

Run with official NSH .9 on PATH, FFmpeg and Playwright installed:
    python3 -B tests/check-motion-source-jump.py --chrome /path/to/chrome-headless-shell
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

VARIANTS=('primary','masked','mask-onset','mask-after','mask-track','mask-lost','highlight','aligned','round-up','short')
COMPOUND=('primary','masked')
MASK_CONTROLS=('masked','mask-onset','mask-after','mask-track','mask-lost','highlight')
def make_fixture(F,variant):
 W,H=320,180;CW=CH=180
 hz=1200 if variant=='short' else 60
 N=48 if variant=='short' else 360
 skip={'aligned':(121,123),'round-up':(122,124),'short':(5,5)}.get(variant,(120,122))
 def raw(path,w,h,camera=False):
  with path.open('wb') as f:
   chroma=bytes([128])*(w*h//2)
   for n in range(N):
    y=bytearray([65])*w*h;py=(h//2-16,h//2+16) if camera else (10,44)
    for bit in range(9):
     lo=bit*w//9;hi=(bit+1)*w//9;band=bytes([220 if n&(1<<bit) else 23])*(hi-lo)
     for row in range(*py):y[row*w+lo:row*w+hi]=band
    if not camera:
     x=12+(n*7)%(w-50)
     for row in range(85,113):y[row*w+x:row*w+x+32]=bytes([190])*32
    f.write(y);f.write(chroma)
 raw(F/'screen.yuv',W,H)
 if variant in COMPOUND:raw(F/'camera.yuv',CW,CH,True)
 data=bytearray()
 for i in range(N*48000//hz):
  l=((i*47)%137)-68;r=((i*71)%173)-86
  if i%2401<131:l+=3300 if i%3 else -2800
  if (i+413)%2939<173:r+=-4300 if i%5 else 2700
  data.extend(struct.pack('<hh',l,r))
 with wave.open(str(F/'diagnostic.wav'),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(data)
 common=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p']
 sp.run(common+['-s',f'{W}x{H}','-r',str(hz),'-i',str(F/'screen.yuv'),'-i',str(F/'diagnostic.wav'),'-vf',f"select='not(between(n,{skip[0]},{skip[1]}))'",'-fps_mode','passthrough','-enc_time_base','1/6000','-video_track_timescale','6000','-c:v','libx264','-preset','ultrafast','-threads','2','-crf','12','-g','60','-bf','0','-pix_fmt','yuv420p','-c:a','pcm_s16le','-movflags','+faststart',str(F/'screen.mov')],check=True)
 if variant in COMPOUND:
  sp.run(common+['-s',f'{CW}x{CH}','-r','60','-i',str(F/'camera.yuv'),'-c:v','libx264','-preset','ultrafast','-threads','2','-crf','10','-g','60','-bf','0','-pix_fmt','yuv420p','-movflags','+faststart',str(F/'camera.mov')],check=True)
 cuts=[(0,31),(72,177),(210,350)] if variant in COMPOUND else [(0,N)]
 p={'title':'Motion interval inspection QA · '+variant,'screen':'screen.mov','duration':N/hz,'sourceSize':{'width':W,'height':H},'segments':[{'start':a/hz,'end':b/hz,'rate':1} for a,b in cuts],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False,'showCamera':variant in COMPOUND,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 if variant in COMPOUND:
  p['camera']='camera.mov'
 if variant in MASK_CONTROLS:
  onset=119/60
  a,b={'masked':(210/60,350/60),'mask-onset':(onset,2.8),'mask-after':(onset+.0003,2.8),'mask-track':(1.0,2.8),'mask-lost':(1.0,2.8),'highlight':(1.0,2.8)}[variant]
  m={'kind':'highlight' if variant=='highlight' else 'solid','color':'#000000' if variant!='highlight' else '#e7b84b','strength':1,'start':a,'end':b,'x':.2,'y':.2,'width':.3,'height':.2}
  if variant in ('masked','mask-lost'):m['tracking']={'keyframes':[],'lost':[{'start':a,'end':b}]}
  elif variant=='mask-track':m['tracking']={'keyframes':[{'t':1.0,'x':.2,'y':.2},{'t':1.9,'x':.25,'y':.25}], 'lost':[{'start':onset,'end':b}]}
  p['masks']=[m]
 (F/'project.json').write_text(json.dumps(p))
 for a in F.glob('*.yuv'):a.unlink()
 print('FIXTURE',variant,{p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--expect-old-predecessor',action='store_true',help='Diagnostic baseline 0.5.157: fractional gap jump lands on predecessor')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
tmp=TemporaryDirectory(prefix='sf-motion-source-jump-') if args.work is None else None
T=Path(tmp.name) if tmp else args.work.resolve()
if not tmp:T.mkdir(parents=True,exist_ok=False)
fixtures_root=T/'fixtures';fixtures_root.mkdir()
for variant in VARIANTS:
 F=fixtures_root/variant;F.mkdir();make_fixture(F,variant)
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
for(const name of ['pointerdown','pointerup','pointermove','click','keydown','keyup'])document.addEventListener(name,e=>{if(e.isTrusted){let v={event:name,key:e.key??null,target:e.target?.closest('[data-testid]')?.getAttribute('data-testid')??null,repeat:e.repeat??null,shift:e.shiftKey??null,alt:e.altKey??null,ctrl:e.ctrlKey??null,meta:e.metaKey??null};keys.push(v);queueMicrotask(()=>v.prevented=e.defaultPrevented)}},true);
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
  for case,variant in ((a,b) for a in args.cases for b in VARIANTS):
   F=fixtures_root/variant
   folder=projects/str(uuid4());folder.mkdir();out=W/(case+'-'+variant);out.mkdir()
   for n in ('screen.mov','camera.mov'):
    if (F/n).is_file():os.link(F/n,folder/n)
   spec=json.loads((F/'project.json').read_text());defaults=json.loads(sp.check_output(['node','--input-type=module','-e',"import {DEFAULT_STYLE} from './Core/timeline.mjs';console.log(JSON.stringify(DEFAULT_STYLE))"],cwd=R,text=True));spec['style']={**defaults,**spec['style']}
   (folder/'project.json').write_text(json.dumps(spec));initial=api('open',{'id':folder.name})['project'];fixtures={n:pin(folder/n) for n in ('screen.mov','camera.mov','project.json') if (folder/n).is_file()}
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};reports=[];cases=[];hold={'active':False,'post':False};held=[];heldPost=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'startUs':b.get('startUs'),'endUs':b.get('endUs'),'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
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



   def add_response(resp):
    if urlsplit(resp.url).path=='/api/source-motion' and resp.request.method=='POST':
     data=resp.json();reports.append({'status':resp.status,'body':{k:v for k,v in data.items() if k!='requestId'}})
   page.on('response',add_response)
   def check(fps=60):
    n=len(posts);r=len(reports)
    ids('tab-Motion').click();ids('motion-fps-'+str(fps)).click();ids('motion-check').click()
    until(lambda:len(reports)==r+1 and ids('motion-worst-jump').is_visible(),('real motion report',variant))
    row=reports[-1];assert row['status']==200 and len(posts)==n+1 and posts[-1]['path']=='/api/source-motion'
    assert posts[-1]['fps']==fps and posts[-1]['startUs']==0 and posts[-1]['endUs']==round(initial['duration']*1e6)
    data=row['body'];expected={'aligned':(357,1,66.666667,2),'round-up':(357,1,66.666667,2.016667),'short':(47,0,1.666667,.003333)}.get(variant,(357,1,66.666667,1.983333))
    assert (data['samples'],data['longIntervals'],data['worstMs'],data['worstAt'])==expected and data['intervals']==data['samples']-1,(variant,data)
    print('REPORT',case,variant,data,flush=True)
    return data
   def jump(report,name,playing=False):
    if playing:
     go(.3,'source');ids('play').click();until(lambda:q if (q:=read()) and not q['paused'] and q['time']>.4 else None,'actual playing before gap jump')
    else:go(0,'source')
    q=read();n=len(posts);label=ids('motion-worst-jump').inner_text()
    ids('motion-worst-jump').click()
    target=report['worstAt']
    z=stable('source',target);tr=actiontrace(q)
    milli,physical={'primary':(1.983,118) if args.expect_old_predecessor else (1.984,119),'aligned':(2,120),'round-up':(2.017,121),'short':(.003,3)}.get(variant,(1.983,118))
    assert abs(z['time']-milli)<1e-6 and z['screen']==physical,(name,q,z,report,tr)
    assert z['instance']==q['instance'] and z['paused'] and len(posts)==n
    assert [v['time'] for v in tr['setters']]==[milli],(name,tr)
    assert sum(e['event']=='seeked' for e in tr['events'])==1 and not any(e['event'] in ('play','ended','loadedmetadata','emptied') for e in tr['events']),tr
    assert any(e['event']=='click' and e['target']=='motion-worst-jump' for e in tr['trusted'])
    guides=page.evaluate("""()=>({guide:[...document.querySelectorAll('[data-testid^="guide-"]')].map(v=>{let c=getComputedStyle(v);return {id:v.getAttribute('data-testid'),background:c.backgroundColor,border:c.borderWidth,left:v.style.left,top:v.style.top,width:v.style.width,height:v.style.height}}),lost:!!document.querySelector('[data-testid="lost-screen"]')})""")
    count=1 if variant in ('mask-track','mask-lost','highlight') else 0
    assert len(guides['guide'])==count and guides['lost']==(variant=='mask-lost'),(variant,guides)
    print('JUMP',case,variant,name,'report',target,'display',z['time'],z['screen'],'guide',guides,flush=True)
    return {'name':name,'label':label,'report':report,'before':q,'after':z,'guides':guides,**tr}
   def same_go(t,expected,name):
    q=read();z=go(t,'source');tr=actiontrace(q)
    assert z['screen']==expected and z['instance']==q['instance'] and len(tr['setters'])==1
    return {'name':name,'logicalInput':t,'display':z,'trace':tr}
   def wait_save(expect_model,n):
    until(lambda:len(posts)==n+1 and api('project')['project']==expect_model,'exact persisted model',40)
    expect(ids('save')).to_be_disabled()
    assert posts[-1]['path']=='/api/project'
   stable('source',0);data=check()
   observations=[jump(data,'paused')]
   if variant in COMPOUND:
    # Physical diagnostic action only: ordinary typed source times and
    # exact +1 sec still keep their literal previous behavior.
    observations.append(same_go(1.983333,118,'manual-before'))
    observations.append(same_go(1.984,119,'manual-after'))
    q=go(.983333,'source');ids('forward').click();z=stable('source',1.983333);assert z['screen']==118 and z['time']==1.983
    observations.append({'name':'ordinary-nudge','before':q,'after':z,**actiontrace(q)})
    observations.append(jump(data,'playing',True))
    if variant=='primary':page.screenshot(path=out/'motion-gap-inspection.png')
    # Changing the explicit target revokes this report; a new actual check
    # must return before the jump reappears.
    ids('motion-fps-30').click();assert not ids('motion-worst-jump').is_visible()
    data=check()
    ids('export-fps').get_by_role('combobox').click();opt=page.get_by_role('option',name='60 fps',exact=True)
    if opt.count()==1:opt.click()
    else:page.get_by_text('60 fps',exact=True).click()
    render('motion60');assert not ids('motion-worst-jump').is_visible()
    render('manual60','export')
    ids('source').click();stable('source');assert not ids('motion-worst-jump').is_visible()
    data=check()
    observations.append(jump(data,'fresh-source'))
    # The reported logical source coordinate, not the displayed whole
    # millisecond, must be what Split actually saves. Undo retains original.
    assert ids('split').is_enabled()
    old=copy.deepcopy(initial);cuts=old['segments'];t=data['worstAt']
    at=next(i for i,q in enumerate(cuts) if q['start']<t<q['end']);c=cuts[at]
    expected=copy.deepcopy(initial);expected['segments']=cuts[:at]+[{**c,'end':t},{**c,'start':t}]+cuts[at+1:]
    n=len(posts);ids('split').click();wait_save(expected,n);assert not ids('motion-worst-jump').is_visible()
    observations.append({'name':'persisted-logical-split','target':t,'savedSegments':api('project')['project']['segments']})
    n=len(posts);ids('undo').click();wait_save(initial,n);assert api('project')['project']==initial
    render('motion60-restored');render('manual60-restored','export');render('draft30',profile='draft30')
    assert outputs['motion60']['sha']==outputs['motion60-restored']['sha'] and outputs['manual60']['sha']==outputs['manual60-restored']['sha']
    assert [p['path'] for p in posts]==['/api/source-motion','/api/source-motion','/api/preview','/api/export','/api/source-motion','/api/project','/api/project','/api/preview','/api/export','/api/preview'],posts
   else:
    # Other report clocks are real media, not mocked claims about a host.
    # The aligned, already-rounded-up and sub-2ms controls preserve old seeks.
    assert [p['path'] for p in posts]==['/api/source-motion'],posts
   assert api('project')['project']==initial
   assert all(pin(folder/n)==v for n,v in fixtures.items() if n!='project.json') and all(pin(folder/n)==v for n,v in saved.items())
   if variant not in COMPOUND:assert pin(folder/'project.json')==fixtures['project.json']
   until(lambda:len(statuses)==len(posts) and all(s==200 for _,s in statuses),'all deliberate actual POSTs')
   results[case+'-'+variant]={'viewport':case,'variant':variant,'folder':folder.name,'fixturePins':fixtures,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,
    'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'observations':observations,'reports':reports,'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,variant,len(observations),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
