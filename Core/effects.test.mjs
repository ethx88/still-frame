import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_STYLE, MASK_DEFAULTS, MAX_MASKS, addMask, createHistory, createProject, cut, draftMasksAt,
  masksAt, outputDuration, removeMask, setSpeed, setStyle, split, trim, updateMask, validateProject,
} from './timeline.mjs';

function project() { return createProject({duration: 10}); }
function mask(overrides = {}) {
  return {start: 1.5, end: 5.5, x: 0.15, y: 0.25, width: 0.5, height: 0.1, kind: 'blur', ...overrides};
}
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, 'Expected ' + b + ', received ' + a);

test('legacy project needs no migration and retains its exact JSON on load', () => {
  const old = {
    duration: 10, screen: 'screen.mov', style: {showCamera: false, padding: 0.21},
    segments: [{start: 2, end: 9, rate: 2}], captions: [], zooms: [],
  };
  const original = JSON.stringify(old);
  assert.equal(validateProject(old), old);
  assert.deepEqual(masksAt(old, 4), []);
  assert.deepEqual(draftMasksAt(old, 1), []);
  const h = createHistory(old);
  const next = h.commit(addMask, mask());
  assert.equal(next.style.showCamera, false);
  assert.equal(next.masks.length, 1);
  assert.equal(JSON.stringify(h.undo()), original);
  assert.equal(JSON.stringify(old), original);
  assert.deepEqual(project().masks, []);
  assert.equal(DEFAULT_STYLE.backgroundGradient, null);
  assert.equal(DEFAULT_STYLE.shadow, true);
  assert.equal(DEFAULT_STYLE.effect, 'none');
  assert.equal(DEFAULT_STYLE.borderWidth, 0);
  assert.equal(DEFAULT_STYLE.cameraShape, 'circle');
  assert.equal(DEFAULT_STYLE.cameraBorderWidth, 0);
  assert.equal(DEFAULT_STYLE.cameraAvoidClicks, false);
  assert.equal(DEFAULT_STYLE.normalizeAudio, false);
  assert.equal(DEFAULT_STYLE.micNoiseReduction, false);
  assert.equal(DEFAULT_STYLE.clickColor, '#3CC8FF');
  assert.equal(MASK_DEFAULTS.strength, 0.7);
});

test('frame, pointer, camera and audio edits round-trip without disturbing other fields', () => {
  const p = {...project(), title: 'Bản ghi thử', extra: {retain: true}};
  const patch = {
    backgroundGradient: '#b3A4CB', borderWidth: 64, borderColor: '#c0ffee', shadow: false,
    effect: 'warm', clickColor: '#123456', cameraShape: 'rounded', cameraBorderWidth: 32,
    cameraBorderColor: '#FFFFFF', cameraAvoidClicks: true, micNoiseReduction: true, normalizeAudio: true,
  };
  const h = createHistory(p);
  const next = h.commit(setStyle, patch);
  assert.deepEqual(validateProject(JSON.parse(JSON.stringify(next))), {...p, style: {...p.style, ...patch}});
  assert.deepEqual(h.undo(), p);
  assert.deepEqual(h.redo(), next);
  const changed = h.commit(setStyle, {backgroundGradient: null, effect: 'mono', cameraShape: 'square'});
  assert.equal(changed.style.backgroundGradient, null);
  assert.equal(changed.style.cameraShape, 'square');
  assert.equal(changed.style.effect, 'mono');
  assert.equal(changed.style.cameraAvoidClicks, true);
  assert.equal(p.style.cameraAvoidClicks, false);
});

test('style fields reject invalid colors, out-of-range widths, loose booleans and unknown enums', () => {
  const p = project();
  for (const patch of [
    {backgroundGradient: 'unset'}, {borderColor: null}, {cameraBorderColor: '#FFFF'},
    {clickColor: 'FF0000'}, {borderWidth: NaN}, {borderWidth: 64.1}, {borderWidth: -1},
    {cameraBorderWidth: 32.01}, {cameraBorderWidth: -1}, {effect: 'contrast'},
    {cameraShape: 'star'}, {shadow: 1}, {cameraAvoidClicks: null},
    {normalizeAudio: 'false'}, {micNoiseReduction: 0}, null, [],
  ]) assert.throws(() => setStyle(p, patch), TypeError);
  assert.throws(() => createProject({duration: 10}, {style: 'red'}), TypeError);
});

