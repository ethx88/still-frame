"""Real Web/Linux New recording local SRT-draft consent regression, synthetic only."""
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
 p={'title':'New recording SRT QA','screen':'screen.mov','duration':4,'sourceSize':{'width':W,'height':H},'segments':[dict(start=0,end=1,rate=1),dict(start=2,end=4,rate=1)],
    'captions':[dict(start=2.2,end=2.8,text='Saved cue')],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')

ap.add_argument('--expect-old-no-srt-guard',action='store_true')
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
for(const name of ['pointerdown','pointerup','pointermove','click','keydown','keyup'])document.addEventListener(name,e=>{if(e.isTrusted){let v={event:name,key:e.key??null,target:e.target?.closest('[data-testid]')?.getAttribute('data-testid')??null,targetButton:e.target?.closest('button,[role=button]')?.getAttribute('aria-label')??e.target?.closest('button,[role=button]')?.textContent??null,repeat:e.repeat??null,shift:e.shiftKey??null,alt:e.altKey??null,ctrl:e.ctrlKey??null,meta:e.metaKey??null};keys.push(v);queueMicrotask(()=>v.prevented=e.defaultPrevented)}},true);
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
   posts=[];gets=[];statuses=[];unexpected=[];hold={"enabled":False,"route":None};outputs={};saved={};cases=[];media=[];allPins={};allModels={};srtFiles={};dialogs=[];steps=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    approved={'/api/open','/api/preview','/api/export','/api/project-title'}
    if (req.method=='POST' and u.path not in approved) or (u.path.startswith('/api/') and u.path.split('/')[2] in ('sources','start','stop','capture')):
     unexpected.append({'method':req.method,'path':u.path})
     (out/'unexpected-blocked.json').write_text(json.dumps(unexpected,indent=2))
     return hop.abort()
    if req.method=='GET' and u.path.startswith('/api/'):gets.append(u.path)
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot'),'project':b.get('project') if u.path=='/api/project' else None,'srt':b.get('srt') if u.path=='/api/captions/import' else None,'body':b})
    if hold['enabled'] and req.method=='POST' and u.path=='/api/project-title':
     assert hold['route'] is None;hold['route']=hop;hold['enabled']=False;return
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

   cue='Saved cue'
   textSRT="1\n00:00:02,200 --> 00:00:02,800\nUnimported synthetic SRT"
   new=page.get_by_role('button',name='New recording',exact=True)
   inp=ids('caption-input').locator('textarea');sinp=ids('srt-input').locator('textarea')
   title=ids('project-title').locator('input');dialogs=[];steps=[]
   def partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'fixtures':fixtures,'posts':posts,'statuses':statuses,'gets':gets,'unexpectedBlocked':unexpected,'outputs':outputs,'saved':saved,'dialogs':dialogs,'steps':steps,'mediaRequests':media},ensure_ascii=False,indent=2))
   def check_archives():
    check_pins();assert all(pin(folder/n)==v for n,v in saved.items())
   def fill_srt(value):
    if not sinp.count():ids('paste-srt').click()
    sinp.fill(value);expect(sinp).to_have_value(value)
   def select_cue(kind):
    ids('tab-Text').click();ids('next-caption').click();q=stable(kind);expect(inp).to_have_value(cue);return q
   def snapshot():
    q=read();return {'media':q,'caption':inp.input_value() if inp.count() else None,'srt':sinp.input_value() if sinp.count() else None,'title':title.input_value(),
       'range':page.get_by_text('Source range:',exact=False).inner_text(),'selected':ids('remove-caption').count()==1,
       'statusText':ids('status').inner_text(),'dialogs':page.locator('[role=alertdialog]').count(),'postCount':len(posts),'getCount':len(gets),'modelPin':pin(folder/'project.json'),'project':api('project')['project']}
   def retained(before,label,modal,allow_model=None):
    q0=before['media'];now=snapshot();tr=actiontrace(q0)
    assert now['dialogs']==int(modal)
    assert all(now[k]==before[k] for k in ('caption','srt','title','range','selected','postCount','getCount','modelPin','project'))
    assert all(now['media'][k]==q0[k] for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'))
    assert tr['setters']==tr['events']==[]
    check_archives();steps.append({'label':label,'before':before,'after':now,'trace':tr});partial()
   def modal(cueEdit,srtEdit,label):
    name="Discard unapplied caption changes?" if cueEdit else "Discard unimported SRT text?"
    msg=("Stay to finish editing in Text. Continuing leaves saved captions unchanged."+(" It also discards the unimported SRT text." if srtEdit and not args.expect_old_no_srt_guard else "")) if cueEdit else "Stay to review and import the SRT in Text. Continuing discards this text and leaves saved captions unchanged."
    d=page.get_by_role('alertdialog',name=name,exact=True);expect(d).to_be_visible()
    assert page.locator('[role=alertdialog]').count()==1
    assert d.locator('p').inner_text()==msg,(label,d.inner_text(),msg)
    expect(d.get_by_role('button',name='Stay',exact=True)).to_be_enabled()
    expect(d.get_by_role('button',name='Discard and continue',exact=True)).to_be_enabled()
    geo=d.evaluate("""e=>{const rect=n=>{const r=n.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,r.width,r.height]},p=e.querySelector('p'),r=document.createRange();r.selectNodeContents(p);return {box:rect(e),header:rect(e.querySelector('h3')),p:rect(p),textRects:[...r.getClientRects()].map(x=>[x.left,x.top,x.right,x.bottom]),buttons:[...e.querySelectorAll('button')].map(b=>({text:b.textContent,rect:rect(b)})),focus:document.activeElement?.textContent,viewport:[innerWidth,innerHeight],ariaModal:e.getAttribute('aria-modal'),description:document.getElementById(e.getAttribute('aria-describedby'))?.textContent}}""")
    assert geo['focus']=='Stay' and geo['ariaModal']=='true' and geo['description']==msg
    box=geo['box'];para=geo['p'];assert box[0]>=0 and box[1]>=0 and box[2]<=geo['viewport'][0] and box[3]<=geo['viewport'][1]
    assert geo['header'][3]<=para[1] and all(para[3]<=b['rect'][1] for b in geo['buttons']) 
    assert all(para[0]-.5<=x[0] and x[2]<=para[2]+.5 and para[1]-.5<=x[1] and x[3]<=para[3]+.5 for x in geo['textRects'])
    ax=page.context.new_cdp_session(page);tree=ax.send('Accessibility.getFullAXTree');ax.detach()
    an=[n for n in tree['nodes'] if not n.get('ignored') and n.get('role',{}).get('value')=='alertdialog'];assert len(an)==1
    assert an[0].get('name',{}).get('value')==name and an[0].get('description',{}).get('value')==msg
    dialogs.append({'label':label,'name':name,'description':msg,'geom':geo,'AX':an[0]});partial()
    if label in ('srt-only-stay','both-stay'):page.screenshot(path=out/(label+'-private.png'))
    return d
   def trusted_new(trace):
    assert all(any(x['event']==e and x.get('targetButton')=='New recording' for x in trace['trusted'])for e in ('pointerdown','pointerup')),trace
   def leave_without_prompt(before,label):
    expect(ids('load-sources')).to_be_visible();assert page.locator('[role=alertdialog]').count()==0 and not inp.count() and not sinp.count()
    assert len(posts)==before['postCount'] and len(gets)==before['getCount'] and pin(folder/'project.json')==before['modelPin']
    trusted_new(actiontrace(before['media']));assert api('project')['project']==before['project'];check_archives();steps.append({'label':label,'left':True,'noPrompt':True,'before':before,'trace':actiontrace(before['media'])});partial()
   def leave_after_consent(d,before,label):
    d.get_by_role('button',name='Discard and continue',exact=True).click()
    expect(ids('load-sources')).to_be_visible();assert not inp.count() and not sinp.count() and page.locator('[role=alertdialog]').count()==0
    assert len(posts)==before['postCount'] and len(gets)==before['getCount'] and pin(folder/'project.json')==before['modelPin']
    assert api('project')['project']==before['project'];check_archives()
    steps.append({'label':label,'left':True,'explicitDiscard':True,'before':before,'trace':actiontrace(before['media'])});partial()
   def reopen(want):
    n=len(posts);mp=pin(folder/'project.json');ids('projects').click();expect(ids('project-search')).to_be_visible();ids('open-'+folder.name).click()
    q=stable('source',0);assert len(posts)==n+1 and posts[n]['path']=='/api/open' and posts[n]['body']=={'id':folder.name}
    assert pin(folder/'project.json')==mp and api('project')['project']==want
    select_cue('source');fill_srt('');assert inp.input_value()==cue and sinp.input_value()=='';check_archives()
    steps.append({'label':'reopen','media':q,'model':want,'modelPin':mp,'postCount':len(posts)});partial()
   def attempt(label,cueEdit,srtEdit,kind,decisions):
    q=stable(kind);before=snapshot();assert before['dialogs']==0
    if args.expect_old_no_srt_guard and srtEdit and not cueEdit:
     new.click();leave_without_prompt(before,label+'-old-srt-lost');return
    for decision in decisions:
     b=snapshot();new.click();d=modal(cueEdit,srtEdit,label+'-'+decision);retained(b,label+'-before-'+decision,True);trusted_new(actiontrace(b['media']))
     if decision=='stay':
      # Trusted duplicate global Projects shortcut while the owned modal:
      # existing work pending blocks a second transition and request.
      page.keyboard.press('Control+o');assert page.locator('[role=alertdialog]').count()==1
      retained(b,label+'-duplicate-projects-blocked',True)
      d.get_by_role('button',name='Stay',exact=True).click();expect(d).not_to_be_visible();expect(new).to_be_enabled();retained(b,label+'-stay',False)
     elif decision=='escape':
      page.keyboard.press('Escape');expect(d).not_to_be_visible();expect(new).to_be_enabled();retained(b,label+'-escape',False)
     else:leave_after_consent(d,b,label+'-discard');return
   # Exact real opened project and real current media/export receipts.
   ids('projects').click();expect(ids('project-search')).to_be_visible();ids('open-'+folder.name).click()
   stable('source',0);original=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   select('export-fps','60 fps');render('motion-before');render('manual-before','export')
   select_cue('draft');fill_srt(textSRT);assert inp.input_value()==cue and sinp.input_value()==textSRT
   attempt('srt-only',False,True,'draft',('stay','escape','discard'))
   reopen(original)
   inp.fill('Unapplied cue');fill_srt(textSRT)
   attempt('both',True,True,'source',('stay','escape','discard'))
   reopen(original)
   inp.fill('');fill_srt('')
   attempt('cue-only-empty',True,False,'source',('stay','discard'))
   reopen(original)
   inp.fill(' '+cue+' ');fill_srt('   \n ')
   before=snapshot();new.click();leave_without_prompt(before,'whitespace-clean')
   reopen(original)
   # Hold actual real metadata save before dispatch, let late local SRT
   # arrive while pending, then release the unchanged request to the real bridge.
   fill_srt('');before=snapshot();n=len(posts);g=len(gets)
   hold['enabled']=True;title.fill('New recording SRT QA revised');new.click()
   until(lambda:hold['route'] is not None,'held real project-title save');trusted_new(actiontrace(before['media']))
   expect(new).to_be_disabled();expect(page.get_by_text('Preparing recorder…',exact=True)).to_be_visible()
   assert len(posts)==n+1 and posts[-1]['path']=='/api/project-title' and pin(folder/'project.json')==before['modelPin']
   page.keyboard.press('Control+o');assert len(posts)==n+1 and len(gets)==g
   fill_srt(textSRT+' late');assert pin(folder/'project.json')==before['modelPin']
   latest={**original,'title':'New recording SRT QA revised'}
   r=hold['route'];hold['route']=None;r.continue_()
   until(lambda:api('project')['project']==latest,'real title save complete')
   if args.expect_old_no_srt_guard:
    expect(ids('load-sources')).to_be_visible();assert page.locator('[role=alertdialog]').count()==0 and len(posts)==n+1 and len(gets)==g
    steps.append({'label':'late-srt-old-lost','before':before,'saved':latest,'trace':actiontrace(before['media'])});partial()
   else:
    d=modal(False,True,'late-srt');b=snapshot();assert b['srt']==textSRT+' late' and b['caption']==cue and b['title']==latest['title']
    assert b['modelPin']!=before['modelPin'] and b['project']==latest and b['postCount']==n+1 and b['getCount']==g
    assert all(b['media'][k]==before['media'][k]for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'))
    assert actiontrace(before['media'])['setters']==actiontrace(before['media'])['events']==[]
    d.get_by_role('button',name='Stay',exact=True).click();expect(d).not_to_be_visible();expect(new).to_be_enabled();retained(b,'late-srt-stay',False)
    attempt('late-srt-explicit',False,True,'source',('discard',))
   reopen(latest)
   # Controlled service failure, no real disk/security fault. Explicitly
   # reject exactly one held actual save without forwarding it.
   fill_srt(textSRT);before=snapshot();n=len(posts);g=len(gets)
   hold['enabled']=True;title.fill('Rejected title');new.click();until(lambda:hold['route'] is not None,'held synthetic save failure');trusted_new(actiontrace(before['media']))
   expect(new).to_be_disabled();assert len(posts)==n+1 and posts[-1]['path']=='/api/project-title'
   r=hold['route'];hold['route']=None;r.fulfill(status=507,content_type='application/json',body=json.dumps({'error':'Synthetic save failure.'}),headers={'Access-Control-Allow-Origin':'*'})
   expect(page.get_by_text('Synthetic save failure.',exact=True)).to_be_visible();expect(new).to_be_enabled()
   page.wait_for_timeout(1350);after=snapshot();tr=actiontrace(before['media']);assert after['dialogs']==0 and title.input_value()=='Rejected title' and after['srt']==textSRT and after['caption']==cue
   assert after['project']==latest and after['modelPin']==before['modelPin'] and len(posts)==n+1 and len(gets)==g and tr['setters']==tr['events']==[]
   assert all(after['media'][k]==before['media'][k]for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'))
   assert ids('save').is_enabled();check_archives();steps.append({'label':'failed-save-injected-507','before':before,'after':after,'trace':tr});partial()
   expectedPosts=['/api/open','/api/preview','/api/export','/api/open','/api/open','/api/open','/api/open','/api/project-title','/api/open','/api/project-title']
   assert [v['path']for v in posts]==expectedPosts,posts
   until(lambda:len(statuses)==len(expectedPosts),'all deliberate responses')
   assert statuses==[[p,507 if i==9 else 200]for i,p in enumerate(expectedPosts)],statuses
   assert not unexpected and '/api/sources' not in gets and all(v['auth']for v in media)
   assert len(dialogs)==(5 if args.expect_old_no_srt_guard else 10),[d['label']for d in dialogs]
   assert len(outputs)==2 and all(pin(folder/n)==v for n,v in saved.items())
   results[case]={'folder':folder.name,'posts':posts,'statuses':statuses,'gets':gets,'unexpectedBlocked':unexpected,'outputs':outputs,'dialogs':dialogs,'steps':steps,'fixturePins':fixtures,'savedPins':saved,'finalProjectPin':pin(folder/'project.json'),'finalProject':latest,'mediaRequests':media}
   (W/'proof.json').write_text(json.dumps({'cases':results},ensure_ascii=False,indent=2))
   print('PASS NEW RECORD actual',case,len(dialogs),len(posts),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
