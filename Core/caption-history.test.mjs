import test from 'node:test';
import assert from 'node:assert/strict';
import {createHistory, createProject, setStyle, split} from './timeline.mjs';

function sample(count=512) {
  // Intentionally unsorted, overlapping and repeated. No sorting or deduplication.
  const captions = Array.from({length:count}, (_, i) => ({
    start:i%10, end:i%10+1.5, text:'Dòng '+i, meta:{ tags:[i, undefined], note:undefined },
  }));
  if (count > 4) captions[4] = captions[3];
  return {...createProject({duration:12}), captions, extra:{tail:1}};
}
const json = x => JSON.stringify(x);
const roundtrip = x => JSON.parse(json(x));

test('style changes share only the history-owned frozen transcript and retain exact JSON', () => {
  const p=sample(3000), h=createHistory(p), first=h.current;
  assert.equal(json(first),json(p));
  assert.notEqual(first.captions,p.captions);
  assert.notEqual(first.captions[3],first.captions[4]);
  assert.deepEqual(first.captions[3],first.captions[4]);
  assert.throws(()=>{ first.captions[10].meta.tags[0]=0; },TypeError);
  const styled=setStyle(p,{background:'#224466'});
  const next=h.commit(styled);
  assert.equal(next.captions,first.captions);
  assert.equal(json(next),json(styled));
  const cut=h.commit(split,3.25);
  assert.equal(cut.captions,first.captions);
  assert.equal(json(cut),json(split(styled,3.25)));
  assert.equal(h.undo(),next);
  assert.equal(h.commit(roundtrip(next)),next);
  assert.equal(h.canRedo,true);
  assert.equal(h.redo(),cut);
});

test('same caller array, including shallow-frozen, never conceals row edits or nested mutations', () => {
  const p=sample(), h=createHistory(p), first=h.current, before=json(first);
  Object.freeze(p.captions);
  p.captions[105].text='Mới';
  p.captions[105].start+=.125;
  p.captions[220].meta.tags.push('changed');
  const next=h.commit(p);
  assert.notEqual(next.captions,first.captions);
  assert.equal(json(next),json(p));
  p.captions[105].text='Later';
  assert.equal(next.captions[105].text,'Mới');
  assert.equal(json(first),before);
  assert.equal(h.undo(),first);
  assert.equal(h.commit({...first, title:'Branch'}).captions,first.captions);
  assert.equal(h.canRedo,false);
});

test('cue ordering, JSON omission and transitions across the dense threshold survive history limits', () => {
  const p=sample(513), h=createHistory(p,1), original=h.current;
  p.captions[3].meta.missing=undefined;
  assert.equal(h.commit(p),original);
  p.captions.reverse();
  const reversed=h.commit(p);
  assert.equal(json(reversed),json(p));
  assert.notEqual(reversed.captions,original.captions);
  p.captions.length=511;
  const shorter=h.commit(p);
  assert.equal(json(shorter),json(p));
  assert.equal(h.undo(),reversed);
  assert.equal(h.canUndo,false);
  assert.equal(h.redo(),shorter);
  const restored=h.commit(roundtrip(original));
  assert.notEqual(restored.captions,original.captions); // no intern pool for evicted content
  assert.equal(json(restored),json(original));
  const missing=h.commit({...restored, captions:undefined});
  assert.equal(Object.hasOwn(missing,'captions'),false);
  assert.equal(h.commit(roundtrip(missing)),missing);
  assert.equal(h.undo(),restored);
  assert.notEqual(h.reset(original).captions,original.captions);
  assert.equal(h.canUndo || h.canRedo,false);
});

test('serialization and validation failures leave both history branches untouched', () => {
  const p=sample(),h=createHistory(p),original=h.current;
  const styled=h.commit(setStyle,{padding:.13});
  h.undo();
  p.captions[0].text=' ';
  assert.throws(()=>h.commit(p),TypeError);
  p.captions[0].text='Valid';
  p.captions[0].meta.self=p.captions[0];
  assert.throws(()=>h.commit(p),TypeError);
  delete p.captions[0].meta.self;
  p.captions[0].meta.large=1n;
  assert.throws(()=>h.commit(p),TypeError);
  assert.equal(h.current,original);
  assert.equal(h.redo(),styled);
});

test('non-enumerable or custom-serialized captions follow normal project serialization', () => {
  const hidden=sample();
  Object.defineProperty(hidden,'captions',{enumerable:false});
  assert.equal(json(createHistory(hidden).current),json(hidden));
  const transformed=sample();
  transformed.captions.toJSON=function(key) { return key==='captions' ? this.slice(0,2) : []; };
  assert.equal(json(createHistory(transformed).current),json(transformed));
  const root=sample();
  root.toJSON=function() { return {...this,captions:this.captions.slice(0,2),toJSON:undefined}; };
  assert.equal(json(createHistory(root).current),json(root));
});