test('mask validation accepts edges and overlaps but not empty, overflowing or invalid rectangles', () => {
  const p = project();
  const full = mask({x: 0, y: 0, width: 1, height: 1, kind: 'solid', color: '#111827', strength: 0});
  const corner = mask({x: 0.7, y: 0.75, width: 0.3000000000000001, height: 0.25, kind: 'highlight', strength: 1});
  const next = addMask(addMask(p, full), corner);
  assert.deepEqual(masksAt(next, 1.5), [full, corner]);
  assert.deepEqual(masksAt(next, 5.5), []);
  assert.deepEqual(p.masks, []);
  for (const patch of [
    {start: -1}, {end: 11}, {end: 1.5}, {x: -0.01}, {x: 1, width: 1e-11},
    {y: 1}, {width: 0}, {height: 0}, {width: 0.86}, {height: 0.751},
    {height: 1.1}, {height: null}, {x: NaN}, {width: '0.1'}, {y: Infinity},
    {strength: 1.1}, {strength: -0.1}, {strength: null}, {color: '#ffe'}, {color: 'red'}, {kind: 'other'},
  ]) assert.throws(() => addMask(p, mask(patch)), TypeError);
  for (const masks of [null, {}, [null], [0]]) assert.throws(() => validateProject({...p, masks}), TypeError);
});

test('mask editor is non-destructive and failed operations leave undo and redo intact', () => {
  const h = createHistory(project());
  const original = mask();
  const first = h.commit(addMask, original);
  original.x = 0;
  assert.equal(first.masks[0].x, 0.15);
  const second = h.commit(updateMask, 0, {kind: 'solid', color: '#8933ff', end: 5});
  assert.equal(second.masks[0].kind, 'solid');
  assert.equal(second.masks[0].end, 5);
  assert.equal(first.masks[0].kind, 'blur');
  assert.deepEqual(h.commit(removeMask, 0).masks, []);
  assert.deepEqual(h.undo(), second);
  for (const index of [-1, 1, 0.5, '0', NaN]) assert.throws(() => h.commit(removeMask, index));
  assert.throws(() => h.commit(updateMask, 0, {height: -1}));
  assert.throws(() => h.commit(updateMask, 0, null));
  assert.deepEqual(h.current, second);
  assert.equal(h.canRedo, true);
  assert.deepEqual(h.redo().masks, []);
});

test('bound mask count before composing a draft, including imported timelines', () => {
  const p = {...project(), masks: Array.from({length: MAX_MASKS}, () => mask())};
  assert.equal(validateProject(p).masks.length, 64);
  assert.throws(() => addMask(p, mask()), /at most 64/);
  assert.throws(() => validateProject({...p, masks: [...p.masks, mask()]}), /at most 64/);
  assert.equal(addMask(removeMask(p, 0), mask()).masks.length, MAX_MASKS);
});

test('draft mask times survive cuts, speed changes and undo without shifting source annotations', () => {
  const across = mask();
  const inside = mask({kind: 'solid', start: 3, end: 3.5});
  const h = createHistory(createProject({duration: 10}, {masks: [across, inside]}));
  h.commit(trim, 1, 7);
  h.commit(cut, 2, 4);
  h.commit(split, 5);
  const p = h.commit(setSpeed, 4, 5, 2);
  assert.equal(outputDuration(p), 3.5);
  assert.deepEqual(p.masks, [across, inside]);
  assert.deepEqual(masksAt(p, 3.25), [across, inside]);
  for (const t of [-1, 0, 0.49, 2, 3.5, 8]) assert.deepEqual(draftMasksAt(p, t), []);
  for (const t of [0.5, 0.99, 1, 1.49, 1.5, 1.99]) {
    assert.deepEqual(draftMasksAt(p, t).map(m => m.kind), ['blur']);
  }
  assert.equal(draftMasksAt(h.undo(), 2).length, 1);
  assert.equal(draftMasksAt(h.redo(), 2).length, 0);
});

test('draft mask geometry follows zoom and clips to its viewport, before frame padding', () => {
  const partial = mask({x: 0.4, y: 0.4, width: 0.3, height: 0.4, kind: 'highlight'});
  const outside = mask({x: 0.6, y: 0.1, width: 0.2, height: 0.1, kind: 'solid'});
  const p = createProject({duration: 10}, {
    zooms: [{start: 2, end: 4, scale: 2, x: 0, y: 1}],
    masks: [partial, outside], style: {padding: 0.4, borderWidth: 20},
  });
  assert.equal(draftMasksAt(p, 1.75).length, 2);
  const rects = draftMasksAt(p, 3);
  assert.equal(rects.length, 1);
  near(rects[0].x, 0.8);
  near(rects[0].width, 0.2);
  near(rects[0].y, 0);
  near(rects[0].height, 0.6);
  assert.equal(draftMasksAt(p, 4).length, 2);
  assert.deepEqual(masksAt(p, 3), [partial, outside]);
});
