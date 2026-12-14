import test from 'node:test';
import assert from 'node:assert/strict';
import {
  MAX_TRACK_SECONDS, MAX_TRACKED_MASKS, MAX_TRACK_KEYFRAMES, MAX_TRACK_LOST,
  MAX_PROJECT_KEYFRAMES, addMask, createHistory, createProject, cut, draftMasksAt,
  maskPositionAt, masksAt, outputToSource, setSpeed, split, trackingWarnings, trim,
  updateMask, validateProject,
} from './timeline.mjs';

const key = (t, x, y = 0.4) => ({t, x, y});
const gap = (start, end) => ({start, end});
const rect = (x, y = 0.4) => ({x, y, width: 0.2, height: 0.2});
const base = {...rect(0.3), start: 1, end: 9, kind: 'solid'};
function tracked(keyframes, lost, patch = {}) {
  return {...base, tracking: {keyframes, ...(lost ? {lost} : {})}, ...patch};
}
const project = (...masks) => createProject({duration: 12}, {masks});
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, 'Expected ' + b + ', got ' + a);
function fullCover(guides) {
  assert.equal(guides.length, 1);
  const {x, y, width, height, kind, color} = guides[0];
  assert.deepEqual({x, y, width, height, kind, color},
    {x: 0, y: 0, width: 1, height: 1, kind: 'solid', color: '#000000'});
}

test('static masks remain unchanged; source intervals include start and exclude end', () => {
  const legacy = project(base);
  const saved = JSON.stringify(legacy);
  assert.deepEqual(trackingWarnings(legacy), []);
  assert.equal(maskPositionAt(base, 0.99), null);
  assert.deepEqual(maskPositionAt(base, 1), rect(0.3));
  assert.deepEqual(maskPositionAt(base, 8.999), rect(0.3));
  assert.equal(maskPositionAt(base, 9), null);
  assert.throws(() => maskPositionAt(base, NaN));
  assert.equal(JSON.stringify(validateProject(legacy)), saved);
});

test('linear positions accept a terminal endpoint, hold nearest safe sample and keep constant size', () => {
  const m = tracked([key(2, 0, 0.8), key(5, 0.3, 0.5), key(9, 0.7, 0.1)]);
  const p = project(m);
  assert.deepEqual(maskPositionAt(m, 1), rect(0, 0.8));
  assert.deepEqual(maskPositionAt(m, 5), rect(0.3, 0.5));
  const result = maskPositionAt(m, 7);
  near(result.x, 0.5);
  near(result.y, 0.3);
  assert.equal(result.width, m.width);
  assert.equal(result.height, m.height);
  assert.equal(maskPositionAt(m, 9), null);
  assert.deepEqual(maskPositionAt(tracked([key(1, 0.8)]), 8.99), rect(0.8));
  assert.deepEqual(trackingWarnings(p), []);
  assert.deepEqual(masksAt(p, 5), [{...base, ...rect(0.3, 0.5)}]);
  assert.deepEqual(p.masks, [m]);
});

test('loss is a barrier to interpolation: never use a placeholder, stale position or a future target', () => {
  const m = tracked([
    key(1, 0.2), key(2, 0.3), key(3, 0.8), key(3.99, 0.1), key(4, 0.6), key(8, 0.4),
  ], [gap(3, 4)]);
  const p = project(m);
  assert.deepEqual(maskPositionAt(m, 2.9999), rect(0.3));
  assert.equal(maskPositionAt(m, 3), null);
  assert.equal(maskPositionAt(m, 3.99), null);
  assert.deepEqual(maskPositionAt(m, 4), rect(0.6));
  near(maskPositionAt(m, 6).x, 0.5);
  assert.deepEqual(trackingWarnings(p), [{index: 0, kind: 'solid', start: 3, end: 4}]);
  fullCover(masksAt(p, 3.5));
  fullCover(masksAt(project(base, m, {...base, kind: 'highlight'}), 3.5));
  fullCover(masksAt(project({...m, kind: 'blur'}), 3));
  assert.deepEqual(masksAt(project({...m, kind: 'highlight'}), 3), []);
});

