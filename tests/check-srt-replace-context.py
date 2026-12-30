"""Real packaged NSH .9 Web/Linux SRT Replace source/edited-time context regression.
Use --expect-old-context only for exact historical UX diagnostic. All synthetic.
No parser/render/auto-mapping or macOS native/AT/performance claim."""
from pathlib import Path
import argparse,hashlib,json,mimetypes,os,re,secrets,shutil,socket,subprocess as sp,sys,time,wave,struct
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
from urllib.error import URLError
from uuid import uuid4
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect, Error as BrowserError
def make_fixture(F):
 W,H,N=320,180,360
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
 p={'title':'SRT source vs edited time QA','screen':'screen.mov','duration':6,'sourceSize':{'width':W,'height':H},'segments':[dict(start=2,end=6,rate=2)],
    'captions':[dict(start=4.5,end=5.5,text='Một mốc rõ')],
    'style':{'aspect':'source','padding':0,'cornerRadius':0,'borderWidth':0,'shadow':False,'backgroundGradient':None,'effect':'none','showCursor':False,'showClicks':False,'showCamera':False,'systemVolume':1,'micNoiseReduction':False,'normalizeAudio':False}}
 (F/'project.json').write_text(json.dumps(p))
 print({p.name:{'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in F.iterdir()},flush=True)

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--chrome',type=Path,required=True)
ap.add_argument('--work',type=Path,help='Fresh diagnostic output directory (otherwise temporary).')

ap.add_argument('--expect-old-context',action='store_true')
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
   posts=[];gets=[];statuses=[];outputs={};saved={};cases=[];media=[];allPins={};allModels={};srtFiles={};dialogs=[];steps=[]
   def route(hop):
    req=hop.request;u=urlsplit(req.url)
    if not req.url.startswith(base+'/'):return hop.abort()
    if req.method=='GET' and u.path.startswith('/api/'):gets.append(u.path)
    if req.method=='POST':
     b=req.post_data_json or {};posts.append({'path':u.path,'profile':b.get('profile'),'kind':b.get('kind'),'fps':b.get('fps'),'requestId':b.get('requestId'),'slot':b.get('exportSlot'),'project':b.get('project') if u.path=='/api/project' else None,'srt':b.get('srt') if u.path=='/api/captions/import' else None,'body':b})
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

   # Fixed literal independent expected SRT (no product formatter used).
   text='Một mốc rõ'
   edited=f"1\n00:00:01,250 --> 00:00:01,750\n{text}\n"
   mixed=f"1\n00:00:00,250 --> 00:00:00,750\nOMITTED SOURCE\n\n2\n00:00:04,500 --> 00:00:05,500\n{text}\n"
   oldDesc="The SRT file will replace this project's existing captions."
   warning=" Replacing also discards the current unapplied caption edit."
   info=" Import reads SRT timestamps as Source time. An Edited time export belongs with its matching rendered video."
   title="Replace captions?"
   inp=ids('caption-input').locator('textarea');sinp=ids('srt-input').locator('textarea')
   dialog=page.get_by_role('alertdialog',name=title,exact=True)
   def snapshots():
    return {'media':read(),'caption':inp.input_value(),'srt':sinp.input_value() if sinp.count() else None,
            'range':page.get_by_text('Source range:',exact=False).inner_text(),
            'selected':ids('remove-caption').count()==1,'warning':('not applied' in ids('status').inner_text().lower()),
            'statusSHA':htext(ids('status').inner_text()),'copyCount':page.get_by_text('Copy path',exact=True).count(),
            'dialogCount':page.locator('[role=alertdialog]').count(),
            'focus':page.evaluate("()=>({tag:document.activeElement?.tagName,text:document.activeElement?.closest('[role=alertdialog]')?document.activeElement?.textContent:null,id:document.activeElement?.closest('[data-testid]')?.getAttribute('data-testid')??null})")}
   def partial():
    (out/'partial.json').write_text(json.dumps({'folder':folder.name,'fixturePins':fixtures,'allPins':allPins,'allModels':allModels,'savedPins':saved,'outputs':outputs,'srtFiles':srtFiles,'posts':posts,'statuses':statuses,'media':media,'dialogs':dialogs,'steps':steps},ensure_ascii=False,indent=2))
   def archive_current(label):
    check_pins();allPins[label]={'folder':folder.name,'source':pin(folder/'screen.mov'),'files':dict(saved)}
    allModels[label]={'project':api('project')['project'],'file':pin(folder/'project.json')}
    partial()
   def preserved_archives():
    for label,d in allPins.items():
     old=projects/d['folder'];assert pin(old/'screen.mov')==d['source']
     for n,v in d['files'].items():assert pin(old/n)==v,(label,n)
     assert pin(old/'project.json')==allModels[label]['file']
   def check_modal(dirty,label):
    expect(dialog).to_be_visible();assert page.locator('[role=alertdialog]').count()==1
    expect(dialog.get_by_role('button',name='Cancel',exact=True)).to_be_enabled()
    expect(dialog.get_by_role('button',name='Replace',exact=True)).to_be_enabled()
    want=oldDesc+(warning if dirty else '')+('' if args.expect_old_context else info)
    geom=dialog.evaluate("""e=>{const rect=n=>{const r=n.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom,r.width,r.height]};const p=e.querySelector('p'),r=document.createRange();r.selectNodeContents(p);return {box:rect(e),header:rect(e.querySelector('h3')),p:rect(p),text:p.textContent,textRects:[...r.getClientRects()].map(x=>[x.left,x.top,x.right,x.bottom,x.width,x.height]),pScroll:[p.scrollWidth,p.scrollHeight],pClient:[p.clientWidth,p.clientHeight],dialogScroll:[e.scrollWidth,e.scrollHeight],dialogClient:[e.clientWidth,e.clientHeight],buttons:[...e.querySelectorAll('button')].map(b=>({text:b.textContent,rect:rect(b),disabled:b.disabled,cls:b.className})),ariaLabel:e.getAttribute('aria-label'),ariaModal:e.getAttribute('aria-modal'),describedBy:document.getElementById(e.getAttribute('aria-describedby'))?.textContent,viewport:[innerWidth,innerHeight],focus:document.activeElement?.textContent}}""")
    sessionAX=page.context.new_cdp_session(page)
    ax=sessionAX.send('Accessibility.getFullAXTree');sessionAX.detach()
    nodes=[n for n in ax['nodes'] if n.get('role',{}).get('value')=='alertdialog' and not n.get('ignored')]
    assert len(nodes)==1,nodes
    an=nodes[0];axSummary={'name':an.get('name',{}).get('value'),'description':an.get('description',{}).get('value'),'role':an.get('role',{}).get('value')}
    childIDs=set(an.get('childIds',[]));by={x['nodeId']:x for x in ax['nodes']};seen=set()
    while childIDs:
     k=childIDs.pop()
     if k in seen:continue
     seen.add(k);childIDs.update(by.get(k,{}).get('childIds',[]))
    btnAX=[{'name':by[k].get('name',{}).get('value'),'role':by[k].get('role',{}).get('value')} for k in seen if by.get(k,{}).get('role',{}).get('value')=='button' and not by[k].get('ignored')]
    dialogs.append({'label':label,'dirty':dirty,'geometry':geom,'AX':axSummary,'buttonAX':sorted(btnAX,key=lambda b:b['name'])});partial()
    assert geom['text']==geom['describedBy']==axSummary['description']==want,(label,geom,axSummary,want)
    assert geom['ariaLabel']==axSummary['name']==title and geom['ariaModal']=='true'
    assert sorted(x['name'] for x in btnAX)==['Cancel','Replace']
    assert [x['text'] for x in geom['buttons']]==['Cancel','Replace']
    def inside(rect,box):return box[0]-1<=rect[0]<rect[2]<=box[2]+1 and box[1]-1<=rect[1]<rect[3]<=box[3]+1
    assert inside(geom['box'],[0,0,*geom['viewport']]) and inside(geom['header'],geom['box']) and inside(geom['p'],geom['box'])
    assert all(inside(x,geom['p']) and inside(x,geom['box']) for x in geom['textRects'])
    assert all(a<=b+1 for a,b in zip(geom['pScroll'],geom['pClient'])) and all(a<=b+1 for a,b in zip(geom['dialogScroll'],geom['dialogClient']))
    b1,b2=[b['rect'] for b in geom['buttons']]
    assert all(inside(x,geom['box']) and x[4]>=60 and x[5]>=24 for x in (b1,b2)) and b1[2]<=b2[0]
    assert geom['focus']=='Cancel',geom
    return geom
   def fill_srt(value):
    if not sinp.count():ids('paste-srt').click()
    sinp.fill(value);expect(sinp).to_have_value(value)
   def export_srt(name,expected=None):
    before=pin(folder/'project.json');n=len(posts);beforeFiles=set(folder.glob('*.srt'))
    with page.expect_response(lambda r:urlsplit(r.url).path=='/api/captions/export' and r.request.method=='POST') as got:
     ids('export-srt').click()
    response=got.value;data=response.json()
    assert len(posts)==n+1 and posts[n]['path']=='/api/captions/export'
    if expected is None:
     assert response.status==409 and data['error']=='No captions on the edited timeline.' and set(folder.glob('*.srt'))==beforeFiles
     expect(page.get_by_text('No captions on the edited timeline.',exact=True)).to_be_visible()
     steps.append({'name':name,'status':409,'error':data['error'],'noFile':True})
    else:
     assert response.status==200;path=Path(data['path']);assert path.parent==folder and path not in beforeFiles and path.read_text()==expected,(data,expected)
     dest=out/(name+'.srt');shutil.copyfile(path,dest);srtFiles[name]={'name':dest.name,'sha':h(dest),'text':expected}
     saved[path.name]=pin(path);expect(page.get_by_text('Copy path',exact=True)).to_be_visible()
     steps.append({'name':name,'status':200,'sha':h(dest),'text':expected})
    assert pin(folder/'project.json')==before;check_pins();partial()
   def replace(label,value,wantCues,dirty,decision):
    assert sinp.input_value()==value
    q0=stable(read()['kind']);before=snapshots();p0=pin(folder/'project.json');st=api('status');n=len(posts)
    assert before['warning']==dirty and before['dialogCount']==0
    ids('import-srt').click();check_modal(dirty,label)
    def unchanged(opened):
     current=snapshots();tr=actiontrace(q0)
     rec={'name':label,'phase':'opened' if opened else 'closed','snapshot':current,'trace':tr,'postCount':len(posts),'modelPin':pin(folder/'project.json')}
     steps.append(rec);partial()
     assert current['dialogCount']==int(opened) and len(posts)==n and api('status')==st and pin(folder/'project.json')==p0
     assert all(current[k]==before[k] for k in ('caption','srt','range','selected','warning','statusSHA','copyCount'))
     assert all(current['media'][k]==before['media'][k] for k in ('kind','rev','instance','time','screen','paused','seeking','dimensions','ready','error'))
     assert tr['setters']==tr['events']==[];check_pins()
    unchanged(True)
    if label=='dirty-cancel':page.screenshot(path=out/'dirty-confirm-private.png')
    if label=='clean-matching':page.screenshot(path=out/'clean-confirm-private.png')
    if decision=='cancel':
     dialog.get_by_role('button',name='Cancel',exact=True).click();expect(dialog).not_to_be_visible()
     expect(ids('import-srt')).to_be_enabled();unchanged(False);return
    if decision=='escape':
     page.keyboard.press('Tab')
     assert page.evaluate("document.activeElement?.textContent")=='Replace'
     page.keyboard.press('Shift+Tab');assert page.evaluate("document.activeElement?.textContent")=='Cancel'
     page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(ids('import-srt')).to_be_enabled()
     unchanged(False);assert any(x['event']=='keydown' and x['key']=='Escape' for x in steps[-1]['trace']['trusted']);return
    oldrev=st['preview'].get('rev')
    if decision=='keyboard':
     page.keyboard.press('Tab');assert page.evaluate("document.activeElement?.textContent")=='Replace'
     page.keyboard.press('Enter')
    else:dialog.get_by_role('button',name='Replace',exact=True).click()
    expect(dialog).not_to_be_visible()
    want={**st['project'],'captions':wantCues}
    until(lambda:len(posts)==n+1 and api('project')['project']==want,'replace exact model',90)
    expect(page.get_by_text('Captions imported.',exact=True)).to_be_visible()
    expect(sinp).to_have_value('');expect(inp).to_have_value('')
    expect(ids('undo')).to_be_enabled()
    assert posts[n]['path']=='/api/captions/import' and posts[n]['body']=={'srt':value}
    assert api('status')['preview']['state']=='idle'
    if oldrev:assert not (folder/('preview-'+oldrev+'.mp4')).exists()
    assert json.loads((folder/'project.json').read_text())==want
    stable('source');check_pins()
    tr=actiontrace(q0)
    if decision=='keyboard':assert any(x['event']=='keydown' and x['key']=='Enter' for x in tr['trusted'])
    steps.append({'name':label,'phase':'replace','before':before,'after':snapshots(),'trace':tr,'desired':want,'actual':api('project')['project'],'oldDraftRetired':bool(oldrev),'postCount':len(posts),'modelBefore':p0,'modelAfter':pin(folder/'project.json')});partial()
   def undo(label,want):
    n=len(posts);ids('undo').click();until(lambda:len(posts)==n+1 and api('project')['project']==want,'undo '+label)
    assert posts[n]['path']=='/api/project' and posts[n]['project']==want
    expect(ids('save')).to_be_disabled();stable('source')
    assert json.loads((folder/'project.json').read_text())==want;check_pins()
    steps.append({'name':label,'undo':True,'model':want,'postCount':len(posts)});partial()
   # Open original authored recording, render current captions and exact edited SRT.
   ids('projects').click();expect(ids('project-search')).to_be_visible(timeout=30000);ids('open-'+folder.name).click()
   stable('source',0);original=api('project')['project'];assert len(posts)==1 and posts[0]['path']=='/api/open'
   select('export-fps','60 fps');render('motion-before');render('manual-before','export')
   ids('tab-Text').click();ids('next-caption').click();stable('draft');expect(inp).to_have_value(text)
   export_srt('edited-before',edited)
   inp.fill('Unapplied caption draft');expect(inp).to_have_value('Unapplied caption draft')
   fill_srt(edited)
   for label,decision in [('dirty-cancel','cancel'),('dirty-escape','escape'),('dirty-replace','keyboard')]:
    replace(label,edited,[{'start':1.25,'end':1.75,'text':text}],True,decision)
   export_srt('all-omitted',None);render('manual-omitted','export')
   undo('undo-omitted',original);ids('tab-Text').click();export_srt('edited-after-undo',edited)
   fill_srt(mixed)
   replace('clean-intentional-mixed',mixed,[{'start':.25,'end':.75,'text':'OMITTED SOURCE'},{'start':4.5,'end':5.5,'text':text}],False,'replace')
   export_srt('edited-mixed',edited);render('manual-mixed','export')
   undo('undo-mixed',original);archive_current('original')
   # The actual already-rendered matching 2-second video is a new identity
   # source (no baked initial glyphs); no retime inference or auto-map.
   match=out/'manual-omitted.mp4';matchMeta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,duration','-of','json',str(match)],text=True))['streams'][0]
   assert float(matchMeta['duration'])==2
   folder=projects/str(uuid4());folder.mkdir();shutil.copyfile(match,folder/'screen.mov')
   m={'title':'Matching rendered video QA','screen':'screen.mov','duration':2,'sourceSize':{'width':matchMeta['width'],'height':matchMeta['height']},'segments':[dict(start=0,end=2,rate=1)],'captions':[dict(start=0,end=.25,text='OLD MATCHING CAPTION')],'style':spec['style']}
   (folder/'project.json').write_text(json.dumps(m));fixtures={n:pin(folder/n) for n in ('screen.mov','project.json')};saved={}
   n=len(posts);ids('projects').click();expect(ids('project-search')).to_be_visible();ids('open-'+folder.name).click();stable('source',0);assert len(posts)==n+1 and posts[n]['path']=='/api/open'
   select('export-fps','60 fps');ids('tab-Text').click();fill_srt(edited)
   replace('clean-matching',edited,[{'start':1.25,'end':1.75,'text':text}],False,'replace')
   export_srt('edited-matching',edited);render('manual-matching','export')
   archive_current('matching');preserved_archives()
   expectedPosts=['/api/open','/api/preview','/api/export','/api/captions/export','/api/captions/import','/api/captions/export','/api/export','/api/project','/api/captions/export','/api/captions/import','/api/captions/export','/api/export','/api/project','/api/open','/api/captions/import','/api/captions/export','/api/export']
   assert [p['path'] for p in posts]==expectedPosts,posts
   until(lambda:len(statuses)==17,'17 deliberate responses')
   assert statuses==[[p,409 if i==5 else 200] for i,p in enumerate(expectedPosts)],statuses
   assert len(dialogs)==5 and len(outputs)==5 and len(srtFiles)==4 and all(x['auth'] for x in media)
   results[case]={'posts':posts,'statuses':statuses,'outputs':outputs,'srtFiles':srtFiles,'dialogs':dialogs,'steps':steps,'allPins':allPins,'allModels':allModels,'mediaRequests':media,'preservedArchives':True}
   (W/'proof.json').write_text(json.dumps({'cases':results},ensure_ascii=False,indent=2));print('PASS SRT context actual',case,len(dialogs),len(posts),flush=True);page.close()
  browser.close()
finally:
 session.stop(bridge,10);blog.close();(W/'shutdown.json').write_text(json.dumps({'exit':bridge.returncode}));assert bridge.returncode==0
 if tmp:tmp.cleanup()
