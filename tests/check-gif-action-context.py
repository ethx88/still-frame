"""Real Web/Linux NSH .9 editor GIF action scope regression on synthetic source only."""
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
 p={'title':'GIF export context QA','screen':'screen.mov','duration':4,'sourceSize':{'width':W,'height':H},'segments':[dict(start=0,end=1,rate=1),dict(start=2,end=4,rate=1)],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--expect-old-generic',action='store_true')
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
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1000,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];statuses=[];outputs={};saved={};cases=[];media=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'codec':b.get('codec'),'quality':b.get('quality'),'keys':sorted(b),'width':b.get('width'),'height':b.get('height'),'requestId':b.get('requestId'),'slot':b.get('exportSlot'),'project':b.get('project') if u.path=='/api/project' else None})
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
   def render(name,kind='preview',profile='motion60',fmt='mp4',keyboard=False):
    n=len(posts);old=api('status')[kind]
    if kind=='preview':
     if profile=='motion60':ids('tab-Motion').click();ids('render-motion-draft').click()
     else:ids('render-preview').click()
    else:
     target='export-'+fmt
     if keyboard:
      trail=focus_via_tab(target);assert focused()==target and trail[-2]=='export-mp4',trail
      keyboardTrails.append(trail);page.keyboard.press('Enter')
     else:ids(target).click()
    def done():
     j=api('status')[kind]
     if len(posts)<=n or j==old:return None
     b=posts[n]
     if kind=='preview' and profile=='motion60' and j.get('attempt')!=b['requestId']:return None
     if kind=='export' and (j.get('requestId')!=b['requestId'] or j.get('requestSlot')!=b['slot']):return None
     if j['state']=='error':raise RuntimeError((name,j.get('message')))
     return j if j['state']=='done' else None
    j=until(done,('actual accepted',name),120);src=folder/('preview-'+j['rev']+'.mp4') if kind=='preview' else Path(j['path']);assert src.parent==folder and src.is_file()
    dst=out/(name+('.gif' if kind=='export' and fmt=='gif' else '.mp4'));shutil.copyfile(src,dst);outputs[name]={'name':dst.name,'sha':h(dst),'size':dst.stat().st_size}
    if kind=='export':assert src.name not in saved;saved[src.name]=pin(src)
    else:stable('draft',rev=j['rev'])
    expect(ids('export-mp4')).to_be_enabled(timeout=30000)
    return j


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
   observations=[];actions=[];keyboardTrails=[]
   def context(name,expectedHint,expectedReceipt,kind):
    q=stable(kind);st=api('status');mp=pin(folder/'project.json');n=len(posts)
    dom=ids('export-gif').evaluate("""n=>{const r=e=>{let a=e.getBoundingClientRect();return [a.left,a.top,a.right,a.bottom,a.width,a.height]};
      const g=e=>({rect:r(e),text:e.innerText||'',scroll:[e.scrollWidth,e.scrollHeight],client:[e.clientWidth,e.clientHeight],label:e.getAttribute('aria-label'),role:e.getAttribute('role'),disabled:e.getAttribute('aria-disabled'),tab:e.getAttribute('tabindex')});
      let a=document.querySelector('[data-testid="export-mp4"]'),row=n.parentElement,footer=document.querySelector('[data-testid="status"]').parentElement;
      function label(e){let child=e.firstElementChild;if(!child)return null;let text=document.createRange();text.selectNodeContents(child);let z=text.getBoundingClientRect();return {child:g(child),range:[z.left,z.top,z.right,z.bottom,z.width,z.height]};}
      return {gif:g(n),mp4:g(a),gifLabel:label(n),mp4Label:label(a),row:g(row),footer:R(footer),footerHint:footer.innerText.includes('GIF: 15 fps · silent'),copyCount:Array.from(footer.querySelectorAll('[role="button"],button')).filter(e=>(e.getAttribute('aria-label')||e.innerText)==='Copy path').length,focus:document.activeElement?.closest('[data-testid]')?.getAttribute('data-testid')??null};
      function R(e){return {rect:r(e),scroll:[e.scrollWidth,e.scrollHeight],client:[e.clientWidth,e.clientHeight]}}}""")
    assert dom['footerHint']==expectedHint and dom['copyCount']==int(expectedReceipt),(name,dom)
    text='GIF' if args.expect_old_generic else 'GIF · 15 fps · silent'
    label='GIF' if args.expect_old_generic else 'Export GIF at 15 fps without audio'
    assert dom['gif']['text']==text and dom['gif']['label']==label and dom['gif']['role']=='button',dom
    assert dom['mp4']['text']=='Export MP4' and dom['mp4']['label']=='Export MP4' and dom['mp4']['role']=='button',dom
    assert ids('export-gif').is_enabled() and ids('export-mp4').is_enabled()
    cdp=page.context.new_cdp_session(page);nodes=cdp.send('Accessibility.getFullAXTree')['nodes'];cdp.detach()
    def ax(name):
     ns=[x for x in nodes if not x.get('ignored') and x.get('role',{}).get('value')=='button' and x.get('name',{}).get('value')==name]
     assert len(ns)==1,(name,ns)
     return {'name':name,'role':'button','properties':{p['name']:p['value'].get('value') for p in ns[0].get('properties',[]) if p['name'] in ('disabled','focusable','focused','selected','pressed')}}
    dom['gifAX']=ax(label);dom['mp4AX']=ax('Export MP4')
    assert dom['gifAX']['properties'].get('focusable')==True and dom['mp4AX']['properties'].get('focusable')==True
    r=dom['row']['rect'];a=dom['mp4']['rect'];b=dom['gif']['rect']
    assert a[2]<=b[0] and all(r[0]<=g[0]<g[2]<=r[2] and r[1]<=g[1]<g[3]<=r[3] for g in (a,b)),dom
    assert a[4]>=90 and a[5]>=31 and b[4]>=36 and b[5]>=31,dom
    assert all(v['scroll'][i]<=v['client'][i]+1 for v in (dom['gif'],dom['mp4'],dom['row']) for i in (0,1)),dom
    # An action parent can fit while a one-line child elides its own text.
    # Check the actual direct Text child and full DOM text Range extents.
    for k,expected in [('gif',text),('mp4','Export MP4')]:
     z=dom[k+'Label'];assert z and z['child']['text']==expected,z
     assert all(z['child']['scroll'][i]<=z['child']['client'][i]+1 for i in (0,1)),z
     x,y,rr,bb,w,h=z['range'];assert w>0 and h>0,z
     for rect in (z['child']['rect'],dom[k]['rect']):
      assert rect[0]-1<=x<rr<=rect[2]+1 and rect[1]-1<=y<bb<=rect[3]+1,(k,z,rect)
    dom['prefs']={k:ids(k).inner_text() for k in ('export-fps','export-codec','export-quality')}
    after=stable(kind);assert all(q[k]==after[k] for k in ('kind','rev','instance','time','screen','setters','events'))
    assert api('status')==st and pin(folder/'project.json')==mp and len(posts)==n
    observations.append({'name':name,'media':after,'geometry':dom,'model':mp,'posts':n,'statusSHA':htext(json.dumps(st,sort_keys=True))})
    save_partial()
    print('CONTEXT',case,name,'footer hint',expectedHint,'receipt',expectedReceipt,text,dom['prefs'],flush=True)
    return dom
   def save_partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'fixturePins':fixtures,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':observations,'actions':actions,'keyboardTrails':keyboardTrails,'initial':initial,'current':api('project')['project']},indent=2))
   def no_side_effect(before,st,mp,postsBefore,kind,desc):
    after=stable(kind)
    assert all(before[k]==after[k] for k in ('kind','rev','instance','time','screen','setters','events')),(desc,before,after)
    assert api('status')==st and pin(folder/'project.json')==mp and len(posts)==postsBefore
    check_pins()
   def set_prefs(vals,kind):
    q=stable(kind);st=api('status');mp=pin(folder/'project.json');n=len(posts);statusText=ids('status').inner_text()
    for id,v in vals:select(id,v)
    no_side_effect(q,st,mp,n,kind,'preferences')
    assert ids('status').inner_text()==statusText
    actions.append({'name':'set-preferences','values':vals,'before':q,'after':stable(kind),'trace':actiontrace(q)})
   def export(name,fmt,keyboard=False):
    before=stable('draft');mp=pin(folder/'project.json');n=len(posts)
    j=render(name,'export',fmt=fmt,keyboard=keyboard);after=stable('draft')
    assert all(before[k]==after[k] for k in ('kind','rev','instance','time','screen','setters','events')),(name,before,after)
    assert len(posts)==n+1 and posts[n]['path']=='/api/export' and pin(folder/'project.json')==mp
    tr=actiontrace(before)
    if keyboard:
     assert any(e['event']=='keydown' and e['target']=='export-'+fmt and e['key']=='Enter' for e in tr['trusted']),tr
    else:assert [e['event'] for e in tr['trusted'] if e['target']=='export-'+fmt and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup'],tr
    assert tr['setters']==tr['events']==[],tr
    check_pins()
    actions.append({'name':name,'format':fmt,'keyboard':keyboard,'before':before,'after':after,'trace':tr,'job':{k:j.get(k) for k in ('state','requestId','requestSlot')}})
    return posts[n]
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+folder.name).click()
   stable('source',0);initial=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   model0=pin(folder/'project.json');assert ids('resolution').count()==0
   context('initial-source',True,False,'source')
   set_prefs([('export-fps','60 fps')],'source');context('source-mp4-60',True,False,'source')
   render('motion60');context('draft-ready',True,False,'draft')
   p=export('mp4-h264-60','mp4');assert (p['kind'],p['fps'],p['codec'],p['quality'],p['width'],p['height'])==('mp4',60,None,None,None,None),p
   context('saved-h264',False,True,'draft');page.screenshot(path=out/'saved-h264-private.png')
   p=export('gif-1','gif');assert (p['kind'],p['fps'],p['codec'],p['quality'],p['width'],p['height'])==('gif',15,None,None,None,None) and not {'codec','quality','width','height'}&set(p['keys']),p
   context('saved-gif-1',False,True,'draft')
   set_prefs([('export-fps','30 fps'),('export-codec','HEVC'),('export-quality','High')],'draft')
   context('alternate-mp4-prefs',False,True,'draft');page.screenshot(path=out/'alternate-prefs-private.png')
   p2=export('gif-2','gif',keyboard=True)
   assert {k:v for k,v in p.items() if k not in ('requestId','slot')}=={k:v for k,v in p2.items() if k not in ('requestId','slot')},(p,p2)
   assert (out/'gif-1.gif').read_bytes()==(out/'gif-2.gif').read_bytes()
   context('saved-gif-2',False,True,'draft')
   q=export('mp4-hevc-30','mp4');assert (q['kind'],q['fps'],q['codec'],q['quality'],q['width'],q['height'])==('mp4',30,'hevc','high',None,None),q
   context('saved-hevc',False,True,'draft');page.screenshot(path=out/'saved-hevc-private.png')
   ids('source').click();stable('source');context('source-after-saves',False,True,'source')
   assert len(observations)==9 and len(actions)==6 and len(outputs)==5 and len(keyboardTrails)==1
   expectedPosts=['/api/open','/api/preview','/api/export','/api/export','/api/export','/api/export']
   assert [p['path'] for p in posts]==expectedPosts,posts
   until(lambda:len(statuses)==6 and all(s==200 for _,s in statuses),'6 deliberate real authenticated HTTP200')
   assert api('project')['project']==initial and pin(folder/'project.json')==model0
   check_pins();assert all(x['auth'] for x in media)
   save_partial()
   results[case]={'folder':folder.name,'fixturePins':fixtures,'initialModelPin':model0,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':observations,'actions':actions,'keyboardTrails':keyboardTrails,'initial':initial,'final':api('project')['project'],'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS editor GIF action scope',case,len(observations),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
