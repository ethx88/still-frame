import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_STYLE, autoZooms, buildPlaybackIndex, createHistory, createProject, cut, cutOutput, outputDuration,
  outputToSource, setOutputSpeed, setSpeed, sourceToOutput, split, trim, trimOutput,
  validateProject, zoomAt,
} from './timeline.mjs';

const segment = (start, end, rate = 1) => ({start, end, rate});
const click = (t, x = 0.5, y = 0.5) => ({t, x, y, kind: 'click'});
const doc = (...events) => ({width: 1920, height: 1080, duration: 10, events});
function near(actual, expected, tolerance = 1e-8) {
  assert.ok(Number.isFinite(actual) && Math.abs(actual - expected) <= tolerance,
    'Expected ' + expected + ', received ' + actual);
}

test('capture document → saved JSON → editable project', () => {
  const project = createProject(doc(click(1), click(8)), {
    camera: 'camera.mov', mic: 'mic.m4a', style: {background: '#ECA314'}, notes: 'Ghi hình',
  });
  const reloaded = JSON.parse(JSON.stringify(project));
  assert.deepEqual(validateProject(reloaded), project);
  assert.equal(project.screen, 'screen.mov');
  assert.equal(project.events, 'events.json');
  assert.equal(project.zooms.length, 2);
  assert.deepEqual(project.segments, [segment(0, 10)]);
  assert.equal(project.style.aspect, DEFAULT_STYLE.aspect);
  assert.notEqual(project.style.background, DEFAULT_STYLE.background);
  assert.equal(project.notes, 'Ghi hình');
  assert.equal(createProject({duration: 1}).events, undefined);
  assert.deepEqual(createProject(doc(click(1)), {autoZoom: false}).zooms, []);
  assert.deepEqual(createProject(doc(click(2)), {zooms: []}).zooms, []);
});

test('validation: bad spans, rates, paths and annotation fields never reach rendering', () => {
  const p = createProject(doc());
  const invalid = [
    {screen: ''}, {camera: '/tmp/file'}, {mic: 'a/../mic'}, {screen: './screen.mov'},
    {events: 'https://example.org'}, {mic: 'x\0y'}, {camera: 'a\\b'},
    {duration: 0}, {duration: NaN}, {duration: Infinity}, {duration: '10'},
    {segments: []}, {segments: [segment(0, 3), segment(2, 5)]},
    {segments: [segment(5, 6), segment(0, 4)]}, {segments: [segment(0, 11)]},
    {segments: [segment(1, 1)]}, {segments: [segment(0, 1, 0)]},
    {segments: [segment(0, 1, 16.01)]}, {segments: [segment(0, 1, Infinity)]},
    {zooms: [{start: 1, end: 3, scale: 2, x: 1.1, y: 0}]},
    {zooms: [{start: 1, end: 3, scale: 0, x: 1, y: 0}]},
    {captions: [{start: 1, end: 11, text: 'No'}]}, {captions: [{start: 1, end: 2, text: ' '}]},
    {style: {aspect: '9/16'}}, {style: {cameraPosition: 'corner'}},
    {style: {background: 'bad'}}, {style: {showCursor: 'yes'}}, {style: {padding: 0.46}},
    {style: {micVolume: 3}}, {style: {cursorSmoothing: -0.1}}, {style: {cameraScale: NaN}},
  ];
  for (const patch of invalid) assert.throws(() => validateProject({...p, ...patch}), TypeError);
  assert.doesNotThrow(() => validateProject({...p, style: {aspect: '9:16', padding: 0}}));
});

test('clicks are grouped around a bounded area; isolated clicks get their own zooms', () => {
  const recording = doc(click(4, 1, 0), click(1.2, 0.20, 0.32), click(1, 0.12, 0.28));
  const original = JSON.stringify(recording);
  const [first, second] = autoZooms(recording, {scale: 2});
  near(first.start, 0.65);
  near(first.end, 2.7);
  near(first.x, 0.16);
  near(first.y, 0.30);
  assert.equal(first.scale, 2);
  assert.deepEqual(second, {start: 3.65, end: 5.5, scale: 2, x: 1, y: 0});
  assert.equal(JSON.stringify(recording), original);
  const drift = autoZooms(doc(click(1, 0.1), click(1.3, 0.25), click(1.7, 0.4)));
  assert.equal(drift.length, 2);
  assert.equal(drift[0].end, drift[1].start);
  near(drift[0].end, 1.5);
});

test('clicks at either edge are clipped; motion, hidden pointer and malformed samples are ignored', () => {
  const events = doc(
    click(0), click(10), null, {...click(3), kind: 'move'}, {...click(3), kind: 'up'},
    {...click(4), kind: 'hide'}, click(-1), click(11), click(6, 1.5), click(NaN),
  );
  const zooms = autoZooms(events);
  assert.equal(zooms.length, 2);
  assert.equal(zooms[0].start, 0);
  assert.equal(zooms[1].end, 10);
  assert.deepEqual(autoZooms(doc()), []);
  assert.throws(() => autoZooms(events, {hold: 0, lead: 0}));
  assert.throws(() => autoZooms(events, {scale: 9}));
});

