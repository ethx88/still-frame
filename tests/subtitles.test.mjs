import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatEditedSrt, parseSrt } from '../subtitles.mjs';
test('reads Vietnamese UTF-8 cues and clips to the source duration',()=>{
  assert.deepEqual(parseSrt('\uFEFF1\r\n00:00:00,250 --> 00:00:02,400\r\nXin chào Việt Nam!\r\n',2),[{start:.25,end:2,text:'Xin chào Việt Nam!'}]);
  assert.throws(()=>parseSrt('1\n00:90:00,000 --> 00:00:01,000\nno',2));
});
test('subtitle export maps cues to the cut and sped up timeline',()=>{
  const p={duration:8,segments:[{start:2,end:4,rate:2},{start:6,end:8,rate:1}],captions:[{start:3,end:7,text:'demo'}]};
  assert.deepEqual(parseSrt(formatEditedSrt(p),3),[{start:.5,end:1,text:'demo'},{start:1,end:2,text:'demo'}]);
});

const cue=(start,end,text)=>({start,end,text});
const cut=(start,end,rate=1)=>({start,end,rate});
const single=(captions,rate=1)=>({duration:1,segments:[cut(0,1,rate)],captions});
const conflict=/SRT not saved: no 1 ms slot near \d\d:\d\d:\d\d,\d{3}\. Lengthen the caption or slow the cut\./;

test('standalone SRT retains the 1 ms source sliver at a mixed-rate seam',()=>{
  const project={duration:3,segments:[cut(.2,.8),cut(1.2,2,4),cut(2.4,2.8,.5)],captions:[
    cue(.2,.8,'Đầu tiên'),cue(.8,1.201,'Cắt sát biên'),cue(1.204,1.6,'Tăng tốc 🎵'),
    cue(1.6,2.5,'Qua hai đoạn'),cue(2.5,2.8,'Kết thúc')]};
  const original=structuredClone(project);
  const text=formatEditedSrt(project);
  assert.deepEqual(parseSrt(text,1.6),[
    cue(0,.6,'Đầu tiên'),cue(.6,.601,'Cắt sát biên'),cue(.601,.7,'Tăng tốc 🎵'),
    cue(.7,.8,'Qua hai đoạn'),cue(.8,1,'Qua hai đoạn'),cue(1,1.6,'Kết thúc')]);
  assert.deepEqual(project,original);
});

test('rounded cut bounds, touching neighbors and half-open gaps',()=>{
  const p=single([cue(0,.001,'leading'),cue(.004,.996,'ordinary'),cue(.999,1,'trailing')],4);
  assert.equal(formatEditedSrt(p),
    '1\n00:00:00,000 --> 00:00:00,001\nleading\n\n'+
    '2\n00:00:00,001 --> 00:00:00,249\nordinary\n\n'+
    '3\n00:00:00,249 --> 00:00:00,250\ntrailing\n');
  assert.equal(formatEditedSrt({...p,segments:[cut(.001,.004,4),cut(.996,.999,4)]}),'');
  assert.throws(()=>parseSrt('1\n00:00:00,001 --> 00:00:00,001\nX',1),/Invalid SRT cue interval/);
});

test('keeps explicit overlaps and respects a disjoint non-adjacent neighbor',()=>{
  const p=single([cue(.001,.0096,'A'),cue(.005,.02,'long'),cue(.0098,.0102,'tiny'),
                  cue(.0101,.012,'D'),cue(.03,.05,'equal 1'),cue(.03,.05,'equal 2')]);
  assert.deepEqual(parseSrt(formatEditedSrt(p),1),[
    cue(.001,.010,'A'),cue(.005,.02,'long'),cue(.010,.011,'tiny'),cue(.010,.012,'D'),
    cue(.03,.05,'equal 1'),cue(.03,.05,'equal 2')]);
  const touching=single([cue(.0096,.0099,'left'),cue(.0099,.0102,'right')]);
  assert.deepEqual(parseSrt(formatEditedSrt(touching),1),[cue(.009,.010,'left'),cue(.010,.011,'right')]);
  const nested=single([cue(.001,.0101,'long'),cue(.0098,.0103,'tiny'),cue(.0101,.03,'fixed')]);
  assert.throws(()=>formatEditedSrt(nested),conflict); // No way to preserve both overlaps.
});

