"""Actual Web/Linux Auto from clicks no-op ownership regression.
Run exact official NSH .9, Chromium, Playwright and FFmpeg. Synthetic only.
Use --expect-old-auto with --root of the prior 0.5.161 source for diagnosis.
No native recording, physical playback, or general privacy certification.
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
 segments=[{'start':a/60,'end':b/60,'rate':1} for a,b in [(0,48),(96,144),(180,330)]]
 p={'title':'Auto zoom review QA','screen':'screen.mov','camera':'camera.mov','events':'events.json','zooms':[],'duration':6,'sourceSize':{'width':320,'height':180},'segments':segments,
  'style':{'aspect':'source','padding':0,'cornerRadius':0,'shadow':False,'showCursor':False,'showClicks':False,'showCamera':True,'cameraScale':.30,'cameraShape':'square','cameraPosition':'bottom-right','mirrorCamera':False,'cameraAvoidClicks':False,'cameraBorderWidth':0,'systemVolume':1,'micVolume':1,'micNoiseReduction':False,'normalizeAudio':False},
  'masks':[{'kind':'solid','color':'#000000','strength':1,'start':180/60,'end':330/60,'x':.2,'y':.2,'width':.3,'height':.2,'tracking':{'keyframes':[],'lost':[{'start':180/60,'end':330/60}]}}]}
 (F/'project.json').write_text(json.dumps(p))
 (F/'events.json').write_text(json.dumps({'duration':6,'events':[{'kind':'move','t':.2,'x':.5,'y':.5},{'kind':'click','t':1,'x':.5,'y':.5}]}))
 for a in F.glob('*.yuv'):a.unlink()
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()})

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--expect-old-auto',action='store_true')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
tmp=TemporaryDirectory(prefix='sf-autozoom-noop-') if args.work is None else None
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
return {kind:window.qa.kind(v),rev:new URL(v.currentSrc||v.src||location.href).searchParams.get('rev'),instance:window.qa.id(v),screen,camera,time:v.currentTime,ready:v.readyState,muted:v.muted,volume:v.volume,paused:v.paused,seeking:v.seeking,error:v.error?.code??null,dimensions:[v.videoWidth,v.videoHeight],top,left,setters:window.qa.q.length,events:window.qa.ev.length,keys:window.qa.keys.length}})"""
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
   for n in ('screen.mov','camera.mov','events.json'):os.link(F/n,folder/n)
   spec=json.loads((F/'project.json').read_text());defaults=json.loads(sp.check_output(['node','--input-type=module','-e',"import {DEFAULT_STYLE} from './Core/timeline.mjs';console.log(JSON.stringify(DEFAULT_STYLE))"],cwd=R,text=True));spec['style']={**defaults,**spec['style']}
   (folder/'project.json').write_text(json.dumps(spec));initial=api('open',{'id':folder.name})['project'];fixtures={n:pin(folder/n) for n in ('screen.mov','camera.mov','events.json','project.json')}
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};media=[];hold={'auto':False};held=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
    if hold['auto'] and req.method=='POST' and u.path=='/api/autozooms':
     res=hop.fetch(timeout=15000);assert res.status==200
     held.append((hop,res,res.json()));return
    if u.path.startswith(('/api/','/media/')):return hop.continue_()
    path=static/(u.path.lstrip('/') or 'index.html')
    if path.is_file() and path.resolve().is_relative_to(static):return hop.fulfill(path=path,content_type=mimetypes.guess_type(path)[0])
    return hop.fulfill(status=404,body='')
   page.route('**/*',route)
   def response(res):
    u=urlsplit(res.url)
    if res.request.method=='POST':statuses.append([u.path,res.status])
    if u.path.startswith('/media/'):media.append({'kind':'draft' if '/preview/' in u.path else 'source','status':res.status})
   page.on('response',response);page.goto(base,wait_until='domcontentloaded')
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
   # Test old behavior on .161 with --expect-old-auto, selected exact
   # profiled current owner on candidate. Unprofiled legacy stays old.
   old=args.expect_old_auto
   def settled_auto(n,code=200):
    until(lambda:len(posts)==n+1 and len(statuses)==n+1 and statuses[-1]==['/api/autozooms',code] and ids('auto-zoom').is_enabled(),'real Auto completion')
   def current():
    j=api('status');p=folder/('preview-'+j['preview']['rev']+'.mp4')
    assert j['preview']['state']=='done'
    return j,p,pin(p),pin(folder/'project.json')
   def auto(name,at,src_at,*,keep,playing=False,held_source=False,expected_zoom=0):
    q=go(at,'draft');ids('tab-Zoom').click();expect(ids('auto-zoom')).to_be_enabled()
    pre,dp,dp_pin,p_pin=current();before=read();n=len(posts);mi=len(media)
    assert len(pre['project'].get('zooms',[]))==expected_zoom
    if playing:
     ids('play').click();before=until(lambda:z if (z:=read()) and z['kind']=='draft' and not z['paused'] and z['ready']>=2 and z['time']>at+.13 else None,'actual advancing prior Auto')
    if held_source:hold['auto']=True
    if name=='motion-paused':
     assert str(T) not in page.locator('body').inner_text() and token not in page.locator('body').inner_text()
     page.screenshot(path=out/'before-auto.png')
    ids('auto-zoom').click()
    if held_source:
     until(lambda:len(held)==1,'auth received held Auto no-op')
     assert held[0][2]==pre
     ids('source').click();selected=stable('source',src_at);afterselect=read()
     hold['auto']=False;hop,res,_=held.pop();hop.fulfill(response=res)
    settled_auto(n)
    page.wait_for_timeout(180);post=api('status')
    assert pre==post and pin(dp)==dp_pin and pin(folder/'project.json')==p_pin
    after=stable('source' if held_source or not keep else 'draft',None if playing else src_at if held_source or not keep else at)
    trace=actiontrace(before)
    assert ids('draft').is_enabled()==keep
    assert after['paused'] and ids('undo').is_enabled()==False
    if held_source:
     assert after['instance']==selected['instance'] and after['time']==selected['time'] and after['screen']==selected['screen']
     assert not actiontrace(afterselect)['setters'] and not actiontrace(afterselect)['events'],actiontrace(afterselect)
    elif keep:
     assert after['instance']==before['instance'] and after['rev']==before['rev'] and not trace['setters'] and not any(e['event'] in ('emptied','loadedmetadata','seeking','seeked') for e in trace['events'])
     assert not any(x['kind']=='source' for x in media[mi:])
     if not playing:assert all(after[k]==before[k] for k in ('time','screen','camera'))
     else:assert after['time']>=before['time'] and not any(e['event']=='ended' for e in trace['events'])
    else:
     assert any(e['event']=='loadedmetadata' and e['kind']=='source' for e in trace['events'])
     assert len(trace['setters'])==1
    if playing:assert any(e['event']=='pause' for e in trace['events']) and not any(e['event']=='ended' for e in trace['events'])
    if name in ('motion-paused','motion-masked'):
     content=page.locator('body').inner_text();assert str(T) not in content and token not in content
     page.screenshot(path=out/('after-auto.png' if name=='motion-paused' else 'masked-auto.png'))
    if name=='motion-masked' and keep:assert after['screen']==0 and after['top']==after['left']==0 and after['camera']==207
    if name=='motion-masked' and not keep:expect(ids('lost-screen')).to_be_visible()
    print('AUTO',case,name,before['kind'],before['time'],'->',after['kind'],after['time'],'draft',keep,flush=True)
    return {'before':before,'after':after,'kept':keep,'playing':playing,'heldSource':held_source,'sameStatus':True,'sameProjectPin':True,'sameDraftPin':True,'draftPin':dp_pin,'draftName':dp.name,'rev':pre['preview']['rev'],'profile':pre['preview'].get('profile'),'attemptPresent':bool(pre['preview'].get('attempt')),'trace':trace,'media':media[mi:]}
   def refresh(name,profile='motion60'):
    render(name,profile=profile);expect(ids('draft')).to_be_enabled()
   def failure():
    q=go(.805,'draft');ids('tab-Zoom').click();pre,dp,dp_pin,p_pin=current();n=len(posts);before=read()
    e=folder/'events.json';hidden=e.with_suffix('.hidden');orig=pin(e);e.rename(hidden)
    try:
     ids('auto-zoom').click()
     until(lambda:len(posts)==n+1 and len(statuses)==n+1 and statuses[-1][0]=='/api/autozooms' and statuses[-1][1]>=400 and ids('auto-zoom').is_enabled(),'actual missing-event failure')
    finally:hidden.rename(e)
    assert pin(e)==orig;after=stable('draft',.805)
    assert api('status')==pre and pin(dp)==dp_pin and pin(folder/'project.json')==p_pin and ids('draft').is_enabled()
    tr=actiontrace(before);assert not tr['setters'] and not tr['events']
    return {'before':before,'after':after,'status':statuses[-1][1],'trace':tr,'sameProjectAndDraft':True}
   def persist_project(n,want):
    # Explicit save, only after a real mutation; autosave is canceled by Save.
    expect(ids('save')).to_be_enabled();ids('save').click()
    until(lambda:len(posts)==n+1 and statuses[-1]==['/api/project',200] and not ids('save').is_enabled() and len(api('status')['project'].get('zooms',[]))==want,'saved genuine project edit')
    return api('status')
   r={};stable('source',0)
   ids('export-fps').get_by_role('combobox').click();opt=page.get_by_role('option',name='60 fps',exact=True)
   if opt.count()==1:opt.click()
   else:page.get_by_text('60 fps',exact=True).click()
   render('manual-original','export')
   refresh('legacy30','draft30')
   r['legacy30']=auto('legacy30',.805,1.605,keep=False);assert not r['legacy30']['attemptPresent']
   refresh('motion-original')
   r['motion-paused']=auto('motion-paused',.805,1.605,keep=not old);assert r['motion-paused']['attemptPresent']
   if old:refresh('after-paused')
   r['motion-masked']=auto('motion-masked',2.055,3.455,keep=not old)
   if old:refresh('after-masked')
   r['motion-playing']=auto('motion-playing',.2,.2,keep=not old,playing=True)
   if old:refresh('after-playing')
   r['held-source']=auto('held-source',.805,1.605,keep=not old,held_source=True)
   if old:refresh('after-held')
   else:ids('draft').click();stable('draft',.805)
   r['actual-error']=failure()
   refresh('profiled30','draft30')
   r['profiled30']=auto('profiled30',.805,1.605,keep=not old)
   assert r['profiled30']['profile']=='draft30' and r['profiled30']['attemptPresent']
   # Preserve previous manual receipt and actual source assets.
   assert pin(folder/'project.json')==fixtures['project.json']
   # A genuine manual zoom is persisted, renders, and the real Auto action
   # removes it (no retained click); this must NOT keep the obsolete draft.
   if not old:ids('source').click();stable('source')
   ids('tab-Zoom').click();ids('select-all').click();n=len(posts)
   ids('add-zoom').click();expect(ids('undo')).to_be_enabled()
   saved_zoom=persist_project(n,1);zoom=saved_zoom['project']['zooms'][0];assert zoom['scale']==1.75
   refresh('manual-zoom-motion')
   q=go(.805,'draft');ids('tab-Zoom').click();pre,dp,dp_pin,p_pin=current();n=len(posts)
   ids('auto-zoom').click();settled_auto(n)
   changed=api('status');z=stable('source',1.605)
   assert changed['project']['zooms']==[] and changed['exportSlot']!=pre['exportSlot'] and changed['preview']['state']=='idle' and not ids('draft').is_enabled()
   until(lambda:not dp.exists(),'server retires genuinely changed draft file')
   assert pin(folder/'project.json')!=p_pin and ids('undo').is_enabled()
   r['changed-auto']={'before':q,'after':z,'oldRev':pre['preview']['rev'],'draftRetired':True,'projectChanged':True,'slotChanged':True,'trace':actiontrace(q)}
   n=len(posts);ids('undo').click();undo=persist_project(n,1)
   assert undo['project']['zooms']==[zoom] and not ids('draft').is_enabled()
   refresh('manual-zoom-undo')
   assert outputs['manual-zoom-undo']['sha']==outputs['manual-zoom-motion']['sha']
   # Second actual Auto restores original content, then manual export as
   # before. Keep files for independent physical and signed audio oracle.
   ids('tab-Zoom').click();n=len(posts);ids('auto-zoom').click();settled_auto(n)
   done=api('status');assert done['project']==initial and done['preview']['state']=='idle'
   render('manual-restored','export');assert outputs['manual-restored']['sha']==outputs['manual-original']['sha']
   for n,v in fixtures.items():
    if n!='project.json':assert pin(folder/n)==v
   assert all(pin(folder/n)==v for n,v in saved.items())
   assert api('project')['project']==initial and len(statuses)==len(posts)
   for name in ('after-paused','after-masked','after-playing','after-held'):
    if name in outputs:assert outputs[name]['sha']==outputs['motion-original']['sha']
   results[case]={'folder':folder.name,'fixturePins':fixtures,'savedPins':saved,'projectEnd':pin(folder/'project.json'),'outputs':outputs,'posts':[{k:v for k,v in x.items() if k not in ('requestId','slot')} for x in posts],'statuses':statuses,'observations':r,'projectRestored':True,'initialProject':initial,'zoom':zoom,'media':media}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS observed',case,flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close()
 if tmp:tmp.cleanup()