test('zoom preview uses smoothstep, keeps crop in bounds, and returns to neutral', () => {
  const p = createProject(doc(click(1.35, 0, 1)), {zoomOptions: {scale: 2}});
  assert.deepEqual(zoomAt(p, 1), {x: 0.5, y: 0.5, scale: 1});
  near(zoomAt(p, 1.175).scale, 1.5);
  assert.deepEqual(zoomAt(p, 1.35), {x: 0.25, y: 0.75, scale: 2});
  near(zoomAt(p, 2.675).scale, 1.5);
  assert.deepEqual(zoomAt(p, 2.85), {x: 0.5, y: 0.5, scale: 1});
});

test('nested trim, speed, split, and cut preserve annotations and original recording', () => {
  const p = createProject(doc(click(4)), {captions: [{start: 1, end: 5, text: 'Xin chào'}]});
  const edited = split(setSpeed(cut(trim(p, 1, 9), 3, 5), 2, 7, 2), 8);
  assert.deepEqual(edited.segments, [
    segment(1, 2), segment(2, 3, 2), segment(5, 7, 2), segment(7, 8), segment(8, 9),
  ]);
  assert.equal(outputDuration(edited), 4.5);
  assert.equal(edited.duration, 10);
  assert.deepEqual(edited.captions, p.captions);
  assert.deepEqual(edited.zooms, p.zooms);
  assert.deepEqual(p.segments, [segment(0, 10)]);
  assert.deepEqual(split(edited, 4), edited);
  assert.deepEqual(split(edited, 8), edited);
  assert.throws(() => cut(edited, 1, 9));
  assert.throws(() => trim(edited, 3, 5));
  assert.throws(() => trim(p, 1, 1));
  assert.throws(() => setSpeed(p, 1, 2, 0));
});

test('source/output mapping across a cut, including right-biased boundary and final endpoint', () => {
  const p = createProject(doc(), {segments: [segment(1, 3, 2), segment(5, 8, 0.5)]});
  assert.equal(outputDuration(p), 7);
  assert.equal(outputToSource(p, -1), 1);
  assert.equal(outputToSource(p, 0.5), 2);
  assert.equal(outputToSource(p, 1), 5);
  assert.equal(outputToSource(p, 7), 8);
  assert.equal(outputToSource(p, 8), 8);
  assert.throws(() => outputToSource(p, NaN));
  assert.equal(sourceToOutput(p, 0), null);
  assert.equal(sourceToOutput(p, 1), 0);
  assert.equal(sourceToOutput(p, 3), null);
  assert.equal(sourceToOutput(p, 4), null);
  assert.equal(sourceToOutput(p, 5), 1);
  assert.equal(sourceToOutput(p, 6), 3);
  assert.equal(sourceToOutput(p, 8), 7);
  assert.equal(sourceToOutput(p, 9), null);
});

test('playback edit wrappers convert once and do not accidentally restore cut frames', () => {
  const p = createProject(doc(), {segments: [segment(1, 3, 2), segment(5, 8, 0.5)]});
  assert.deepEqual(trimOutput(p, 0, 1).segments, [segment(1, 3, 2)]);
  assert.deepEqual(trimOutput(p, 1, 3).segments, [segment(5, 6, 0.5)]);
  assert.deepEqual(cutOutput(p, 0.5, 2).segments, [segment(1, 2, 2), segment(5.5, 8, 0.5)]);
  assert.deepEqual(setOutputSpeed(p, 0.5, 2, 4).segments, [
    segment(1, 2, 2), segment(2, 3, 4), segment(5, 5.5, 4), segment(5.5, 8, 0.5),
  ]);
  assert.throws(() => trimOutput(p, 1, 8));
});

test('history destinations are frozen, read-only and never consume a step', () => {
  const h = createHistory(createProject(doc()), 1), first = h.current;
  assert.equal(h.undoTarget, undefined);
  assert.equal(h.redoTarget, undefined);
  const second = h.commit({...first, captions: [{start: 0, end: 1, text: 'a'}]});
  assert.equal(h.undoTarget, first);
  assert.equal(h.current, second);
  assert.equal(h.undo(), first);
  assert.equal(h.undoTarget, undefined);
  assert.equal(h.redoTarget, second);
  assert.throws(() => { h.redoTarget.captions[0].text = 'overwritten'; }, TypeError);
  assert.equal(h.redoTarget, second);
  assert.equal(h.redo(), second);
  assert.equal(h.redoTarget, undefined);
  h.undo();
  h.commit(trim, 1, 2);
  assert.equal(h.redoTarget, undefined);
  h.reset(first);
  assert.equal(h.undoTarget, undefined);
  assert.equal(h.redoTarget, undefined);
});

