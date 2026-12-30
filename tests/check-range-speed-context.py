"""Real Web/Linux NSH .9 range-speed state A/B checker; synthetic screen, no capture. Exact old expected-ambiguity diagnostic flag."""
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
 p={'title':'Range speed QA','screen':'screen.mov','duration':4,'sourceSize':{'width':W,'height':H},'segments':[dict(start=0,end=.5,rate=1),dict(start=.75,end=1,rate=1),dict(start=2,end=3,rate=2),dict(start=3,end=4,rate=1)],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--expect-old-ambiguity',action='store_true')
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')

ap.add_argument('--cases',nargs='+',choices=['wide','compact'],default=['wide','compact'])
args=ap.parse_args()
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
   custom=projects/str(uuid4());custom.mkdir();shutil.copyfile(F/'screen.mov',custom/'screen.mov')
   customSpec={**spec,'title':'Custom range speed QA','segments':[dict(start=0,end=1,rate=1.25),dict(start=2,end=3,rate=.125),dict(start=3,end=4,rate=15.999999999999998)]}
   (custom/'project.json').write_text(json.dumps(customSpec));customPins={n:pin(custom/n) for n in ('screen.mov','project.json')}
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1000,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};cases=[];media=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot'),'project':b.get('project') if u.path=='/api/project' else None})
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
   observations=[];controls=[];rangeTraces=[];focusControls=[]
   rates=['0.5','1','1.5','2','4']
   def context(expectRate,hasMedia):
    # Read actual DOM geometry and AX properties of existing speed actions. No app-state injection.
    dom=ids('speed-1').evaluate("""n=>{let row=n.parentElement;const b=e=>{let r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,r.width,r.height]};
      const g=e=>({rect:b(e),text:e.innerText||'',scroll:[e.scrollWidth,e.scrollHeight],client:[e.clientWidth,e.clientHeight],role:e.getAttribute('role'),label:e.getAttribute('aria-label'),selected:e.getAttribute('aria-selected'),pressed:e.getAttribute('aria-pressed'),disabled:e.getAttribute('aria-disabled'),tab:e.getAttribute('tabindex'),live:e.getAttribute('aria-live')});
      let cs=Array.from(row.children);let buttons=['0.5','1','1.5','2','4'].map(rate=>{let e=document.querySelector('[data-testid="speed-'+rate+'"]');return {id:'speed-'+rate,...g(e)}});
      let state=document.querySelector('[data-testid="range-speed-state"]');return {row:g(row),children:cs.map(g),buttons,state:state?g(state):null,export:g(cs[cs.length-1]),speed:g(cs[0]),focus:document.activeElement?.closest('[data-testid]')?.getAttribute('data-testid')??null};}""")
    # The label and geometry expose actual baseline ambiguity without asserting AX implementation of selected on button.
    assert dom['speed']['text']=='Speed' and dom['export']['text'].startswith('Export'),dom
    assert [b['text'] for b in dom['buttons']]==[r+'×' for r in rates],dom
    for r,b in zip(rates,dom['buttons']):
     assert ids('speed-'+r).is_enabled()==hasMedia,(expectRate,hasMedia,b)
    cdp=page.context.new_cdp_session(page);ax=cdp.send('Accessibility.getFullAXTree');cdp.detach()
    nodes=[x for x in ax['nodes'] if not x.get('ignored')]
    byname=lambda name,role:[x for x in nodes if x.get('name',{}).get('value')==name and x.get('role',{}).get('value')==role]
    dom['axButtons']={}
    for r in rates:
     n=byname(r+'×','button');assert len(n)==1,(r,n)
     dom['axButtons'][r]={'name':r+'×','role':'button','properties':{p['name']:p['value'].get('value') for p in n[0].get('properties',[]) if p['name'] in ('disabled','selected','pressed','focusable','focused')}}
    # Pinned host may expose selected via aria-selected or aria-pressed. Capture exact DOM and AX; only assert semantic observed highlight.
    selected=[r for r,b in zip(rates,dom['buttons']) if b['selected']=='true' or b['pressed']=='true']
    if not selected:
     selected=[r for r in rates if dom['axButtons'][r]['properties'].get('selected') is True or dom['axButtons'][r]['properties'].get('pressed') in (True,'true')]
    expectPreset=[r for r in rates if expectRate is not None and float(r)==expectRate] if hasMedia else []
    assert selected==expectPreset,(expectRate,hasMedia,selected,dom)
    dom['selectedPresets']=selected
    expectedText='No video in range' if not hasMedia else 'Mixed speeds' if expectRate is None else 'Selected '+str(expectRate).removesuffix('.0')+'×' if expectPreset else (str(expectRate)+'× (custom)' if len(str(expectRate))<=6 else 'Custom speed')
    expectAX='No video in selected range' if not hasMedia else 'Mixed speeds in selected range' if expectRate is None else 'Selected video speed '+str(expectRate).removesuffix('.0')+'×' if expectPreset else 'Selected video speed '+str(expectRate)+'× (not a preset)'
    dom['expectedState']={'text':expectedText,'AX':expectAX}
    if args.expect_old_ambiguity:
     assert dom['state'] is None and not any(x.get('name',{}).get('value')==expectAX for x in nodes),dom
    else:
     st=dom['state'];assert st and st['text']==expectedText and st['label']==expectAX,(dom,expectedText,expectAX)
     dom['stateAX']=[{'name':x.get('name',{}).get('value'),'role':x.get('role',{}).get('value'),'props':{v['name']:v['value'].get('value') for v in x.get('properties',[])}} for x in nodes if x.get('name',{}).get('value')==expectAX]
     assert len(dom['stateAX'])==1 and not any(x['props'].get('focusable') for x in dom['stateAX']),dom
     assert st['tab'] is None and st['live'] is None and st['role']=='group',dom
    row=dom['row']['rect'];blocks=[dom['speed'],*dom['buttons'],dom['export']]+([dom['state']] if dom['state'] else [])
    for b in blocks:
     g=b['rect'];assert row[0]-1<=g[0]<=g[2]<=row[2]+1 and row[1]-1<=g[1]<=g[3]<=row[3]+1,b
     assert b['scroll'][0]<=b['client'][0]+1 and b['scroll'][1]<=b['client'][1]+1,b
    # State is placed before Export; compare all occupied horizontal rects.
    blocks.sort(key=lambda b:b['rect'][0])
    assert all(a['rect'][2]<=b['rect'][0]+1 for a,b in zip(blocks[:-1],blocks[1:])),dom
    assert dom['row']['scroll'][0]<=dom['row']['client'][0]+1,dom
    return dom
   def range_text(a,b):
    def c(t):n=round(t*100);return f'00:{n//100:02}.{n%100:02}'
    return c(a)+' – '+c(b)
   def record(name,kind,a,b,rate,hasMedia):
    q=stable(kind);p0=pin(folder/'project.json');before=api('status');n=len(posts)
    expect(page.get_by_text(range_text(a,b),exact=True)).to_be_visible()
    dom=context(rate,hasMedia)
    after=stable(kind)
    assert all(q[k]==after[k] for k in ('kind','rev','instance','screen','time','setters','events')), (q,after)
    assert len(posts)==n and api('status')==before and pin(folder/'project.json')==p0
    check_pins()
    observations.append({'name':name,'mode':kind,'start':a,'end':b,'rate':rate,'hasMedia':hasMedia,'media':after,'geometry':dom,'posts':n,'modelPin':p0,'statusSHA':htext(json.dumps(before,sort_keys=True))})
    print('STATE',case,name,kind,range_text(a,b),rate,hasMedia,dom['selectedPresets'],'→',None if dom['state'] is None else dom['state']['text'],flush=True)
   def select_range(a,b):
    n=len(posts);st=api('status');mp=pin(folder/'project.json')
    q=stable('source');ids('select-all').click();r=stable('source')
    assert all(q[k]==r[k] for k in ('time','screen','rev','instance','setters','events'))
    tr=actiontrace(q)
    assert [e['event'] for e in tr['trusted'] if e['target']=='select-all' and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup'],tr
    rangeTraces.append({'kind':'All','before':q,'after':r,'trace':tr})
    for t,id in [(a,'mark-in'),(b,'mark-out')]:
     if (t==0 and id=='mark-in') or (t==4 and id=='mark-out'):continue
     q=stable('source');z=go(t,'source')
     assert z['screen']==round(t*60),(t,z)
     tr=actiontrace(q)
     assert len(tr['setters'])==(0 if q['time']==z['time'] else 1),tr
     assert not any(e['event'] in ('play','pause','loadedmetadata','emptied','ended') for e in tr['events']),tr
     assert [e['event'] for e in tr['trusted'] if e['target']=='jump' and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup'],tr
     rangeTraces.append({'kind':'Go','target':t,'before':q,'after':z,'trace':tr})
     q=z;ids(id).click();z=stable('source')
     assert all(q[k]==z[k] for k in ('time','screen','rev','instance','setters','events')),(q,z)
     tr=actiontrace(q)
     assert [e['event'] for e in tr['trusted'] if e['target']==id and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup'],tr
     assert tr['setters']==tr['events']==[],tr
     rangeTraces.append({'kind':id,'before':q,'after':z,'trace':tr})
    assert pin(folder/'project.json')==mp and api('status')==st and len(posts)==n
    expect(page.get_by_text(range_text(a,b),exact=True)).to_be_visible()
   def save_partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'customFolder':custom.name,'fixturePins':fixtures,'customPins':customPins,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':observations,'controls':controls,'rangeTraces':rangeTraces,'focusControls':focusControls,'initial':initial,'current':api('project')['project']},indent=2))
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+folder.name).click()
   stable('source',0);initial=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   model0=pin(folder/'project.json');select('export-fps','60 fps');assert ids('resolution').count()==0
   render('motion60');render('manual60','export')
   n=len(posts);assert n==3
   for name,a,b,rate,hasMedia in [
    ('all-mixed',0,4,None,True),
    ('exact-gap-boundaries',.5,.75,None,False),
    ('interior-gap',1.25,1.75,None,False),
    ('uniform-across-cut',.25,.9,1,True),
    ('uniform-fast',2,3,2,True),
    ('touching-mixed',2.5,3.5,None,True),
    ('uniform-tail',3,3.75,1,True),
   ]:
    ids('source').click();stable('source');select_range(a,b);record(name,'source',a,b,rate,hasMedia)
    if name=='all-mixed':page.screenshot(path=out/'source-mixed-private.png')
    if name=='exact-gap-boundaries':page.screenshot(path=out/'source-gap-private.png')
    ids('draft').click();stable('draft');record(name,'draft',a,b,rate,hasMedia)
    if name=='all-mixed':
     page.screenshot(path=out/'draft-mixed-private.png')
     q=stable('draft');st=api('status');mp=pin(folder/'project.json')
     tab=focus_via_tab('speed-4');assert focused()=='speed-4'
     page.keyboard.press('Tab');nextFocus=focused();assert nextFocus=='tab-Frame',nextFocus
     page.keyboard.press('Shift+Tab');assert focused()=='speed-4'
     z=stable('draft');assert all(q[k]==z[k] for k in ('kind','rev','instance','time','screen','setters','events'))
     assert api('status')==st and pin(folder/'project.json')==mp and len(posts)==n
     focusControls.append({'name':'focus-across-speed-context','before':q,'after':z,'tabTrail':tab,'next':nextFocus,'back':focused(),'trace':actiontrace(q)})
    if name=='uniform-fast':
     q=stable('draft');st=api('status');mp=pin(folder/'project.json');before=context(2,True)
     tab=focus_via_tab('speed-2');assert focused()=='speed-2';page.keyboard.press('Enter');after=stable('draft')
     assert all(q[k]==after[k] for k in ('kind','rev','instance','time','screen','setters','events')),(q,after)
     assert pin(folder/'project.json')==mp and api('status')==st and len(posts)==n and focused()=='speed-2'
     controls.append({'name':'same-rate-keyboard-noop','before':q,'after':after,'tabTrail':tab,'geometry':before,'trace':actiontrace(q)})
    assert len(posts)==n and pin(folder/'project.json')==model0
    check_pins();save_partial()
   # Deliberate keyboard preset applied to mixed entire range; same unchanged endpoint/semantic edit on both versions.
   assert read()['kind']=='draft';q=stable('draft');ids('select-all').click();record('before-apply-all','draft',0,4,None,True)
   tab=focus_via_tab('speed-1');page.keyboard.press('Enter')
   expected={**initial,'segments':[{**s,'rate':1} for s in initial['segments']]}
   until(lambda:len(posts)==n+1 and api('project')['project']==expected,'explicit speed project write')
   assert posts[n]['path']=='/api/project' and posts[n]['project']==expected
   expect(ids('save')).to_be_disabled();stable('source');record('after-apply-all','source',0,4,1,True)
   controls.append({'name':'explicit-speed','tabTrail':tab,'model':expected,'trace':actiontrace(q)})
   render('motion60-applied');render('manual60-applied','export')
   q=stable('draft');n=len(posts);ids('undo').click()
   until(lambda:len(posts)==n+1 and api('project')['project']==initial,'undo speed project write')
   assert posts[n]['path']=='/api/project' and posts[n]['project']==initial
   expect(ids('save')).to_be_disabled();stable('source');record('after-undo-all','source',0,4,None,True)
   controls.append({'name':'undo-speed','trace':actiontrace(q),'model':api('project')['project']})
   render('motion60-restored');render('manual60-restored','export')
   check_pins();assert api('project')['project']==initial
   endModel=pin(folder/'project.json');assert len(posts)==9
   # Separate valid project with off-preset speeds: actual Source UI, no render/auto-write.
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+custom.name).click()
   stable('source',0);cmodel=pin(custom/'project.json');assert api('project')['project']['segments']==customSpec['segments'];n=len(posts);assert n==10
   for nm,a,b,rate in [('custom-1.25',.25,.75,1.25),('custom-small',2,2.75,.125),('custom-long',3,3.75,15.999999999999998)]:
    # source-only custom fixture, intentionally no claim about non-preset rendering.
    select_range(a,b);record(nm,'source',a,b,rate,True)
    if nm=='custom-1.25':page.screenshot(path=out/'custom-private.png')
    assert pin(custom/'screen.mov')==customPins['screen.mov'] and pin(custom/'project.json')==cmodel and len(posts)==10
   expectedPosts=['/api/open','/api/preview','/api/export','/api/project','/api/preview','/api/export','/api/project','/api/preview','/api/export','/api/open']
   assert [p['path'] for p in posts]==expectedPosts and len(observations)==20 and len(controls)==3 and len(focusControls)==1 and len(rangeTraces)>0,(posts,len(observations),len(controls),len(focusControls))
   until(lambda:len(statuses)==10 and all(s==200 for _,s in statuses),'10 deliberate real HTTP200')
   check_pins();assert pin(folder/'project.json')==endModel and all(x['auth'] for x in media)
   results[case]={'folder':folder.name,'customFolder':custom.name,'fixturePins':fixtures,'customPins':customPins,'customEndModelPin':cmodel,'initialModelPin':model0,'projectEnd':endModel,'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':observations,'controls':controls,'rangeTraces':rangeTraces,'focusControls':focusControls,'initial':initial,'final':initial,'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS actual range speed state',case,len(observations),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
