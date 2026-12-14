import assert from 'node:assert/strict';
import test from 'node:test';
import {createHistory, createProject, cut, split, validateProject} from './timeline.mjs';

const message = {
  speed: 'Speed must be a finite number in [0.125, 16].',
  segment: 'Segment must have 0 ≤ start < end ≤ 1800.',
  background: 'style.background must be a #RRGGBB color.',
  zoom: 'Zoom must be a finite number in [1, 8].',
  record: 'Expected an object in captions.',
  range: 'captions must have 0 ≤ start < end ≤ 1800.',
  text: 'Caption text cannot be empty or contain NUL.',
};
function sample(cuts, cues) {
  return {...createProject({duration:1800}),
    segments:Array.from({length:cuts}, (_, i) => ({
      start:i*1800/cuts, end:(i+.9)*1800/cuts, rate:i%2 ? 2 : 1,
    })),
    captions:Array.from({length:cues}, (_, i) => ({
      start:i*.599, end:i*.599+.7, text:'Dòng '+i,
    })),
  };
}
function rejects(p, key) {
  assert.throws(() => validateProject(p), {name:'TypeError', message:message[key]});
}

test('short and dense: exact first failure, including a changed last row in the same array', () => {
  for (const [cuts,cues] of [[8,12],[512,3000]]) {
    const p=sample(cuts,cues), snapshot=createHistory(p).current;
    assert.equal(validateProject(p), p);
    assert.equal(validateProject(snapshot), snapshot);
    const last=p.captions.at(-1), before={...last};
    last.end=1800.0001;
    last.text=' ';
    rejects(p, 'range');
    p.captions[0].text='A\0B';
    rejects(p, 'text');
    const first=p.captions[0];
    p.captions[0]=null;
    rejects(p, 'record');
    p.captions[0]={...first,text:'Mới'};
    last.end=before.end;
    rejects(p, 'text');
    Object.assign(last,before);
    assert.equal(validateProject(p),p);
    assert.equal(snapshot.captions[0].text,'Dòng 0');
    assert.equal(snapshot.captions.at(-1).end,before.end);
    p.captions[cues-1]=undefined;
    rejects(p, 'record');
    const segment=p.segments.at(-1);
    segment.rate=Infinity;
    segment.end=NaN;
    rejects(p,'segment');
    segment.end=1800;
    rejects(p,'speed');
    segment.rate=16;
    p.style.background='bad';
    p.zooms=[{start:0,end:1,x:.5,y:.5,scale:9}];
    rejects(p,'background');
    p.style.background='#FFFFFF';
    rejects(p,'zoom');
  }
});

test('validation still reads rows in order and stops on the first bad range', () => {
  const p=sample(8,12);
  const log=[];
  p.captions[0]={
    get start() { log.push('start'); return 1; },
    get end() { log.push('end'); return 1; },
    get text() { throw Error('read after invalid range'); },
  };
  Object.defineProperty(p.captions,1,{get() { throw Error('read later cue'); }});
  rejects(p,'range');
  assert.deepEqual(log,['start','end']);
});

test('non-number bounds retain the previous conversion order, even on successful comparisons', () => {
  for (const apply of [p => cut(p, 0, .5), p => split(p, .5)]) {
    const trace=[];
    const bound={
      [Symbol.toPrimitive](hint) {
        trace.push(hint);
        if (hint==='default') throw new TypeError('format bound');
        return 1800;
      },
    };
    assert.throws(() => apply({...sample(8,12),duration:bound}),
      {name:'TypeError', message:'format bound'});
    assert.deepEqual(trace,['number','default']);
  }
});