test('undo/redo is bounded, immutable and atomic; branching clears redo', () => {
  const p = createProject(doc());
  const h = createHistory(p, 2);
  p.segments[0].end = 1;
  assert.equal(outputDuration(h.current), 10);
  assert.throws(() => { h.current.style.showCursor = false; }, TypeError);
  h.commit(trim, 1, 9);
  h.commit(cut, 2, 3);
  h.commit(setSpeed, 3, 5, 2);
  assert.equal(outputDuration(h.current), 6);
  assert.equal(outputDuration(h.undo()), 7);
  assert.equal(outputDuration(h.undo()), 8);
  assert.equal(h.canUndo, false);
  assert.equal(h.canRedo, true);
  assert.throws(() => h.commit(cut, 1, 9));
  assert.equal(outputDuration(h.redo()), 7);
  h.commit(h.current);
  assert.equal(h.canRedo, true);
  h.commit({...h.current, style: {...h.current.style, showCamera: false}});
  assert.equal(h.canRedo, false);
  assert.equal(h.current.style.showCamera, false);
  h.reset(createProject(doc(click(2))));
  assert.equal(h.canUndo, false);
  assert.equal(h.canRedo, false);
  assert.equal(h.current.zooms.length, 1);
});

test('deterministic stress: no overlapping zooms and round-trip all kept times after repeated edits', () => {
  let seed = 37;
  const random = () => ((seed = (1664525 * seed + 1013904223) >>> 0) / 2 ** 32);
  for (let iteration = 0; iteration < 100; ++iteration) {
    const events = Array.from({length: 80}, () => click(Math.round(random() * 50) / 5, random(), random()));
    let p = createProject(doc(...events), {zoomOptions: {lead: random(), hold: random(), scale: 1 + random() * 7}});
    for (let i = 1; i < p.zooms.length; i++) assert.ok(p.zooms[i - 1].end <= p.zooms[i].start);
    for (let i = 0; i < 4; i++) {
      const start = random() * 8;
      p = setSpeed(p, start, start + 1, 0.125 + random() * 8);
      p = cut(p, start, start + 0.5);
    }
    for (let i = 0; i < 20; i++) {
      const outputTime = random() * outputDuration(p);
      near(sourceToOutput(p, outputToSource(p, outputTime)), outputTime);
    }
  }
});

test('decimal playback seeks land on the next source frame rather than a removed gap', () => {
  const p = createProject(doc(), {segments: [segment(0, 0.1), segment(0.2, 0.4), segment(1, 2)]});
  assert.equal(outputToSource(p, 0.3), 1);
  assert.equal(outputToSource(p, 0.1 + 0.2), 1);
  assert.deepEqual(trimOutput(p, 0.3, 1.3).segments, [segment(1, 2)]);
});

test('regenerating zooms ignores removed clicks, clips at cuts, and groups across simple splits', () => {
  const segments = [segment(1, 2), segment(2, 2.5, 2), segment(2.8, 4)];
  const recording = doc(click(0.95), click(1.95), click(2.3), click(2.5), click(2.7), click(3), click(4));
  const zooms = autoZooms(recording, {segments});
  assert.equal(zooms.length, 2);
  near(zooms[0].start, 1.6);
  near(zooms[0].end, 2.5);
  near(zooms[1].start, 2.8);
  near(zooms[1].end, 4);
  assert.deepEqual(autoZooms(doc(click(0.95), click(2.5), click(2.7), click(4)), {segments}), []);
  assert.deepEqual(createProject(recording, {segments}).zooms, zooms);
  assert.throws(() => autoZooms(recording, {segments: [segment(3, 4), segment(2, 2.5)]}));
});

test('playback index exactly matches the scan at cuts, decimals, clamps and rapid random seeks', () => {
  let state=123456;
  const random=() => ((state=Math.imul(state,1664525)+1013904223>>>0)/2**32);
  let checked=0;
  for (const n of [1,16,17,50,63,64,65,100,512,2048]) {
    let source=0, output=0;
    const segments=[], a=[], b=[];
    const probes=(list,t)=> {
      const epsilon=Number.EPSILON*Math.max(1,Math.abs(t));
      for (const k of [-8,-4,-2,0,2,4,8]) list.push(t+epsilon*k);
    };
    for (let j=0;j<n;j++) {
      const gap=j%7 ? Math.floor(random()*12)/50 : 0;
      const start=source+gap, end=start+(1+Math.floor(random()*300))/300;
      const rate=[0.125,0.5,0.75,1,1.25,2,3,16][j%8];
      segments.push(Object.freeze({start,end,rate}));
      probes(a,start);probes(a,end);
      probes(b,output);
      output+=(end-start)/rate; source=end;
    }
    const project={segments:Object.freeze(segments)};
    const index=buildPlaybackIndex(project.segments);
    assert.equal(index.duration,outputDuration(project));
    probes(b,output);
    for (const special of [-1,-0,0.3,source+3,output+3,Number.MAX_VALUE]) {
      a.push(special); b.push(special);
    }
    for (let i=0;i<12000;i++) { a.push(random()*source); b.push(random()*output); }
    for (const t of a) assert.equal(index.toOutput(t),sourceToOutput(project,t),[n,t]);
    for (const t of b) assert.equal(index.toSource(t),outputToSource(project,t),[n,t]);
    assert.equal(index.toOutput(Infinity),null);
    assert.throws(() => index.toSource(NaN),/time must be finite/i);
    checked+=a.length+b.length;
  }
  assert(checked>210000,checked);
});
