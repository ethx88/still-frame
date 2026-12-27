"""Real Web/Linux one-color shadow span editor/export byte-equivalence fixture.

Run with official NSH .9 on PATH, FFmpeg and Playwright installed:
    python3 -B tests/check-solid-shadow-web.py --chrome /path/to/chrome-headless-shell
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
 W,H=320,180;CW=CH=180;N=150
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
 segments=[{'start':a/60,'end':b/60,'rate':1} for a,b in [(0,60),(90,144)]]
 p={'title':'Solid shadow backdrop QA','screen':'screen.mov','camera':'camera.mov','duration':2.5,'sourceSize':{'width':320,'height':180},'segments':segments,
  'style':{'aspect':'16:9','padding':.08,'cornerRadius':16,'background':'#19253D','backgroundGradient':None,'shadow':True,'showCursor':False,'showClicks':False,'showCamera':True,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False},
  'masks':[{'kind':'solid','color':'#000000','strength':1,'start':120/60,'end':144/60,'x':.2,'y':.2,'width':.3,'height':.2,'tracking':{'keyframes':[],'lost':[{'start':120/60,'end':144/60}]}}]}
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
tmp=TemporaryDirectory(prefix='sf-solid-shadow-') if args.work is None else None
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
READ=r"""(()=>{let v=document.querySelector('video');if(!v)return null;return {kind:window.qa.kind(v),rev:new URL(v.currentSrc||v.src||location.href).searchParams.get('rev'),instance:window.qa.id(v),time:v.currentTime,ready:v.readyState,paused:v.paused,seeking:v.seeking,error:v.error?.code??null,dimensions:[v.videoWidth,v.videoHeight],setters:window.qa.q.length,events:window.qa.ev.length,keys:window.qa.keys.length}})"""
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
   posts=[];statuses=[];outputs={};saved={};cases=[];observations=[]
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
    assert all(q[k]==z[k] for k in ('instance','kind','rev','time','dimensions')) and q['paused'] and not q['seeking'],(z,q)
    return q
   def go(t,kind):
    ids('timecode').locator('input').fill(str(t));ids('jump').click();return stable(kind,t)
   def actiontrace(before):
    return {'setters':page.evaluate('(n)=>window.qa.q.slice(n)',before['setters']),'events':page.evaluate('(n)=>window.qa.ev.slice(n)',before['events']),'trusted':page.evaluate('(n)=>window.qa.keys.slice(n)',before['keys'])}
   def render(name,kind='preview',profile='motion60',style=None):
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
    dst=out/(name+'.mp4');shutil.copyfile(src,dst);outputs[name]={'name':dst.name,'sha':h(dst),'size':dst.stat().st_size,'style':style}
    if kind=='export':saved[src.name]=pin(src)
    else:stable('draft',rev=j['rev'])
    expect(ids('export-mp4')).to_be_enabled(timeout=30000)
   def check_pins():
    assert all(pin(folder/n)==v for n,v in fixtures.items() if n!='project.json')
    assert all(pin(folder/n)==v for n,v in saved.items())
   def pick(id,label):
    ids(id).get_by_role('combobox').click();opt=page.get_by_role('option',name=label,exact=True)
    if opt.count()==1:opt.click()
    else:page.get_by_text(label,exact=True).click()
   def switch(id,old):
    loc=ids(id);loc.scroll_into_view_if_needed();assert loc.get_attribute('aria-checked')==str(old).lower()
    loc.click()
   def set_aspect(label):
    loc=ids('aspect-'+label);loc.scroll_into_view_if_needed();loc.click()
   history=[initial]
   def edit(name,delta,action,undo=False):
    before=api('project')['project'];expected=copy.deepcopy(history[-2] if undo else before)
    if not undo:expected['style'].update(delta)
    n=len(posts);old=read()
    if not undo:ids('tab-Frame').click()
    action()
    until(lambda:len(posts)>=n+1 and api('project')['project']==expected,('actual persisted',name),40)
    expect(ids('save')).to_be_disabled(timeout=30000)
    assert len(posts)==n+1 and posts[n]['path']=='/api/project',posts[n:]
    assert not api('status').get('preview',{}).get('url'),'edit must invalidate previous Draft'
    stable('source')
    tr=actiontrace(old)
    if name=='padding-max':
     assert all(any(x['event']==e for x in tr['trusted']) for e in ('pointerdown','pointermove','pointerup')),tr
    else:assert any(x['event']=='click' for x in tr['trusted']),tr
    if undo:history.pop()
    else:history.append(expected)
    assert api('project')['project']==expected
    check_pins()
    observations.append({'action':name,'expectedStyle':delta,'model':expected,'trusted':tr['trusted'],'posts':1})
    print('EDIT',case,name,'project saved 1',flush=True)
   def pair(name,shot=False):
    model=api('project')['project'];st={k:model['style'][k] for k in ['aspect','background','backgroundGradient','shadow','padding','cornerRadius','cameraScale','cameraShape','cameraPosition']}
    render(name+'-draft',style=st)
    if shot:
     ids('tab-Frame').click()
     ids('shadow').scroll_into_view_if_needed()
     assert read()['kind']=='draft' and read()['ready']>=2
     page.screenshot(path=out/(name+'.png'))
    render(name+'-mp4','export',style=st)
    check_pins();assert api('project')['project']==model
    print('RENDER',case,name,st,flush=True)
   stable('source',0);pick('export-fps','60 fps');pick('resolution','720p')
   pair('default',True)
   def solid_color():
    node=ids('hex').locator('input');node.scroll_into_view_if_needed()
    node.fill('#734E36');ids('set-hex').click()
   edit('custom-solid',{'background':'#734E36'},solid_color)
   edit('corner-plus',{'cornerRadius':18},lambda:ids('corners-plus').click())
   pair('colored')
   edit('portrait',{'aspect':'9:16'},lambda:set_aspect('9:16'))
   pair('portrait',True)
   edit('square',{'aspect':'1:1'},lambda:set_aspect('1:1'))
   pair('square',True)
   def max_pad():
    slider=ids('padding');slider.scroll_into_view_if_needed()
    track=slider.bounding_box();thumb=page.get_by_role('slider',name='Padding',exact=True).bounding_box()
    assert track and thumb and track['width']>thumb['width'],(track,thumb)
    cx=thumb['x']+thumb['width']/2;cy=thumb['y']+thumb['height']/2
    page.mouse.move(cx,cy);page.mouse.down()
    page.mouse.move(track['x']+track['width']-thumb['width']/2+1,cy,steps=4)
    page.wait_for_timeout(130);page.mouse.up()
    print('PADDING POINTER',case,track,thumb,flush=True)
   edit('padding-max',{'padding':.35},max_pad)
   pair('narrow')
   edit('gradient-on',{'backgroundGradient':'#6357A9'},lambda:switch('gradient',False))
   pair('gradient-control')
   edit('gradient-off',{'backgroundGradient':None},lambda:switch('gradient',True))
   edit('shadow-off',{'shadow':False},lambda:switch('shadow',True))
   pair('no-shadow-control')
   for k in range(8):edit('undo-'+str(k+1),{},lambda:ids('undo').click(),True)
   assert len(history)==1 and api('project')['project']==initial
   pair('restored')
   endPin=pin(folder/'project.json');check_pins()
   assert {k for k in outputs}=={n+'-'+m for n in ['default','colored','portrait','square','narrow','gradient-control','no-shadow-control','restored'] for m in ['draft','mp4']}
   assert outputs['default-draft']['sha']==outputs['restored-draft']['sha'] and outputs['default-mp4']['sha']==outputs['restored-mp4']['sha']
   assert len(posts)==32 and sum(q['path']=='/api/project' for q in posts)==16 and sum(q['path']=='/api/preview' for q in posts)==8 and sum(q['path']=='/api/export' for q in posts)==8,posts
   until(lambda:len(statuses)==32 and all(s==200 for _,s in statuses),'32 deliberate actual POST200')
   results[case]={'folder':folder.name,'fixturePins':fixtures,'afterRestoreProjectPin':endPin,'savedPins':saved,'outputs':outputs,'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'observations':observations,'restoredProjectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