test('entire loss may be represented by adjacent intervals; no-sample islands also fail closed', () => {
  const all = tracked([], [gap(1, 3), gap(3, 9)]);
  const p = project(all);
  for (const t of [1, 2.99, 3, 8.999]) fullCover(draftMasksAt(p, t));
  assert.deepEqual(trackingWarnings(p), [{index: 0, kind: 'solid', start: 1, end: 9}]);
  assert.deepEqual(draftMasksAt(p, 9), []);
  const island = tracked([key(1, 0), key(6, 0.75)], [gap(2, 3), gap(4, 6)]);
  assert.equal(maskPositionAt(island, 3.5), null);
  fullCover(masksAt(project(island), 3.5));
  assert.deepEqual(trackingWarnings(project(island)).map(({start, end}) => [start, end]),
    [[2, 6]]);
  const leading = tracked([key(1, 0), key(5, 0.25)], [gap(1, 3)]);
  assert.deepEqual(maskPositionAt(leading, 3), rect(0.25));
  assert.throws(() => project(tracked([], [gap(1, 2), gap(2.01, 9)])));
});

test('the same tracking resolves across trims, cuts, split rates, zoom and history', () => {
  const m = tracked([key(1, 0.05), key(4, 0.25), key(5, 0.35), key(6, 0.45), key(9, 0.75)], [gap(2, 4)]);
  const p = {...project(m), zooms: [{start: 4, end: 6, scale: 2, x: 0.5, y: 0.5}]};
  const history = createHistory(p);
  history.commit(trim, 1, 9);
  history.commit(cut, 1.5, 3.5);
  history.commit(split, 4.5);
  const edited = history.commit(setSpeed, 3.5, 5.5, 2);
  assert.deepEqual(edited.masks, [m]);
  assert.deepEqual(trackingWarnings(edited), [{index: 0, kind: 'solid', start: 2, end: 4}]);
  assert.deepEqual(trackingWarnings(edited, true), [{index: 0, kind: 'solid', start: 3.5, end: 4}]);
  assert.equal(outputToSource(edited, 0.5), 3.5);
  fullCover(draftMasksAt(edited, 0.5));
  near(draftMasksAt(edited, 0.75)[0].x, 0.25);
  const [active] = draftMasksAt(edited, 1.25);
  near(active.x, 0.2);
  near(active.width, 0.4);
  assert.deepEqual(trackingWarnings(history.commit(cut, 3.5, 4), true), []);
  fullCover(draftMasksAt(history.undo(), 0.5));
  near(draftMasksAt(history.redo(), 0.5)[0].x, 0.25);
});

test('warnings keep source indices, chronological order and surviving fractions only', () => {
  const a = tracked([key(1, 0), key(9, 0.3)], [gap(4, 7)]);
  const b = tracked([key(1, 0), key(9, 0.1)], [gap(2, 5)], {kind: 'highlight'});
  const p = setSpeed(cut(project(base, a, b), 4.5, 6), 2.5, 3.5, 2);
  assert.deepEqual(trackingWarnings(p, true), [
    {index: 2, kind: 'highlight', start: 2, end: 4.5},
    {index: 1, kind: 'solid', start: 4, end: 4.5},
    {index: 1, kind: 'solid', start: 6, end: 7},
  ]);
});

test('changing the seed clears motion; restyling, no-op geometry and explicit replacement preserve it', () => {
  const m = tracked([key(1, 0.2), key(5, 0.4)]);
  const p = project(m);
  for (const patch of [{kind: 'blur'}, {color: '#123abc'}, {strength: 0.7}, {x: m.x}]) {
    assert.deepEqual(updateMask(p, 0, patch).masks[0].tracking, m.tracking);
  }
  for (const patch of [{width: 0.1}, {height: 0.1}, {x: 0.1}, {y: 0}, {start: 2}, {end: 4}, {tracking: undefined}]) {
    assert.ok(!('tracking' in updateMask(p, 0, patch).masks[0]));
  }
  const replacement = {keyframes: [key(2.5, 0.22)]};
  assert.deepEqual(updateMask(p, 0, {start: 2, tracking: replacement}).masks[0].tracking, replacement);
  assert.deepEqual(p.masks[0].tracking, m.tracking);
});