test('refuses a collapsed cut, occupied neighbor, overlap chain or sub-ULP output',()=>{
  const cases=[
    {segments:[cut(0,.001,4)],captions:[cue(0,.001,'quarter ms')]},
    single([cue(0,.396,'before'),cue(.396,.397,'tiny'),cue(.397,.401,'after')],4),
    single([cue(.0096,.0099,'A'),cue(.0098,.0102,'B'),cue(.0101,.0104,'C')]),
    {segments:[cut(0,2.24),cut(3.9,4,2)],captions:[cue(3.9,3.9000000000000004,'sub-ULP')]},
  ];
  for (const p of cases) {
    const snapshot=structuredClone(p);
    assert.throws(()=>formatEditedSrt(p),conflict);
    assert.deepEqual(p,snapshot);
  }
});

test('dense and simple paths give identical text; check each sub-ms repair',()=>{
  const segments=Array.from({length:64},(_,i)=>cut(i*.02,i*.02+.011,[.5,1,1.5,2][i%4]));
  const captions=Array.from({length:64},(_,i)=>cue(i/200,i/200+.043+(i%7)*.003,'cue '+i));
  const dense=formatEditedSrt({segments,captions});
  // No captions intersect cut 64; dropping just that cut forces the simple path.
  assert.equal(formatEditedSrt({segments:segments.slice(0,-1),captions}),dense);
  const blocks=dense.trim().split('\n\n');
  for (const [n,ms,text] of [[21,39,'cue 10'],[60,79,'cue 15'],[176,178,'cue 48'],[188,182,'cue 62']]) {
    const stamp=v=>'00:00:00,'+String(v).padStart(3,'0');
    assert.equal(blocks[n-1],n+'\n'+stamp(ms)+' --> '+stamp(ms+1)+'\n'+text);
  }
  const rows=parseSrt(dense,1);
  assert.equal(rows.length,205);
  assert.ok(rows.every(x=>x.end>x.start));
  const impossible={segments:[cut(0,2.233),cut(3.88,3.891,1.5)],captions:[
    cue(3.835,3.89,'ends here'),cue(3.89,3.936,'begins here')]};
  assert.throws(()=>formatEditedSrt(impossible),conflict);
});

test('standalone SRT drops interior cue separators without losing text or moving timing',()=>{
  const start='Phố lên đèn  ', end=' \tMưa vừa tạnh 🎵';
  const segments=[cut(0,.8),cut(1.2,2.4,1.5),cut(2.8,3.8,.5)];
  const expectedTimes=[[50,350],[600,800],[800,1600],[1600,2400],[2900,3500]];
  for (const firstBreak of ['\n','\r\n','\r']) {
    for (const spacer of ['', '\n', '\r\n', '\r', '  \t\n', '\r\n\t\r  \n']) {
      const captions=[cue(.05,.35,'Mở đầu'),cue(.6,3.2,start+firstBreak+spacer+end),cue(3.45,3.75,'Gặp lại')];
      const project={duration:4,segments,captions}, save=structuredClone(project);
      const srt=formatEditedSrt(project);
      const firstEol=(firstBreak+spacer).match(/^(?:\r\n|[\r\n])/)[0];
      const [a,...rest]=srt.split('\n\n');
      assert.equal(a,'1\n00:00:00,050 --> 00:00:00,350\nMở đầu');
      for (const [index, body] of rest.entries()) {
        assert.equal(body.split('\n',1)[0],String(index+2));
        if (index<3) assert.ok(body.endsWith(start+firstEol+end),JSON.stringify(body));
      }
      assert.deepEqual(parseSrt(srt,4),expectedTimes.map(([from,to],i)=>cue(from/1000,to/1000,
        ['Mở đầu','Phố lên đèn Mưa vừa tạnh 🎵','Phố lên đèn Mưa vừa tạnh 🎵','Phố lên đèn Mưa vừa tạnh 🎵','Gặp lại'][i])));
      assert.deepEqual(project,save);
    }
  }
});

