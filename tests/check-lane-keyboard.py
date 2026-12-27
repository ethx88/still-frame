"""Real Web/Linux timeline coordinate-lane keyboard and pointer regression.

Run with official NSH .9 on PATH, FFmpeg and Playwright installed:
    python3 -B tests/check-lane-keyboard.py --chrome /path/to/chrome-headless-shell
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
 p={'title':'Timeline input QA','screen':'screen.mov','camera':'camera.mov','duration':6,'sourceSize':{'width':320,'height':180},'segments':segments,
  'style':{'aspect':'source','padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False,'showCamera':True,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False},
  'masks':[{'kind':'solid','color':'#000000','strength':1,'start':210/60,'end':350/60,'x':.2,'y':.2,'width':.3,'height':.2,'tracking':{'keyframes':[],'lost':[{'start':210/60,'end':350/60}]}}]}
 p['zooms']=[{'start':.75,'end':1.,'x':.5,'y':.5,'scale':1.75},{'start':1.9,'end':2.15,'x':.6,'y':.4,'scale':2}]
 p['captions']=[{'start':.75,'end':1.,'text':'First cue'},{'start':1.9,'end':2.15,'text':'Second cue'}]
 (F/'project.json').write_text(json.dumps(p))
 for a in F.glob('*.yuv'):a.unlink()
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()})

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--expect-old',action='store_true',help='Diagnostic reference for 0.5.159 only')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
tmp=TemporaryDirectory(prefix='sf-lane-keyboard-') if args.work is None else None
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
for(const name of ['pointerdown','pointerup','pointermove','click','keydown','keyup','touchstart','touchend'])document.addEventListener(name,e=>{if(e.isTrusted)keys.push({event:name,key:e.key??null,pointerType:e.pointerType??null,detail:e.detail??null,target:e.target?.closest('[data-testid]')?.getAttribute('data-testid')??null})},true);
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
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660},has_touch=True);page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};cases=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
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
   stable('source',0)
   ids('export-fps').get_by_role('combobox').click();opt=page.get_by_role('option',name='60 fps',exact=True)
   if opt.count()==1:opt.click()
   else:page.get_by_text('60 fps',exact=True).click()
   render('motion60')
   render('manual60','export')
   lanes={'clips':'Video track','zooms':'Zoom track','captions':'Text track','masks':'Mask track'}
   r={};q=go(.7,'draft');assert q['screen']==83 and q['camera']==83,q
   def focusid():
    return page.evaluate("()=>document.activeElement?.closest('[data-testid]')?.dataset.testid??null")
   def anchor():
    ids('timecode').locator('input').click()
    assert focusid()=='timecode'
   def tab_to(target,back=False):
    anchor();order=[]
    for _ in range(100):
     page.keyboard.press('Shift+Tab' if back else 'Tab')
     f=focusid();order.append(f)
     if f==target:return order
    raise AssertionError(('unreachable',target,order))
   def traversal(back=False):
    anchor();order=[]
    for _ in range(100):
     page.keyboard.press('Shift+Tab' if back else 'Tab')
     f=focusid();order.append(f)
     if f=='timecode':break
    assert order[-1]=='timecode',order
    assert all(x in order for x in ('scrubber','range','mark-in','mark-out','prev-cut','next-cut','tab-Zoom','tab-Text','tab-Mask')),order
    assert set(lanes).intersection(order)==(set(lanes) if args.expect_old else set()),order
    return order
   r['tabForward']=traversal();r['tabReverse']=traversal(True)
   # Observe actual browser accessibility, not an inferred label from source.
   a11y=page.context.new_cdp_session(page);doc=a11y.send('DOM.getDocument')['root']['nodeId'];ax={}
   for lane,name in lanes.items():
    node=a11y.send('DOM.querySelector',{'nodeId':doc,'selector':'[data-testid="'+lane+'"]'})['nodeId']
    backend=a11y.send('DOM.describeNode',{'nodeId':node})['node']['backendNodeId']
    nodes=a11y.send('Accessibility.getPartialAXTree',{'backendNodeId':backend,'fetchRelatives':False})['nodes']
    n=next(x for x in nodes if x.get('backendDOMNodeId')==backend)
    dom=ids(lane).evaluate("e=>({role:e.getAttribute('role'),tabIndex:e.getAttribute('tabindex'),label:e.getAttribute('aria-label')})")
    props={v['name']:v['value'].get('value') for v in n.get('properties',[])}
    ax[lane]={'dom':dom,'role':n.get('role',{}).get('value'),'name':n.get('name',{}).get('value'),'focusable':props.get('focusable',False),'ignored':n.get('ignored')}
    if args.expect_old:
     assert dom['role']=='button' and dom['tabIndex']=='0' and dom['label'] is None,ax[lane]
    else:
     assert dom=={'role':'group','tabIndex':None,'label':name} and ax[lane]['role']=='group' and ax[lane]['name']==name and not ax[lane]['focusable'] and not ax[lane]['ignored'],ax[lane]
   a11y.detach();r['accessibility']=ax
   def range_label():
    rows=ids('timeline').inner_text().splitlines()
    return next(x for x in rows if ' – ' in x)
   def draft(t=.7):
    if read()['kind']!='draft':ids('draft').click();stable('draft')
    return go(t,'draft')
   def same_picture(a,b):
    assert all(a[k]==b[k] for k in ('instance','rev','kind','time','screen','camera','paused')), (a,b)
   def quiet(before):
    q=read();tr=actiontrace(before)
    same_picture(before,q)
    assert not tr['setters'] and not tr['events'],tr
    return q,tr
   r['positionless']=[]
   # Real keyboard is the baseline: the old host exposed four stops, Enter
   # and Space sent a positionless press and the editor interpreted x=0.
   # The new host has no lane stop. Programmatic click on the actual DOM is
   # a *separate*, untrusted negative control, not an AT or key simulation.
   for lane in lanes:
    for key in ('Enter','Space'):
     draft();ids('select-all').click();n=len(posts)
     if args.expect_old:tab_to(lane)
     before=read();oldrange=range_label()
     if args.expect_old:
      page.keyboard.press(key)
      after=stable('source' if lane in ('zooms','masks') else 'draft',0)
      tr=actiontrace(before)
      assert after['screen']==0 and tr['setters'] and any(e['target']==lane and e['event']=='keydown' and e['key']==(' ' if key=='Space' else key) for e in tr['trusted']),tr
      assert (range_label()=='00:00.00 – 00:00.51' if lane=='clips' else range_label()==oldrange)
      method='trusted Tab/'+key
     else:
      ids(lane).evaluate("el=>el.click()")
      page.wait_for_timeout(140);after,tr=quiet(before)
      assert range_label()==oldrange
      method='DOM click() (untrusted no-coordinate control)'
     assert len(posts)==n
     r['positionless'].append({'lane':lane,'method':method,'before':before,'after':after,'rangeBefore':oldrange,'rangeAfter':range_label(),**tr})
   # Advancing playback must remain uninterrupted in the new positionless
   # diagnostic; old trusted activation resets the video and pauses.
   draft(.7);ids('select-all').click();ids('play').click()
   if args.expect_old:tab_to('clips')
   before=until(lambda:z if (z:=read()) and not z['paused'] and .79<z['time']<1.8 else None,'advancing before lane action')
   n=len(posts);oldrange=range_label()
   if args.expect_old:page.keyboard.press('Enter');after=stable('draft',0)
   else:
    for lane in lanes:ids(lane).evaluate("el=>el.click()")
    page.wait_for_timeout(190);after=read()
   tr=actiontrace(before);assert len(posts)==n
   if args.expect_old:assert after['paused'] and after['screen']==0 and tr['setters']
   else:
    assert after['instance']==before['instance'] and after['rev']==before['rev'] and not after['paused'] and after['time']>before['time']+.05 and after['time']<238/60-.05
    assert not tr['setters'] and not any(v['event'] in ('pause','ended','seeking','seeked','emptied','loadedmetadata') for v in tr['events']) and range_label()==oldrange,tr
    ids('play').click();stable('draft')
   r['playing']={'before':before,'after':after,'rangeBefore':oldrange,'rangeAfter':range_label(),**tr}
   # The actual named keyboard routes are preserved; they are not hidden
   # descendants of the coordinate lane. Deliberate key presses still work.
   r['keyboard']=[]
   def key_control(name,key,target,check):
    order=tab_to(target);before=read();n=len(posts)
    page.keyboard.press(key)
    q=check();tr=actiontrace(before)
    assert any(e['target']==target and e['event']=='keydown' for e in tr['trusted']),tr
    assert len(posts)==n
    r['keyboard'].append({'name':name,'order':order,'before':before,'after':q,'range':range_label(),**tr})
    return q
   draft(.7)
   key_control('previous cut','Enter','prev-cut',lambda:stable('draft',31/60))
   key_control('next cut','Space','next-cut',lambda:stable('draft',65/60))
   key_control('play','Enter','play',lambda:until(lambda:z if (z:=read()) and not z['paused'] and z['time']>1.1 else None,'played'))
   key_control('pause','Space','play',lambda:stable('draft'))
   draft(.7);key_control('mark in','Enter','mark-in',lambda:stable('draft',.7))
   key_control('all','Space','select-all',lambda:stable('draft',.7))
   assert range_label()=='00:00.00 – 00:06.00'
   # Named inspector selections retain their independent semantics.
   key_control('Zoom tab','Enter','tab-Zoom',lambda:stable('draft',.7))
   key_control('Zoom first','Space','next-zoom',lambda:stable('source',.875))
   expect(ids('inspector')).to_contain_text('1 / 2')
   key_control('Zoom next','Enter','next-zoom',lambda:stable('source',2.025))
   expect(ids('inspector')).to_contain_text('2 / 2')
   key_control('Text tab','Enter','tab-Text',lambda:stable('source',2.025))
   key_control('Text first','Space','next-caption',lambda:stable('source',.75))
   expect(ids('caption-input').locator('textarea')).to_have_value('First cue')
   key_control('Text next','Enter','next-caption',lambda:stable('source',1.9))
   expect(ids('caption-input').locator('textarea')).to_have_value('Second cue')
   key_control('Mask tab','Enter','tab-Mask',lambda:stable('source'))
   key_control('Mask first','Space','next-mask',lambda:stable('source',3.5))
   expect(ids('lost-screen')).to_be_visible()
   # Source video is original with guides; canvas read is NOT a redaction
   # check. Only sampled mask interior in rendered output is tested as opaque.
   r['pointer']=[]
   def pointer(name,lane,at,kind,expected_range=None,masked=False,touch=False):
    draft();n=len(posts);before=read()
    box=ids(lane).bounding_box();x=box['x']+box['width']*at/6;y=box['y']+box['height']*.5
    if touch:page.touchscreen.tap(x,y)
    else:page.mouse.click(x,y)
    q=stable(kind);tr=actiontrace(before)
    assert len(posts)==n and tr['setters'],(name,tr)
    assert any(e['target']==lane and e['event']=='pointerdown' and e['pointerType']==('touch' if touch else 'mouse') for e in tr['trusted']),tr
    if expected_range:assert range_label()==expected_range,(name,range_label())
    if masked:assert q['screen']==0 and q['top']<=1 and q['left']<=1 and q['camera']>210,q
    r['pointer'].append({'name':name,'lane':lane,'sourceCoordinate':at,'touch':touch,'before':before,'after':q,'range':range_label(),**tr})
    return q
   pointer('first retained','clips',.21,'draft','00:00.00 – 00:00.51')
   pointer('last retained masked','clips',4.23,'draft','00:03.50 – 00:05.83',True)
   pointer('video gap','clips',.88,'source','00:03.50 – 00:05.83')
   pointer('zoom first','zooms',.88,'source','00:00.75 – 00:01.00')
   expect(ids('inspector')).to_contain_text('1 / 2')
   pointer('zoom second','zooms',2.02,'source','00:01.90 – 00:02.15')
   expect(ids('inspector')).to_contain_text('2 / 2')
   pointer('caption first','captions',.88,'source','00:00.75 – 00:01.00')
   expect(ids('caption-input').locator('textarea')).to_have_value('First cue')
   pointer('caption second','captions',2.02,'source','00:01.90 – 00:02.15')
   expect(ids('caption-input').locator('textarea')).to_have_value('Second cue')
   pointer('mask selected','masks',4.22,'source','00:03.50 – 00:05.83')
   expect(ids('lost-screen')).to_be_visible()
   pointer('empty mask lane','masks',.21,'source','00:03.50 – 00:05.83')
   expect(ids('lost-screen')).not_to_be_visible()
   pointer('touch retained','clips',.21,'draft','00:00.00 – 00:00.51',touch=True)
   pointer('touch caption','captions',2.02,'source','00:01.90 – 00:02.15',touch=True)
   # A real keyboard edit and Undo remain possible after the lane focus
   # change. Preserve source pins and the old exported receipt.
   if read()['kind']!='source':ids('source').click();stable('source')
   go(1.4,'source');n=len(posts)
   tab_to('split');page.keyboard.press('Enter')
   until(lambda:len(posts)==n+1 and len(api('project')['project']['segments'])==len(initial['segments'])+1,'real keyboard Split',30)
   expect(ids('undo')).to_be_enabled(timeout=30000)
   tab_to('undo');page.keyboard.press('Enter')
   until(lambda:len(posts)==n+2 and api('project')['project']==initial,'real keyboard Undo',30)
   expect(ids('export-mp4')).to_be_enabled(timeout=30000)
   render('manual60-restored','export')
   render('motion60-restored')
   q=go(.7,'draft');assert q['screen']==83 and q['camera']==83
   if not args.expect_old:
    page.screenshot(path=out/'timeline-keyboard.png')
   assert api('project')['project']==initial
   assert all(pin(folder/n)==v for n,v in fixtures.items() if n!='project.json') and all(pin(folder/n)==v for n,v in saved.items())
   assert [p['path'] for p in posts]==['/api/preview','/api/export','/api/project','/api/project','/api/export','/api/preview'],posts
   until(lambda:len(statuses)==6 and all(s==200 for _,s in statuses),'six deliberate real HTTP200')
   assert outputs['manual60']['sha']==outputs['manual60-restored']['sha'] and outputs['motion60']['sha']==outputs['motion60-restored']['sha']
   results[case]={'folder':folder.name,'fixturePins':fixtures,'currentProject':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'observations':r,'projectExact':True,'lastPicture':q}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