test('malformed samples, geometry and ambiguous loss intervals are rejected', () => {
  const keyframes = [key(1, 0.1)];
  for (const tracking of [
    null, false, [], {}, {keyframes: null}, {keyframes: []}, {keyframes: [null]},
    {keyframes: [key(1, 0), key(1, 0.1)]}, {keyframes: [key(2, 0), key(1, 0.1)]},
    {keyframes: [key(0.999, 0)]}, {keyframes: [key(9.1, 0)]}, {keyframes: [key(5, 0.801)]},
    {keyframes: [key(4, 0.1, -0.001)]}, {keyframes: [key(3, Infinity)]}, {keyframes: [key('1', 0.2)]},
    {keyframes, lost: null}, {keyframes, lost: {}}, {keyframes, lost: [null]},
    {keyframes, lost: [gap(0, 2)]}, {keyframes, lost: [gap(3, 10)]}, {keyframes, lost: [gap(3, 3)]},
    {keyframes, lost: [gap(5, 6), gap(3, 4)]}, {keyframes, lost: [gap(1, 3), gap(2, 4)]},
  ]) assert.throws(() => project({...base, tracking}), TypeError);
});

test('enforce duration, frame, loss, track and global caps independently', () => {
  const dense = count => tracked(Array.from({length: count}, (_, i) => key(1 + i / count, 0.2)));
  const long = {...dense(1), end: 1 + MAX_TRACK_SECONDS};
  assert.doesNotThrow(() => createProject({duration: 200}, {masks: [long]}));
  assert.throws(() => createProject({duration: 200}, {masks: [{...long, end: long.end + 0.1}]}));
  assert.doesNotThrow(() => createProject({duration: 200}, {masks: [{...base, end: 200}]}));
  assert.throws(() => project(dense(MAX_TRACK_KEYFRAMES + 1)));
  const manyGaps = Array.from({length: MAX_TRACK_LOST + 1}, (_, i) => gap(1 + i / 1000, 1 + (i + 0.5) / 1000));
  assert.doesNotThrow(() => project(tracked([key(1, 0)], manyGaps.slice(0, MAX_TRACK_LOST))));
  assert.throws(() => project(tracked([key(1, 0)], manyGaps)));
  const many = project(...Array.from({length: MAX_TRACKED_MASKS}, () => dense(1)));
  assert.throws(() => addMask(many, dense(1)));
  assert.doesNotThrow(() => addMask(many, base));
  const track = dense(MAX_TRACK_KEYFRAMES);
  const maximum = project(track, track, track, dense(MAX_PROJECT_KEYFRAMES - 3 * MAX_TRACK_KEYFRAMES));
  assert.throws(() => addMask(maximum, dense(1)), /18001/);
});

test('undo shares unchanged frozen paths but still detects a path-only change and isolates mutable inputs', () => {
  const p = project(base, tracked([key(1, 0.25), key(9, 0.65)]));
  const h = createHistory(p);
  const first = h.current.masks[1].tracking;
  assert.throws(() => { first.keyframes[0].x = 0.3; });
  const copy = h.commit(JSON.parse(JSON.stringify(p)));
  assert.equal(copy.masks[1].tracking, first);
  assert.equal(h.canUndo, false);
  p.masks[1].tracking.keyframes[0].x = 0.4;
  assert.equal(first.keyframes[0].x, 0.25);
  const second = h.commit(p).masks[1].tracking;
  assert.notEqual(second, first);
  assert.equal(second.keyframes[0].x, 0.4);
  assert.equal(h.commit(trim, 2, 7).masks[1].tracking, second);
  assert.equal(h.undo().masks[1].tracking, second);
  assert.equal(h.undo().masks[1].tracking, first);
  assert.equal(h.redo().masks[1].tracking, second);
});
