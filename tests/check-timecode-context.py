"""Real authenticated Web/Linux two-clock Go field context regression.
Run with official NSH .9, pinned Chrome, FFmpeg and Playwright:
  python3 -B tests/check-timecode-context.py --chrome /path/to/chrome-headless-shell
Use --expect-old-context only to diagnose the exact old generic clock label.
Use --work to retain the synthetic fixture, actual media, raw proof and screenshots.
No native capture, physical listening, AT or performance claim.
"""
from pathlib import Path
import argparse,hashlib,json,mimetypes,os,re,secrets,shutil,socket,subprocess as sp,sys,time,wave,struct
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
from urllib.error import URLError
from uuid import uuid4
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect, Error as BrowserError
def make_fixture(F):
 W,H,N=320,180,240
 raw=F/'screen.yuv'
 with raw.open('wb') as f:
  chroma=bytes([128])*(W*H//2)
  for n in range(N):
   y=bytearray([65])*W*H
   for bit in range(9):
    lo=bit*W//9;hi=(bit+1)*W//9
    for row in range(10,44):y[row*W+lo:row*W+hi]=bytes([220 if n&(1<<bit) else 23])*(hi-lo)
   x=12+n*7%(W-50)
   for row in range(75,102):y[row*W+x:row*W+x+32]=bytes([155])*32
   f.write(y);f.write(chroma)
 s=bytearray()
 for i in range(N*800):
  l=(i*47%137)-68;r=(i*71%173)-86
  if i%2401<131:l+=3300 if i%3 else -2800
  if (i+413)%2939<173:r+=-4300 if i%5 else 2700
  s.extend(struct.pack('<hh',l,r))
 wav=F/'diagnostic.wav';mov=F/'screen.mov'
 with wave.open(str(wav),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(s)
 sp.run(['ffmpeg','-nostdin','-v','error','-f','rawvideo','-pix_fmt','yuv420p','-s','320x180','-r','60','-i',str(raw),'-i',str(wav),'-c:v','libx264','-preset','ultrafast','-threads','2','-crf','12','-g','60','-bf','0','-pix_fmt','yuv420p','-c:a','pcm_s16le','-movflags','+faststart',str(mov)],check=True,timeout=90)
 raw.unlink()
 p={'title':'Timeline clock QA','screen':'screen.mov','duration':4,'sourceSize':{'width':W,'height':H},'segments':[dict(start=0,end=1,rate=1),dict(start=2,end=4,rate=1)],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')
ap.add_argument('--expect-old-context',action='store_true',help='Diagnose exact old generic naming, not a seek failure')
ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args();args.candidate=not args.expect_old_context
tmp=TemporaryDirectory(prefix='sf-canvas-key-') if args.work is None else None
T=Path(tmp.name) if tmp else args.work.resolve()
if not tmp:T.mkdir(parents=True,exist_ok=False)
F=T/'fixture';F.mkdir();make_fixture(F)
R=args.root.resolve();W=T/'web';W.mkdir();projects=W/'projects';projects.mkdir()
sys.path.insert(0,str(R/'scripts'));import session
def htext(text):return hashlib.sha256(text.encode()).hexdigest()
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);s=p.stat();return {'sha':h(p),'size':s.st_size,'inode':s.st_ino,'mtime':s.st_mtime_ns,'mode':oct(s.st_mode&0o777)}
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
token=secrets.token_hex(32);session.PORT=port;ui=session.stage_ui(R,W/'staged',token)
c=json.loads((ui/'nsh.json').read_text())
for rule in c['capabilities']['network']['http']:rule['port']=port
(ui/'nsh.json').write_text(json.dumps(c))
sp.run(['nsh','package','.','--target','web','-o',str(W/'web')],cwd=ui,check=True,timeout=150)
static=next((W/'web').rglob('index.html')).parent
staged={str(p.relative_to(W/'staged')):h(p) for p in (W/'staged').rglob('*') if p.is_file() and p.name!='connection.ts' and '.nsh' not in p.parts and 'node_modules' not in p.parts}
assert len(staged)==22
for n,sha in staged.items():
 if n!='UI/nsh.json':assert h(R/n)==sha,n
conn=ui/'connection.ts';assert conn.stat().st_mode&0o777==0o600 and conn.read_text()==f'export const bridgePort = {port};\nexport const bridgeToken = "{token}";\n'
(W/'package.json').write_text(json.dumps({'root':str(R),'port':port,'indexSHA':h(static/'index.html'),'staged':staged,'connectionExact':True,'connectionMode':'0600'},indent=2))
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
  for case in args.cases:
   folder=projects/str(uuid4());folder.mkdir();out=W/case;out.mkdir()
   for n in ('screen.mov',):shutil.copyfile(F/n,folder/n)
   spec=json.loads((F/'project.json').read_text());defaults=json.loads(sp.check_output(['node','--input-type=module','-e',"import {DEFAULT_STYLE} from './Core/timeline.mjs';console.log(JSON.stringify(DEFAULT_STYLE))"],cwd=R,text=True));spec['style']={**defaults,**spec['style']}
   (folder/'project.json').write_text(json.dumps(spec));fixtures={n:pin(folder/n) for n in ('screen.mov','project.json')}
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};cases=[];media=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot')})
    if u.path.startswith('/media/'):
     from urllib.parse import parse_qs
     media.append({'path':u.path,'rev':parse_qs(u.query).get('rev',[None])[0],'auth':parse_qs(u.query).get('token')==[token],'range':req.headers.get('range')})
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
    last=None;since=0
    def sample():
     nonlocal last,since
     q=read()
     if not q or q['kind']!=kind or (rev is not None and q['rev']!=rev) or q['ready']<2 or not q['paused'] or q['seeking'] or q['error'] is not None or (t is not None and abs(q['time']-t)>=.009):last=None;return None
     ev=[e['event'] for e in page.evaluate('()=>window.qa.ev') if e['media']==q['instance']]
     if 'loadedmetadata' not in ev or 'seeked' not in ev or ('seeking' in ev and max(i for i,e in enumerate(ev) if e=='seeking')>max(i for i,e in enumerate(ev) if e=='seeked')):last=None;return None
     sig=tuple(q[n] for n in ('instance','kind','rev','time','screen','setters','events'))
     if sig!=last:last=sig;since=time.monotonic();return None
     return q if time.monotonic()-since>=.15 else None
    return until(sample,('stable',kind,t,rev))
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
    if kind=='export':assert src.name not in saved;saved[src.name]=pin(src)
    else:stable('draft',rev=j['rev'])
    expect(ids('export-mp4')).to_be_enabled(timeout=30000)


   def focused():
    return page.evaluate("document.activeElement?.closest('[data-testid]')?.getAttribute('data-testid') ?? null")
   def focus_via_tab(target):
    ids('timecode').locator('input').click()
    trail=[focused()]
    for _ in range(40):
     if focused()==target:return trail
     page.keyboard.press('Tab');trail.append(focused())
    raise AssertionError((target,trail))
   def select(label,value):
    ids(label).get_by_role('combobox').click();o=page.get_by_role('option',name=value,exact=True)
    if o.count()==1:o.click()
    else:page.get_by_text(value,exact=True).click()
   def check_pins():
    assert pin(folder/'screen.mov')==fixtures['screen.mov']
    assert all(pin(folder/n)==v for n,v in saved.items())

   r=[]
   inp=ids('timecode').locator('input')
   def save_partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'fixturePins':fixtures,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':r,'initial':initial,'current':api('project')['project']},indent=2))
   def context(kind):
    # Field-local semantics only, not text from mode buttons or other UI.
    dom=inp.evaluate("""(n)=>{if(!window.qa.inputNode)window.qa.inputNode=n;
      const b=e=>{let r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,r.width,r.height]};
      let box=n.closest('[data-testid="timecode"]');let c=document.querySelector('[data-testid="timecode-context"]');
      let buttons=['source','draft','jump','undo','redo','render-preview'].map(t=>{let e=document.querySelector('[data-testid="'+t+'"]');return {id:t,rect:b(e),display:e.innerText}});
      let tb=box;while(tb&&!tb.contains(document.querySelector('[data-testid="jump"]')))tb=tb.parentElement;
      let warning=document.querySelector('[data-testid="time-warning"]');
      let geom=e=>({rect:b(e),scroll:[e.scrollWidth,e.scrollHeight],client:[e.clientWidth,e.clientHeight],text:e.innerText||''});
      let neighbours=Array.from(tb.children).map(geom);
      
      return {sameNode:window.qa.inputNode===n,connected:n.isConnected,rect:b(n),wrapper:b(box),toolbar:b(tb),buttons,
        context:c?{rect:b(c),text:c.innerText,scrollWidth:c.scrollWidth,clientWidth:c.clientWidth,scrollHeight:c.scrollHeight,clientHeight:c.clientHeight}:null,
        label:n.getAttribute('aria-label')||box.getAttribute('aria-label'),invalid:n.getAttribute('aria-invalid')||box.getAttribute('aria-invalid'),
        description:n.getAttribute('aria-description')||box.getAttribute('aria-description'),
        describedBy:n.getAttribute('aria-describedby')||box.getAttribute('aria-describedby'),
        toolbarGeometry:geom(tb),inputGeometry:geom(n),wrapperGeometry:geom(box),warning:geom(warning),neighbours,
        placeholder:n.placeholder,value:n.value,focus:document.activeElement===n,active:{tag:document.activeElement?.tagName,role:document.activeElement?.getAttribute('role'),testID:document.activeElement?.closest('[data-testid]')?.getAttribute('data-testid')??null}}
    }""")
    name='Go to '+('source' if kind=='source' else 'edited')+' time' if args.candidate else 'Go to time'
    assert dom['sameNode'] and dom['connected'] and dom['label']==name and dom['placeholder']=='mm:ss.sss',dom
    assert page.get_by_role('textbox',name=name,exact=True).count()==1,dom
    cdp=page.context.new_cdp_session(page);ax=cdp.send('Accessibility.getFullAXTree');cdp.detach()
    names=[(x.get('name',{}).get('value'),x.get('role',{}).get('value')) for x in ax['nodes'] if not x.get('ignored')]
    assert (name,'textbox') in names,(name,names)
    axnodes=[x for x in ax['nodes'] if not x.get('ignored') and x.get('name',{}).get('value')==name and x.get('role',{}).get('value')=='textbox']
    assert len(axnodes)==1
    if args.candidate:
     contextText='Source time' if kind=='source' else 'Edited time'
     assert not any(n==contextText for n,_ in names),names
    dom['axDescription']=axnodes[0].get('description',{}).get('value','')
    dom['axInvalid']=next((x['value']['value'] for x in axnodes[0].get('properties',[]) if x['name']=='invalid'),None)
    warning='Enter seconds or hh:mm:ss.sss within the current video.'
    assert dom['axDescription']==(warning if dom['invalid']=='true' else '')
    tx,ty,tr,tb,_,_=dom['toolbar']
    assert dom['toolbar'][5]==47 and dom['wrapper'][4:]==[104,27],dom
    for key,g in [('input',dom['inputGeometry']),('wrapper',dom['wrapperGeometry']),('warning',dom['warning'])]+[(b['id'],{'rect':b['rect']}) for b in dom['buttons']]:
     x,y,rr,bb,_,_=g['rect']
     assert tx-1<=x<=rr<=tr+1 and ty-1<=y<=bb<=tb+1,(key,dom)
    def intersects(a,b):return min(a[2],b[2])-max(a[0],b[0])>1 and min(a[3],b[3])-max(a[1],b[1])>1
    assert not any(intersects(dom['rect'],b['rect']) for b in dom['buttons']),dom
    assert not intersects(dom['rect'],dom['warning']['rect']),dom
    dom['clip']={key:[g['scroll'][i]-g['client'][i] for i in (0,1)] for key,g in [('toolbar',dom['toolbarGeometry']),('input',dom['inputGeometry']),('wrapper',dom['wrapperGeometry']),('warning',dom['warning'])]}
    if args.candidate:
     assert all(v==[0,0] for v in dom['clip'].values()),dom
     c=dom['context'];assert c['text']==('Source time' if kind=='source' else 'Edited time'),dom
     x,y,rr,bb,w,h=c['rect'];ix,iy,ir,ib,_,_=dom['wrapper'];tx,ty,tr,tb,_,_=dom['toolbar']
     assert tx<=x<rr<=tr and ty<=y<bb<=iy<ib<=tb and ix-1<=x<rr<=ir+1,dom
     assert c['scrollWidth']<=c['clientWidth']+1 and c['scrollHeight']<=c['clientHeight']+1,dom
     for button in dom['buttons']:
      bx,by,br,bb,_,_=button['rect'];assert br<=x+1 or rr<=bx+1 or bb<=y+1 or c['rect'][3]<=by+1,dom
    else:assert dom['context'] is None,dom
    return dom
   def fill(value):
    inp.click();inp.press('Control+A');inp.press_sequentially(str(value),delay=20)
    assert inp.input_value()==str(value) and inp.evaluate('(n)=>document.activeElement===n')
   def submit(name,kind,value,physical,by='pointer',typed=True):
    before=stable(kind);st=api('status');p0=pin(folder/'project.json');n=len(posts)
    statusBefore=htext(ids('status').inner_text());copyBefore=page.get_by_role('button',name='Copy path',exact=True).count()
    if typed:fill(value)
    ctx=context(kind);assert ctx['value']==str(value)
    if by=='pointer':ids('jump').click()
    else:inp.press('Enter')
    if physical is not None:
     after=stable(kind,float(value));assert after['screen']==physical,(name,after,physical)
     assert inp.input_value()=='' and ids('time-warning').inner_text()==''
    else:
     expect(ids('time-warning')).to_have_text('Enter seconds or hh:mm:ss.sss within the current video.')
     page.wait_for_timeout(180);after=read();assert after['time']==before['time'] and after['screen']==before['screen'] and after['paused']
     assert inp.input_value()==str(value)
    trace=actiontrace(before)
    assert all(before[k]==after[k] for k in ('instance','rev','kind','dimensions'))
    assert not any(e['event'] in ('loadedmetadata','emptied','play','pause','ended') for e in trace['events']),trace
    if physical is not None:
     assert len(trace['setters'])==1 and [e['event'] for e in trace['events']].count('seeked')==1,trace
    else:assert not trace['setters'] and not trace['events'],trace
    assert len(posts)==n and api('status')==st and pin(folder/'project.json')==p0;check_pins()
    assert any(e['event']=='click' and e['target']=='jump' for e in trace['trusted']) if by=='pointer' else any(e['event']=='keydown' and e['target']=='timecode' and e['key']=='Enter' for e in trace['trusted'])
    endctx=context(kind)
    statusAfter=htext(ids('status').inner_text());copyAfter=page.get_by_role('button',name='Copy path',exact=True).count()
    assert statusAfter==statusBefore and copyAfter==copyBefore,(name,copyBefore,copyAfter)
    if physical is None:assert endctx['invalid']=='true',endctx
    else:assert endctx['invalid']!='true',endctx
    if by=='enter':assert ctx['focus'] and not endctx['focus'] and endctx['active']['testID'] is None,endctx
    record={'name':name,'before':before,'after':after,'contextBefore':ctx,'contextAfter':endctx,'expectedPhysical':physical,'value':str(value),'by':by,'statusTextSHA':statusAfter,'copyPathButtonCount':copyAfter,**trace};r.append(record);save_partial()
    print('PASS',case,name,after['screen'],endctx['label'],flush=True)
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+folder.name).click()
   stable('source',0);initial=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   modelPin=pin(folder/'project.json')
   select('export-fps','60 fps');assert ids('resolution').count()==0
   assert context('source')['value']==''
   page.screenshot(path=out/'source-context.png')
   submit('source-1.5-pointer','source','1.5',90)
   submit('source-3.5-enter','source','3.5',210,'enter')
   submit('source-4.5-invalid','source','4.5',None)
   fill('3.5');assert ids('time-warning').inner_text()==''
   pending=context('source');assert pending['value']=='3.5'
   render('motion60')
   assert context('draft')['value']=='3.5';page.screenshot(path=out/'motion-context-pending.png')
   submit('motion3.5-invalid-pending','draft','3.5',None,typed=False)
   page.screenshot(path=out/'motion-invalid.png')
   submit('motion1.5-enter','draft','1.5',150,'enter')
   page.screenshot(path=out/'motion-context.png')
   render('manual60','export')
   expect(page.get_by_role('button',name='Copy path',exact=True)).to_be_visible(timeout=30000)
   submit('motion3.5-invalid-receipt','draft','3.5',None)
   ids('source').click();stable('source');assert context('source')['value']=='3.5' and ids('time-warning').inner_text()==''
   submit('source3.5-pending-correct','source','3.5',210,typed=False)
   render('draft30',profile='draft30')
   submit('draft30-3.5-invalid','draft','3.5',None,'enter')
   submit('draft30-1.5-pointer','draft','1.5',150)
   assert pin(folder/'project.json')==modelPin and api('project')['project']==initial
   expected=['/api/open','/api/preview','/api/export','/api/preview']
   assert [p['path'] for p in posts]==expected,posts
   until(lambda:len(statuses)==4 and all(s==200 for _,s in statuses),'4 deliberate real HTTP200')
   assert all(x['auth'] for x in media);check_pins()
   results[case]={'folder':folder.name,'fixturePins':fixtures,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':r,'initial':initial,'final':api('project')['project'],'projectExact':True,'modelPin':modelPin}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS',case,len(r),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