test('ordinary SRT keeps bytes including indentation, NBSP and single line endings',()=>{
  const texts=['Câu đầu', 'Câu 1\n  Câu 2', 'Câu 1\r\n  Câu 2', 'Câu 1\rCâu 2', 'A\n\u00a0\nB'];
  const p=single(texts.map(text=>cue(.125,.5,text)));
  assert.equal(formatEditedSrt(p),texts.map((text,i)=>
    (i+1)+'\n00:00:00,125 --> 00:00:00,500\n'+text+'\n').join('\n'));
  const edited=single([cue(.1,.5,'Nhãn\n\nChú thích\n\n\nĐoạn cuối')]);
  assert.deepEqual(parseSrt(formatEditedSrt(edited),1),[cue(.1,.5,'Nhãn Chú thích Đoạn cuối')]);
  assert.throws(()=>parseSrt('1\n00:00:00,100 --> 00:00:00,500\nNhãn\n\nChú thích',1),/Invalid SRT cue timestamp/);
});

test('normalizing spacers is independent of indexed versus simple SRT timing',()=>{
  const segments=Array.from({length:512},(_,i)=>cut(i*2,i*2+1,[.5,1,1.5,2][i%4]));
  const captions=Array.from({length:1000},(_,i)=>{
    const start=i*.95+.25;
    return cue(start,start+.38,'Dòng '+i+(i%5===0?'\n \t\nPhần hai':''));
  });
  const clean=captions.map(c=>({...c,text:c.text.replace('\n \t\n','\n')}));
  const formatted=formatEditedSrt({segments,captions});
  assert.equal(formatted,formatEditedSrt({segments,captions:clean}));
  const left=segments.slice(0,63);
  const padded=[...left,cut(1022,1023)]; // No cues here; just enables indexed path.
  assert.equal(formatEditedSrt({segments:padded,captions}),formatEditedSrt({segments:left,captions}));
  const rows=parseSrt(formatted,2048);
  assert.ok(rows.length>500);
  assert.ok(rows.every(x=>x.end>x.start));
});

test('SRT millisecond boundaries have one seconds conversion, including hour and minute fields',()=>{
  assert.deepEqual(parseSrt(
    '1\n00:00:01.140 --> 00:00:01,150\nĐường về\n\n'+
    '2\n19:23:47,301 --> 19:23:50.100\nGiờ\n\n'+
    '3\n9999:59:58.997 --> 9999:59:59,999\nĐà Nẵng\n',
    36_000_000),[
    cue(1140/1000,1150/1000,'Đường về'),
    cue(69_827_301/1000,69_830_100/1000,'Giờ'),
    cue(35_999_998_997/1000,35_999_999_999/1000,'Đà Nẵng')]);
});

test('SRT round trips at a fractional split when the source and edited clocks agree',()=>{
  const segments=[cut(0,1.14),cut(1.14,3)];
  const text='Đường về Đà Nẵng 🎵';
  const project={duration:3,segments,captions:[cue(0,3,'Đường về\n \t\nĐà Nẵng 🎵')]};
  const snapshot=structuredClone(project);
  const first=formatEditedSrt(project);
  const imported=parseSrt(first,3);
  assert.deepEqual(imported,[cue(0,1.14,text),cue(1.14,3,text)]);
  const oneLine=formatEditedSrt({...project,captions:[cue(0,3,text)]});
  assert.equal(formatEditedSrt({...project,captions:imported}),oneLine);
  assert.equal(formatEditedSrt({...project,captions:parseSrt(oneLine,3)}),oneLine);
  assert.deepEqual(project,snapshot);
});

test('centisecond split matrix preserves exact sidecar bytes through two exports',()=>{
  for (let i=1;i<6000;i++) {
    const t=i/100;
    const segments=[cut(0,t),cut(t,60)];
    const project={duration:60,segments,captions:[cue(0,60,'Đường về')]};
    const first=formatEditedSrt(project);
    const imported=parseSrt(first,60);
    assert.equal(imported[0].end,t);
    assert.equal(imported[1].start,t);
    assert.equal(formatEditedSrt({...project,captions:imported}),first);
  }
});

test('exact SRT parsing does not permit a genuine occupied sub-millisecond slot',()=>{
  const captions=parseSrt('1\n00:00:00,000 --> 00:00:00,396\nĐầu\n\n'+
    '2\n00:00:00,396 --> 00:00:00,397\nNgắn\n\n'+
    '3\n00:00:00,397 --> 00:00:00,401\nSau\n',1);
  assert.throws(()=>formatEditedSrt(single(captions,4)),conflict);
});
