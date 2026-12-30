"""Real authenticated Web/Linux caption navigation confirmation regression.
Run with official NSH .9, Chromium, FFmpeg and Playwright:
  python3 -B tests/check-caption-navigation-web.py --chrome /path/to/chromium
Use --expect-old-loss only to diagnose the exact old navigation UX, not a seek defect.
Use --work to retain synthetic fixtures, actual web proof, media and diagnostic images.
No native, AT, capture or measured performance claim.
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
 p={'title':'Caption navigation QA','screen':'screen.mov','duration':4,'sourceSize':{'width':W,'height':H},'segments':[dict(start=0,end=1,rate=1),dict(start=2,end=4,rate=1)],
    'captions':[dict(start=.25,end=.75,text='ALPHA CAPTION'),dict(start=2.5,end=3.25,text='BETA CAPTION')],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')

ap.add_argument('--expect-old-loss',action='store_true')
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
   page=browser.new_page(viewport={'width':1280,'height':780} if case=='wide' else {'width':1024,'height':660});page.set_default_timeout(30000);page.add_init_script(OBS);ids=page.get_by_test_id
   posts=[];gets=[];statuses=[];outputs={};saved={};cases=[];media=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='GET' and u.path.startswith('/api/'):gets.append(u.path)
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

   r=[];editControls=[];modalDiagnostics=[];playingControls=[];leaveControls=[]
   inp=ids('caption-input').locator('textarea')
   names=('ALPHA CAPTION','BETA CAPTION')
   ranges=('Source range: 00:00.25 – 00:00.75','Source range: 00:02.50 – 00:03.25')
   title='Discard unapplied caption changes?'
   def fill(text):
    inp.click();inp.press('Control+A')
    if text:inp.press_sequentially(text,delay=10)
    else:inp.press('Backspace')
    assert inp.input_value()==text and inp.evaluate('(n)=>document.activeElement===n')
   def snap():
    state=read()
    count=next((label for label in ('1 / 2','2 / 2','New cue','1 / 1') if page.get_by_text(label,exact=True).count()),None)
    return {'media':state,'value':inp.input_value(),'selection':count,
      'range':page.get_by_text('Source range:',exact=False).inner_text(),
      'warning':('not applied' in ids('status').inner_text().lower() or 'clearing text' in ids('status').inner_text().lower()),
      'visibleDialogCount':page.locator('[role=alertdialog]').count(),
      'statusSHA':htext(ids('status').inner_text()),'copyCount':page.get_by_text('Copy path',exact=True).count(),
      'focus':focused()}
   def lane(t):
    rect=ids('captions').bounding_box()
    assert rect and rect['width']>100
    x=rect['width']*t/4
    ids('captions').click(position={'x':x,'y':12})
    return {'width':rect['width'],'x':x,'targetSource':t}
   def click_named(id):
    ids(id).click()
   def keyboard_named(id):
    inp.click();trail=[focused()]
    for _ in range(40):
     if focused()==id:break
     page.keyboard.press('Shift+Tab');trail.append(focused())
    assert focused()==id,trail
    page.keyboard.press('Enter')
    return trail
   def select_first(kind):
    ids('tab-Text').click();ids('next-caption').click();stable(kind,.25)
    expect(inp).to_have_value(names[0]);expect(page.get_by_text('1 / 2',exact=True)).to_be_visible()
   def state_for(kind,nextIndex,prev,expected_target=None):
    if nextIndex is None:
     q=stable(kind)
    else:
     q=stable(kind)
     if nextIndex==0:assert 15<=q['screen']<45,(nextIndex,q)
     else:assert 150<=q['screen']<195,(nextIndex,q)
    after=snap()
    expectedSelection=('1 / 2' if nextIndex==0 else '2 / 2' if nextIndex==1 else 'New cue')
    assert after['selection']==expectedSelection,(after,expectedSelection)
    if nextIndex is not None:assert after['range']==ranges[nextIndex],after
    else:assert after['range']==prev['range'],after
    if expected_target is not None:assert q['screen']==expected_target,(q,expected_target)
    return after
   def save_partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'fixturePins':fixtures,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':r,'editControls':editControls,'modalDiagnostics':modalDiagnostics,'playingControls':playingControls,'leaveControls':leaveControls,'apiGets':gets,'initial':initial,'current':api('project')['project']},indent=2))
   def nav(name,kind,action,nextIndex,typedText,*,preserve=False,target=None):
    fill(typedText);q=stable(kind);before=snap();st=api('status');p0=pin(folder/'project.json');n=len(posts)
    assert before['visibleDialogCount']==0
    if name=='source-next-pending':page.screenshot(path=out/'source-pending-private.png')
    actionMeta=action()
    targetDirty=name in ('source-next-pending','source-prev-key-pending','source-different-lane-blank','source-new-pending','source-first-from-new','source-selected-to-empty','draft-next-pending','draft-different-lane-pending')
    modalSteps=[]
    if targetDirty and not args.expect_old_loss:
     dialog=page.get_by_role('alertdialog',name=title,exact=True)
     def unchanged(label,opened):
      current=snap();tr=actiontrace(q)
      modalSteps.append({'step':label,'snapshot':current,'trace':tr,'projectsGET':gets.count('/api/projects')});modalDiagnostics.append({'name':name,**modalSteps[-1]});save_partial()
      for k in ('value','selection','range','warning','statusSHA','copyCount'):assert current[k]==before[k],(name,label,k,before,current)
      for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'):assert current['media'][k]==before['media'][k],(name,label,k,before,current)
      assert current['visibleDialogCount']==int(opened),(name,label,current)
      assert not tr['setters'] and not tr['events'],(name,label,tr)
      assert len(posts)==n and api('status')==st and pin(folder/'project.json')==p0;check_pins()
     expect(dialog).to_be_visible();unchanged('opened',True)
     if name=='source-next-pending':
      page.screenshot(path=out/'source-confirm-private.png')
      ng=gets.count('/api/projects')
      page.keyboard.press('Control+o');page.wait_for_timeout(350)
      trace={'name':name,'step':'competing-project-shortcut','projectsGETBefore':ng,'projectsGETAfter':gets.count('/api/projects'),
        'allDialogs':page.locator('[role=alertdialog]').all_inner_texts(),'snapshot':snap(),'trusted':actiontrace(q)['trusted']}
      modalDiagnostics.append(trace);save_partial()
      assert any(e['event']=='keydown' and e['key'].lower()=='o' and e['ctrl'] for e in trace['trusted']),trace
      assert trace['projectsGETAfter']==ng and len(trace['allDialogs'])==1,(name,trace)
      unchanged('after-competing-shortcut',True)
     if name=='source-prev-key-pending':page.keyboard.press('Escape')
     elif name=='source-different-lane-blank':page.locator('.nsh-dialog-backdrop').click(position={'x':4,'y':4})
     else:dialog.get_by_role('button',name='Stay',exact=True).click()
     expect(dialog).not_to_be_visible();unchanged('cancelled',False)
     if name=='source-next-pending':page.screenshot(path=out/'source-stay-private.png')
     repeat=action();expect(dialog).to_be_visible();unchanged('fresh-open',True)
     if name=='draft-next-pending':page.screenshot(path=out/'draft-confirm-private.png')
     dialog.get_by_role('button',name='Discard and switch',exact=True).click()
     expect(dialog).not_to_be_visible()
     expect(inp).to_have_value(names[nextIndex] if nextIndex is not None else '')
     expect(page.get_by_text('1 / 2' if nextIndex==0 else '2 / 2' if nextIndex==1 else 'New cue',exact=True)).to_be_visible()
    after=state_for(kind,nextIndex,before,target)
    exp=typedText if preserve else names[nextIndex] if nextIndex is not None else ''
    assert after['value']==exp,(name,before,after,exp)
    assert after['visibleDialogCount']==0 and not page.get_by_text(title,exact=True).count(),after
    tr=actiontrace(q)
    if isinstance(actionMeta,dict):
     if targetDirty and not args.expect_old_loss:
      assert [e['event'] for e in tr['trusted'] if e['target']=='captions' and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup']*2,tr
     else:assert any(e['event']=='click' and e['target']=='captions' for e in tr['trusted']),tr
     if nextIndex is None:assert kind=='source' and 1<=after['media']['time']<2 and 60<=after['media']['screen']<120,after
    elif isinstance(actionMeta,list):
     assert sum(e['event']=='keydown' and e['target']=='prev-caption' and e['key']=='Enter' for e in tr['trusted'])==(2 if targetDirty and not args.expect_old_loss else 1),tr
    else:
     targetId='new-caption' if name=='source-new-pending' else 'next-caption'
     if targetId=='new-caption':
      # The conditional New button disappears on NSH's trusted pointerup onPress,
      # before the browser may deliver a DOM click to the detached target.
      assert [e['event'] for e in tr['trusted'] if e['target']==targetId and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup']*(2 if targetDirty and not args.expect_old_loss else 1),tr
      assert not tr['setters'] and not tr['events'] and after['media']['time']==q['time'] and after['media']['screen']==q['screen'],tr
     elif targetDirty and not args.expect_old_loss:
      assert [e['event'] for e in tr['trusted'] if e['target']==targetId and e['event'] in ('pointerdown','pointerup')]==['pointerdown','pointerup']*2,tr
     else:assert any(e['event']=='click' and e['target']==targetId for e in tr['trusted']),tr
    assert len(posts)==n and api('status')==st and pin(folder/'project.json')==p0
    assert all(before['media'][k]==after['media'][k] for k in ('kind','rev','instance','dimensions'))
    assert not any(e['event'] in ('play','pause','loadedmetadata','emptied','ended') for e in tr['events']),tr
    assert all(e['media']==q['instance'] for e in tr['events'])
    if target is not None and target!=q['screen']:assert len(tr['setters'])==1 and [e['event'] for e in tr['events']].count('seeked')==1,tr
    check_pins()
    r.append({'name':name,'kind':kind,'before':before,'after':after,'action':actionMeta,'expectedText':exp,'preserve':preserve,'modalSteps':modalSteps,**tr});save_partial()
    if name=='source-next-pending':page.screenshot(path=out/'source-after-private.png')
    print('CASE',case,name,'draft',repr(before['value']),'→',repr(after['value']),'selection',before['selection'],after['selection'],'media',q['screen'],after['media']['screen'],flush=True)
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+folder.name).click()
   stable('source',0);initial=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   model0=pin(folder/'project.json');select('export-fps','60 fps');assert ids('resolution').count()==0
   render('motion60');render('manual60','export')
   ids('source').click();stable('source');select_first('source')
   nav('source-next-pending','source',lambda:click_named('next-caption'),1,'Edited alpha unsaved',target=150)
   nav('source-prev-key-pending','source',lambda:keyboard_named('prev-caption'),0,'Edited beta unsaved',target=15)
   nav('source-different-lane-blank','source',lambda:lane(2.75),1,'')
   nav('source-new-pending','source',lambda:click_named('new-caption'),None,'Edited beta before new')
   nav('source-first-from-new','source',lambda:click_named('next-caption'),0,'New unsaved cue',target=15)
   nav('source-selected-to-empty','source',lambda:lane(1.5),None,'Unsaved alpha to gap')
   nav('source-new-same-empty','source',lambda:lane(1.75),None,'New cue stays',preserve=True)
   nav('source-first-clean','source',lambda:click_named('next-caption'),0,'',target=15)
   nav('source-same-cue','source',lambda:lane(.5),0,'Alpha ready to apply',preserve=True)
   before=api('project')['project'];n=len(posts);q=read();ids('save-caption').click()
   until(lambda:len(posts)==n+1 and api('project')['project']['captions'][0]['text']=='Alpha ready to apply','explicit update')
   expect(ids('save')).to_be_disabled();assert posts[n]['path']=='/api/project'
   updated=api('project')['project'];expected={**before,'captions':[{**before['captions'][0],'text':'Alpha ready to apply'},before['captions'][1]]};assert updated==expected and posts[n]['project']==expected
   editControls.append({'name':'explicit-update','before':before,'after':updated,'trace':actiontrace(q)})
   q=read();ids('undo').click();until(lambda:len(posts)==n+2 and api('project')['project']==initial,'undo update')
   expect(ids('save')).to_be_disabled();assert posts[n+1]['path']=='/api/project' and posts[n+1]['project']==initial
   editControls.append({'name':'undo-update','after':api('project')['project'],'trace':actiontrace(q)})
   stable('source');select_first('source')
   nav('source-whitespace-equivalent','source',lambda:click_named('next-caption'),1,'  ALPHA CAPTION  ',target=150)
   fill('Beta pending intentional deletion');before=api('project')['project'];n=len(posts);q=read();ids('remove-caption').click()
   until(lambda:len(posts)==n+1 and len(api('project')['project']['captions'])==1,'explicit delete')
   expect(ids('save')).to_be_disabled();assert posts[n]['path']=='/api/project'
   updated=api('project')['project'];expected={**before,'captions':[before['captions'][0]]};assert updated==expected and posts[n]['project']==expected
   editControls.append({'name':'explicit-delete','before':before,'after':updated,'trace':actiontrace(q)})
   q=read();ids('undo').click();until(lambda:len(posts)==n+2 and api('project')['project']==initial,'undo delete')
   expect(ids('save')).to_be_disabled();assert posts[n+1]['path']=='/api/project' and posts[n+1]['project']==initial
   editControls.append({'name':'undo-delete','after':api('project')['project'],'trace':actiontrace(q)})
   stable('source');render('motion60-restored');render('manual60-restored','export')
   select_first('draft')
   nav('draft-next-pending','draft',lambda:click_named('next-caption'),1,'Draft alpha unsaved',target=150)
   nav('draft-different-lane-pending','draft',lambda:lane(.5),0,'Draft beta unsaved')
   nav('draft-same-cue','draft',lambda:lane(.625),0,'Draft alpha stays',preserve=True)
   if not args.expect_old_loss:
    # Separate real playing control; a Stay while playback is advancing
    # must not itself pause, seek or replace the current Draft.
    before=snap();st=api('status');p0=pin(folder/'project.json');n=len(posts)
    ids('play').click()
    until(lambda:x if (x:=read()) and not x['paused'] and x['time']>before['media']['time']+.06 else None,'playing before prompt')
    q=read();ids('next-caption').click()
    dialog=page.get_by_role('alertdialog',name=title,exact=True);expect(dialog).to_be_visible()
    page.wait_for_timeout(100);opened=read();assert not opened['paused'] and opened['time']>q['time'],(q,opened)
    dialog.get_by_role('button',name='Stay',exact=True).click();expect(dialog).not_to_be_visible()
    page.wait_for_timeout(100);after=read();tr=actiontrace(q)
    assert not after['paused'] and after['time']>opened['time'] and not tr['setters'] and not tr['events'],(q,opened,after,tr)
    assert all(q[k]==opened[k]==after[k] for k in ('kind','rev','instance','dimensions'))
    assert inp.input_value()==before['value'] and snap()['selection']==before['selection'] and snap()['range']==before['range']
    assert len(posts)==n and api('status')==st and pin(folder/'project.json')==p0;check_pins()
    playingControls.append({'before':q,'open':opened,'after':after,'trace':tr});save_partial()
    ids('play').click();stable('draft')
    # A fresh ordinary Projects shortcut after the navigation Stay must
    # not be blocked by an orphan owner. Its existing leave dialog is
    # intentionally separate and its normal work() may clear the local
    # receipt display, never the previously saved output file.
    beforeLeave=snap();st=api('status');p0=pin(folder/'project.json');q=read();ng=gets.count('/api/projects');n=len(posts)
    page.keyboard.press('Control+o')
    leave=page.get_by_role('alertdialog',name=title,exact=True)
    expect(leave.get_by_role('button',name='Discard and continue',exact=True)).to_be_visible()
    middle=snap();assert gets.count('/api/projects')==ng+1 and middle['visibleDialogCount']==1,middle
    leave.get_by_role('button',name='Stay',exact=True).click();expect(leave).not_to_be_visible()
    stable('draft');endLeave=snap();tr=actiontrace(q)
    assert any(e['event']=='keydown' and e['key'].lower()=='o' and e['ctrl'] for e in tr['trusted']),tr
    for k in ('value','selection','range'):assert beforeLeave[k]==middle[k]==endLeave[k],(k,beforeLeave,middle,endLeave)
    for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'):
     assert beforeLeave['media'][k]==middle['media'][k]==endLeave['media'][k],(k,beforeLeave,middle,endLeave)
    assert not tr['setters'] and not tr['events'] and len(posts)==n and api('status')==st and pin(folder/'project.json')==p0
    assert gets.count('/api/projects')==ng+1 and endLeave['visibleDialogCount']==0
    check_pins();leaveControls.append({'before':beforeLeave,'open':middle,'after':endLeave,'projectsGETBefore':ng,'projectsGETAfter':ng+1,'trace':tr});save_partial()
   fill(names[0]);page.screenshot(path=out/'caption-private.png')
   assert api('project')['project']==initial and len(r)==13 and len(editControls)==4 and len(playingControls)==len(leaveControls)==(0 if args.expect_old_loss else 1)
   expected=['/api/open','/api/preview','/api/export','/api/project','/api/project','/api/project','/api/project','/api/preview','/api/export']
   assert [p['path'] for p in posts]==expected,posts
   until(lambda:len(statuses)==9 and all(s==200 for _,s in statuses),'9 deliberate real HTTP200')
   check_pins();assert all(x['auth'] for x in media)
   results[case]={'folder':folder.name,'fixturePins':fixtures,'initialModelPin':model0,'projectEnd':pin(folder/'project.json'),'savedPins':saved,'outputs':outputs,'posts':posts,'statuses':statuses,'media':media,'observations':r,'editControls':editControls,'modalDiagnostics':modalDiagnostics,'playingControls':playingControls,'leaveControls':leaveControls,'apiGets':gets,'initial':initial,'final':api('project')['project'],'projectExact':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},indent=2));print('PASS old loss diagnostic' if args.expect_old_loss else 'PASS current cue guard',case,len(r),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
