// Portable ESM: shared by the local bridge and the editor. Times here always
// refer to the original recording, except APIs explicitly labeled "output".
export const DEFAULT_STYLE = Object.freeze({
  background: '#19253D', padding: 0.08, cornerRadius: 16, aspect: '16:9',
  backgroundGradient: null, borderWidth: 0, borderColor: '#FFFFFF', shadow: true,
  effect: 'none', showCursor: true, showClicks: true, cursorScale: 1,
  cursorSmoothing: 0.45, clickColor: '#3CC8FF',
  showCamera: true, cameraScale: 0.23, cameraPosition: 'bottom-right',
  mirrorCamera: true, cameraShape: 'circle', cameraAvoidClicks: false,
  cameraBorderWidth: 0, cameraBorderColor: '#FFFFFF',
  systemVolume: 1, micVolume: 1, micNoiseReduction: false, normalizeAudio: false,
});
export const MASK_DEFAULTS = Object.freeze({
  strength: 0.7, solid: '#111827', highlight: '#FBBF24',
});
// Keep the number of simultaneous FFmpeg layers and editor guides bounded.
export const MAX_MASKS = 64;
export const MAX_TRACK_SECONDS = 99;
export const MAX_TRACKED_MASKS = 8;
export const MAX_TRACK_KEYFRAMES = 6000;
export const MAX_TRACK_LOST = 3000;
export const MAX_PROJECT_KEYFRAMES = 18001;

const clamp = (x, lo, hi) => Math.max(lo, Math.min(x, hi));
const unit = n => Number.isFinite(n) && n >= 0 && n <= 1;
const validRecord = obj => obj !== null && typeof obj === 'object' && !Array.isArray(obj);
function check(ok, reason) {
  if (!ok) throw new TypeError(reason);
}
// Avoid building error strings for every successful numeric check. Keep
// coercion order for non-number bounds supplied by direct JS callers.
function number(n, lo, hi, label) {
  const ok = Number.isFinite(n) && n >= lo && n <= hi;
  if (ok && typeof lo === 'number' && typeof hi === 'number') return;
  check(ok, label + ' must be a finite number in [' + lo + ', ' + hi + '].');
}
function durationOf(obj) {
  check(validRecord(obj) && Number.isFinite(obj.duration) && obj.duration > 0,
    'Recording duration must be a positive number of seconds.');
  return obj.duration;
}
function span(start, end, duration, name) {
  const ok = Number.isFinite(start) && Number.isFinite(end) && 0 <= start && start < end && end <= duration;
  if (ok && typeof duration === 'number') return;
  check(ok, name + ' must have 0 ≤ start < end ≤ ' + duration + '.');
}
function color(value, label) {
  check(typeof value === 'string' && /^#[a-fA-F0-9]{6}$/.test(value),
    label + ' must be a #RRGGBB color.');
}
function validateStyle(style) {
  check(validRecord(style), 'Expected an object for style.');
  for (const key of ['background', 'borderColor', 'cameraBorderColor', 'clickColor']) {
    if (style[key] !== undefined) color(style[key], 'style.' + key);
  }
  if (style.backgroundGradient != null) color(style.backgroundGradient, 'style.backgroundGradient');
  if (style.aspect !== undefined) {
    check(typeof style.aspect === 'string' &&
      /^(?:source|original|auto|[1-9]\d{0,4}:[1-9]\d{0,4})$/.test(style.aspect),
    'Use a positive aspect ratio like 16:9 or source.');
  }
  for (const [key, min, max] of [
    ['padding', 0, 0.45], ['cornerRadius', 0, 4096], ['cursorScale', 0.1, 5],
    ['cursorSmoothing', 0, 1], ['cameraScale', 0.05, 1],
    ['borderWidth', 0, 64], ['cameraBorderWidth', 0, 32],
    ['systemVolume', 0, 2], ['micVolume', 0, 2],
  ]) {
    if (style[key] !== undefined) number(style[key], min, max, 'style.' + key);
  }
  for (const key of ['showCursor', 'showCamera', 'showClicks', 'mirrorCamera',
    'shadow', 'cameraAvoidClicks', 'micNoiseReduction', 'normalizeAudio']) {
    check(style[key] === undefined || typeof style[key] === 'boolean', 'style.' + key + ' must be boolean.');
  }
  if (style.cameraPosition !== undefined) {
    check(['top-left', 'top-right', 'bottom-left', 'bottom-right'].includes(style.cameraPosition),
      'Choose a corner for cameraPosition.');
  }
  if (style.cameraShape !== undefined) {
    check(['circle', 'rounded', 'square'].includes(style.cameraShape), 'Unsupported camera shape.');
  }
  if (style.effect !== undefined) {
    check(['none', 'mono', 'warm'].includes(style.effect), 'Unsupported video effect.');
  }
}
function validateRectangle(x, y, width, height) {
  // Match the renderer's rounding tolerance for a rectangle touching an edge.
  for (const [origin, size] of [[x, width], [y, height]]) {
    check(unit(origin) && origin < 1 && unit(size) && size > 0 &&
      origin + size > origin && origin + size <= 1 + 1e-9,
    'Mask must be a positive rectangle inside the source video.');
  }
}
function validateTracking(mask) {
  check(validRecord(mask.tracking), 'Mask tracking must be an object.');
  check(mask.end - mask.start <= MAX_TRACK_SECONDS, 'Track at most ' + MAX_TRACK_SECONDS + ' seconds per mask.');
  const {keyframes, lost = []} = mask.tracking;
  check(Array.isArray(keyframes) && keyframes.length <= MAX_TRACK_KEYFRAMES,
    'Expected up to ' + MAX_TRACK_KEYFRAMES + ' keyframes per mask.');
  check(Array.isArray(lost) && lost.length <= MAX_TRACK_LOST,
    'Expected up to ' + MAX_TRACK_LOST + ' lost intervals per mask.');
  let previous = -Infinity;
  for (const key of keyframes) {
    check(validRecord(key), 'Expected a tracking keyframe.');
    number(key.t, mask.start, mask.end, 'Keyframe time');
    check(key.t > previous, 'Keyframe times must be strictly increasing.');
    validateRectangle(key.x, key.y, mask.width, mask.height);
    previous = key.t;
  }
  let lastEnd = mask.start, noGaps = true;
  for (const gap of lost) {
    check(validRecord(gap), 'Expected a lost interval.');
    span(gap.start, gap.end, mask.end, 'Lost interval');
    check(gap.start >= lastEnd, 'Lost intervals must be ordered, disjoint and inside the mask.');
    if (gap.start > lastEnd) noGaps = false;
    lastEnd = gap.end;
  }
  check(keyframes.length || (noGaps && lastEnd === mask.end),
    'Tracking needs at least one sample unless the entire mask interval is lost.');
}
function validateMask(mask) {
  check(['blur', 'solid', 'highlight'].includes(mask.kind), 'Unsupported mask kind.');
  validateRectangle(mask.x, mask.y, mask.width, mask.height);
  if (mask.strength !== undefined) number(mask.strength, 0, 1, 'Mask strength');
  if (mask.color !== undefined) color(mask.color, 'Mask color');
  if (mask.tracking !== undefined) validateTracking(mask);
}
/** Check a serializable project. Does not mutate, normalize, or access files. */
export function validateProject(p) {
  const duration = durationOf(p);
  for (const field of ['screen', 'camera', 'mic', 'events']) {
    const asset = p[field];
    if (field !== 'screen' && asset == null) continue;
    check(typeof asset === 'string' && asset.trim() && !/[\x00-\x1f\\:]/.test(asset) &&
      asset.split('/').every(part => part !== '' && part !== '.' && part !== '..'),
    field + ' must be a relative file path inside the project.');
  }
  check(Array.isArray(p.segments) && p.segments.length > 0, 'Keep at least one video segment.');
  let previousEnd = 0;
  for (const segment of p.segments) {
    check(validRecord(segment), 'Expected a video segment.');
    span(segment.start, segment.end, duration, 'Segment');
    check(segment.start >= previousEnd, 'Video segments must be ordered and cannot overlap.');
    number(segment.rate, 0.125, 16, 'Speed');
    previousEnd = segment.end;
  }
  const playback = outputDuration(p);
  check(Number.isFinite(playback) && playback > 0, 'Invalid playback duration.');
  if (p.style !== undefined) validateStyle(p.style);
  let tracks = 0, samples = 0;
  for (const type of ['zooms', 'captions', 'masks']) {
    if (p[type] === undefined) continue;
    check(Array.isArray(p[type]), type + ' must be an array.');
    if (type === 'masks') check(p.masks.length <= MAX_MASKS, 'Keep at most ' + MAX_MASKS + ' masks per project.');
    for (const clip of p[type]) {
      if (!validRecord(clip)) throw new TypeError('Expected an object in ' + type + '.');
      span(clip.start, clip.end, duration, type);
      if (type === 'zooms') {
        check(unit(clip.x) && unit(clip.y), 'Zoom x/y must lie in [0, 1].');
        number(clip.scale, 1, 8, 'Zoom');
      } else if (type === 'masks') {
        validateMask(clip);
        if (clip.tracking) {
          tracks++;
          samples += clip.tracking.keyframes.length;
          check(tracks <= MAX_TRACKED_MASKS, 'Track at most ' + MAX_TRACKED_MASKS + ' masks per project.');
          check(samples <= MAX_PROJECT_KEYFRAMES, 'Keep at most ' + MAX_PROJECT_KEYFRAMES + ' tracking samples per project.');
        }
      } else {
        check(typeof clip.text === 'string' && !!clip.text.trim() && !clip.text.includes('\0'),
          'Caption text cannot be empty or contain NUL.');
      }
    }
  }
  return p;
}

// Combine neighboring clips, even if split or played at different speeds. Only
// an actual gap in the source should break a click cluster or clip its easing.
function keptRanges(segments, duration) {
  if (segments === undefined) return [{start: 0, end: duration}];
  check(Array.isArray(segments), 'Expected an array of kept ranges.');
  const ranges = [];
  for (const segment of segments) {
    check(validRecord(segment), 'Expected a kept range.');
    const {start, end} = segment;
    span(start, end, duration, 'Kept range');
    const last = ranges[ranges.length - 1];
    check(!last || start >= last.end, 'Kept ranges must be ordered and cannot overlap.');
    if (last && start === last.end) last.end = end;
    else ranges.push({start, end});
  }
  return ranges;
}

/**
 * Infer non-overlapping zooms from actual clicks (not pointer motion). Bound the
 * whole cluster, not just adjacent pairs: slow drift must not pull the first
 * click out of frame. Invalid event samples never prevent recovering a video.
 */
export function autoZooms(recording, options = {}) {
  const duration = durationOf(recording);
  const {scale = 1.75, lead = 0.35, hold = 1.5, mergeGap = 1.5, radius = 0.22} = options;
  number(scale, 1, 8, 'Zoom');
  number(lead, 0, 60, 'Lead');
  number(hold, 0, 60, 'Hold');
  number(mergeGap, 0, 60, 'Merge gap');
  number(radius, 0, 1, 'Cluster radius');
  check(lead + hold > 0, 'Zoom length must be positive.');
  const ranges = keptRanges(options.segments, duration);
  if (recording.events == null) return [];
  check(Array.isArray(recording.events), 'Expected an events array.');
  const clicks = recording.events.filter(e => e && e.kind === 'click' && unit(e.x) && unit(e.y) &&
    Number.isFinite(e.t) && e.t >= 0 && e.t <= duration).sort((a, b) => a.t - b.t);
  const groups = [];
  const maxSpan = Math.min(radius, 0.8 / scale);
  let rangeIndex = 0;
  for (const {t, x, y} of clicks) {
    while (ranges[rangeIndex] && t >= ranges[rangeIndex].end && ranges[rangeIndex].end < duration) {
      ++rangeIndex;
    }
    const range = ranges[rangeIndex];
    if (!range) break;
    if (t < range.start) continue;
    const group = groups[groups.length - 1];
    if (group && group.range === range && t - group.last <= mergeGap &&
        Math.max(group.right, x) - Math.min(group.left, x) <= maxSpan &&
        Math.max(group.bottom, y) - Math.min(group.top, y) <= maxSpan) {
      group.last = t;
      group.left = Math.min(group.left, x);
      group.right = Math.max(group.right, x);
      group.top = Math.min(group.top, y);
      group.bottom = Math.max(group.bottom, y);
    } else {
      groups.push({first: t, last: t, left: x, right: x, top: y, bottom: y, range});
    }
  }
  const result = [];
  for (let i = 0; i < groups.length; ++i) {
    const g = groups[i];
    let start = Math.max(g.range.start, g.first - lead);
    let end = Math.min(g.range.end, g.last + hold);
    // At a rapid jump between far-apart targets, split the overlapping hold
    // and lead at a time between the two clicks.
    const previous = groups[i - 1], next = groups[i + 1];
    if (previous && previous.range === g.range && previous.last + hold > start) {
      start = clamp(previous.last + (g.first - previous.last) / 2, start, previous.last + hold);
    }
    if (next && next.range === g.range && next.first - lead < end) {
      end = clamp(g.last + (next.first - g.last) / 2, next.first - lead, end);
    }
    if (end > start) result.push({
      start, end, x: (g.left + g.right) / 2, y: (g.top + g.bottom) / 2, scale,
    });
  }
  return result;
}

/** Build an editable project. A duration-only document also supports imported media. */
export function createProject(recording, options = {}) {
  const duration = durationOf(recording);
  const {autoZoom = true, zoomOptions = {}, style = {}, ...overrides} = options;
  check(validRecord(style), 'Expected an object for style.');
  return validateProject({
    screen: 'screen.mov',
    ...(Array.isArray(recording.events) ? {events: 'events.json'} : {}),
    segments: [{start: 0, end: duration, rate: 1}],
    zooms: autoZoom && overrides.zooms === undefined
      ? autoZooms(recording, {segments: overrides.segments, ...zoomOptions}) : [],
    captions: [],
    masks: [],
    ...overrides,
    duration,
    style: {...DEFAULT_STYLE, ...style},
  });
}

/** Seconds in the exported video. */
export function outputDuration(project) {
  return project.segments.reduce((total, s) => total + (s.end - s.start) / s.rate, 0);
}
/** A source point inside a cut has no output time; the final endpoint is seekable. */
export function sourceToOutput(project, t) {
  if (!Number.isFinite(t)) return null;
  let cursor = 0;
  const segments = project.segments;
  for (const s of segments) {
    if (t < s.start) return null;
    if (t < s.end) return cursor + (t - s.start) / s.rate;
    cursor += (s.end - s.start) / s.rate;
  }
  return t === segments[segments.length - 1].end ? cursor : null;
}
/** At a cut, seek forward to the next kept source frame. Clamp for player jitter. */
export function outputToSource(project, t) {
  check(Number.isFinite(t), 'Playback time must be finite.');
  let cursor = 0;
  const segments = project.segments;
  // A decimal seek to 0.3 must land on the same side of a cut as 0.1 + 0.2.
  const tolerance = 4 * Number.EPSILON * Math.max(1, Math.abs(t));
  for (const s of segments) {
    const next = cursor + (s.end - s.start) / s.rate;
    if (t <= cursor + tolerance) return s.start;
    if (t < next - tolerance) return clamp(s.start + (t - cursor) * s.rate, s.start, s.end);
    cursor = next;
  }
  return segments[segments.length - 1].end;
}

// Small timelines stay on their existing scan; the lookup overhead is
// justified only once an editor has several dozen cuts.
export const PLAYBACK_INDEX_MIN_SEGMENTS = 64;

/** A playback-only index for one immutable, validated segment snapshot. */
export function buildPlaybackIndex(segments) {
  const snapshot = {segments};
  if (segments.length < PLAYBACK_INDEX_MIN_SEGMENTS) {
    // Short timelines are cheaper to scan and do not need an index.
    return {
      duration: outputDuration(snapshot),
      toOutput(t) { return sourceToOutput(snapshot,t); },
      toSource(t) { return outputToSource(snapshot,t); },
    };
  }
  const count=segments.length;
  const startClock=new Float64Array(count+1);
  // Sum from left to right exactly as the reference scan, even for decimals.
  for (let i=0;i<count;i++) {
    const s=segments[i];
    startClock[i+1]=startClock[i]+(s.end-s.start)/s.rate;
  }
  return {
    duration:startClock[count],
    toOutput(t) {
      if (!Number.isFinite(t)) return null;
      let lo=0, hi=count;
      while (lo<hi) {
        const m=(lo+hi)>>>1;
        if (t<segments[m].end) hi=m; else lo=m+1;
      }
      const s=segments[lo];
      if (!s) return t===segments[count-1].end ? startClock[count] : null;
      return t<s.start ? null : startClock[lo]+(t-s.start)/s.rate;
    },
    toSource(t) {
      check(Number.isFinite(t), 'Playback time must be finite.');
      const tolerance=4*Number.EPSILON*Math.max(1,Math.abs(t));
      let lo=0, hi=count;
      while (lo<hi) {
        const m=(lo+hi)>>>1;
        // Both original predicates are monotone; don't rearrange the
        // epsilon expressions or skip the cursor-side rule at a boundary.
        if (t<=startClock[m]+tolerance || t<startClock[m+1]-tolerance) hi=m;
        else lo=m+1;
      }
      if (lo===count) return segments[count-1].end;
      const s=segments[lo], cursor=startClock[lo];
      if (t<=cursor+tolerance) return s.start;
      return clamp(s.start+(t-cursor)*s.rate,s.start,s.end);
    },
  };
}

/** Evaluate a zoom at source time. Clamp the focus so the crop never leaves the recording. */
export function zoomAt(project, t) {
  const zoom = (project.zooms || []).find(z => z.start <= t && t < z.end);
  if (!zoom) return {x: 0.5, y: 0.5, scale: 1};
  const ramp = Math.min(0.35, (zoom.end - zoom.start) / 2);
  const u = clamp(Math.min(t - zoom.start, zoom.end - t) / ramp, 0, 1);
  const scale = 1 + (zoom.scale - 1) * u * u * (3 - 2 * u);
  const half = 0.5 / scale;
  return {x: clamp(zoom.x, half, 1 - half), y: clamp(zoom.y, half, 1 - half), scale};
}

/** Patch only the supplied style keys. Legacy projects keep their sparse shape. */
export function setStyle(project, patch) {
  check(validRecord(patch), 'Expected a style patch.');
  return validateProject({...project, style: {...project.style, ...patch}});
}

// Masks use source seconds and the raw image rectangle, not the padded canvas.
// The original JSON is never rewritten when a user trims, cuts or changes speed.
export function addMask(project, mask) {
  check(validRecord(mask), 'Expected a mask.');
  return validateProject({...project, masks: [...(project.masks ?? []), {...mask}]});
}
function maskList(project, index) {
  check(Array.isArray(project.masks) && Number.isInteger(index) &&
    index >= 0 && index < project.masks.length, 'Select an existing mask.');
  return project.masks.slice();
}
export function updateMask(project, index, patch) {
  const masks = maskList(project, index);
  check(validRecord(patch), 'Expected a mask patch.');
  const previous = masks[index], next = {...previous, ...patch};
  // Reframing or retiming a seed invalidates its old motion estimate.
  // Recoloring it, changing its kind, or editing the video timeline does not.
  const changed = ['x', 'y', 'width', 'height', 'start', 'end'].some(key => next[key] !== previous[key]);
  if (next.tracking === undefined || (changed && next.tracking === previous.tracking)) {
    delete next.tracking;
  }
  masks[index] = next;
  return validateProject({...project, masks});
}
export function removeMask(project, index) {
  const masks = maskList(project, index);
  masks.splice(index, 1);
  return validateProject({...project, masks});
}
// Index of the first entry strictly after the playhead. Tracking data is
// validated once on load/edit; seeking must not rescan thousands of samples.
function afterTime(items, field, t) {
  let left = 0, right = items.length;
  while (left < right) {
    const mid = (left + right) >>> 1;
    if (items[mid][field] <= t) left = mid + 1;
    else right = mid;
  }
  return left;
}

/** Resolve a source-space rectangle. Lost intervals are half-open barriers:
 * never interpolate to a placeholder in a gap or beyond a loss of lock. */
export function maskPositionAt(mask, t) {
  check(Number.isFinite(t), 'Source time must be finite.');
  if (t < mask.start || t >= mask.end) return null;
  const {x, y, width, height, tracking} = mask;
  if (!tracking) return {x, y, width, height};
  const {keyframes, lost = []} = tracking;
  const gap = afterTime(lost, 'start', t);
  const earliest = lost[gap - 1]?.end ?? mask.start;
  if (t < earliest) return null;
  const before = lost[gap]?.start ?? Infinity;
  const pivot = afterTime(keyframes, 't', t);
  const a = keyframes[pivot - 1]?.t >= earliest ? keyframes[pivot - 1] : null;
  const b = keyframes[pivot]?.t < before ? keyframes[pivot] : null;
  if (!a && !b) return null;
  if (!a || !b) {
    const single = a || b;
    return {x: single.x, y: single.y, width, height};
  }
  const f = (t - a.t) / (b.t - a.t);
  return {x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, width, height};
}

/** Report explicit losses and any interval with no usable samples of its own.
 * Source time and original mask indices let the editor jump to the right item.
 * For an export check, keptOnly clips these ranges to surviving source footage. */
export function trackingWarnings(project, keptOnly = false) {
  const ranges = keptOnly && project.segments ? keptRanges(project.segments, project.duration ?? Infinity) : null;
  const warnings = [];
  for (const [index, mask] of (project.masks ?? []).entries()) {
    if (!mask.tracking) continue;
    const kind = mask.kind;
    let rangeIndex = 0;
    function append(start, end) {
      // One warning per uninterrupted loss, even if the tracker split it
      // into adjacent gaps or an unsampled interval joins two gaps.
      const last = warnings[warnings.length - 1];
      if (last?.index === index && last.end === start) last.end = end;
      else warnings.push({index, kind, start, end});
    }
    function warn(start, end) {
      if (!ranges) {
        append(start, end);
        return;
      }
      while (ranges[rangeIndex]?.end <= start) ++rangeIndex;
      for (let i = rangeIndex; i < ranges.length && ranges[i].start < end; ++i) {
        append(Math.max(start, ranges[i].start), Math.min(end, ranges[i].end));
      }
    }
    let t = mask.start;
    for (const gap of mask.tracking.lost ?? []) {
      if (t < gap.start && !maskPositionAt(mask, t)) warn(t, gap.start);
      warn(gap.start, gap.end);
      t = gap.end;
    }
    if (t < mask.end && !maskPositionAt(mask, t)) warn(t, mask.end);
  }
  return warnings.sort((a, b) => a.start - b.start || a.index - b.index);
}

/** Raw source guides, even when the matching frames have been cut from the draft.
 * Lost redactions cover the entire screen; lost highlights disappear. */
export function masksAt(project, sourceSeconds) {
  check(Number.isFinite(sourceSeconds), 'Source time must be finite.');
  const guides = [];
  for (const mask of project.masks ?? []) {
    if (sourceSeconds < mask.start || sourceSeconds >= mask.end) continue;
    if (!mask.tracking) {
      guides.push(mask);
      continue;
    }
    const rect = maskPositionAt(mask, sourceSeconds);
    const {tracking, ...guide} = mask;
    if (rect) guides.push({...guide, ...rect});
    else if (mask.kind !== 'highlight') {
      return [{...guide, kind: 'solid', color: '#000000', strength: 1, x: 0, y: 0, width: 1, height: 1}];
    }
  }
  return guides;
}
/** Map active rectangles into the zoomed screen image, before padding and camera.
 * Returned rectangles are for drawing guides only, never persisted as edits. */
export function draftMasksAt(project, outputSeconds) {
  check(Number.isFinite(outputSeconds), 'Playback time must be finite.');
  if (outputSeconds < 0 || outputSeconds >= outputDuration(project)) return [];
  const t = outputToSource(project, outputSeconds);
  const {x, y, scale} = zoomAt(project, t);
  const projectAxis = (p, center) => clamp((p - center) * scale + 0.5, 0, 1);
  const visible = [];
  for (const mask of masksAt(project, t)) {
    const left = projectAxis(mask.x, x), right = projectAxis(mask.x + mask.width, x);
    const top = projectAxis(mask.y, y), bottom = projectAxis(mask.y + mask.height, y);
    if (right > left && bottom > top) {
      visible.push({...mask, x: left, y: top, width: right - left, height: bottom - top});
    }
  }
  return visible;
}

// A single interval operation works across split points, cuts and multiple
// speeds. Annotation times stay in source space; no re-timing drift on edits.
function edit(project, start, end, type, rate) {
  span(start, end, project.duration, type);
  const segments = [];
  for (const s of project.segments) {
    const a = Math.max(s.start, start), b = Math.min(s.end, end);
    if (a >= b) {
      if (type !== 'trim') segments.push(s);
      continue;
    }
    if (type === 'speed' && s.rate === rate) {
      segments.push(s);
      continue;
    }
    if (type !== 'trim' && s.start < a) segments.push({...s, end: a});
    if (type !== 'cut') segments.push({...s, start: a, end: b, rate: rate ?? s.rate});
    if (type !== 'trim' && b < s.end) segments.push({...s, start: b});
  }
  return validateProject({...project, segments});
}
export function trim(project, start, end) { return edit(project, start, end, 'trim'); }
export function cut(project, start, end) { return edit(project, start, end, 'cut'); }
export function setSpeed(project, start, end, rate) {
  number(rate, 0.125, 16, 'Speed');
  return edit(project, start, end, 'speed', rate);
}
export function split(project, t) {
  number(t, 0, project.duration, 'Split point');
  const segments = project.segments.flatMap(s => t > s.start && t < s.end
    ? [{...s, end: t}, {...s, start: t}] : [s]);
  return validateProject({...project, segments});
}
function inPlaybackTime(operation) {
  return (project, start, end, ...args) => {
    span(start, end, outputDuration(project), 'Playback selection');
    return operation(project, outputToSource(project, start), outputToSource(project, end), ...args);
  };
}
export const trimOutput = inPlaybackTime(trim);
export const cutOutput = inPlaybackTime(cut);
export const setOutputSpeed = inPlaybackTime(setSpeed);

function freezeTree(data) {
  if (data && typeof data === 'object' && !Object.isFrozen(data)) {
    for (const value of Object.values(data)) freezeTree(value);
    Object.freeze(data);
  }
  return data;
}
function snapshot(project, previous) {
  validateProject(project);
  // The same 18k-sample paths can survive dozens of style and timeline edits.
  // Share frozen copies between undo steps, never a caller's mutable input.
  const paths = [];
  let compact = project;
  if (project.masks?.some(mask => mask.tracking)) {
    const masks = project.masks.map(mask => {
      if (!mask.tracking) return mask;
      const i = paths.length, prior = previous?.paths[i];
      const data = prior?.value === mask.tracking ? prior.data : JSON.stringify(mask.tracking);
      paths.push(prior?.data === data ? prior : {data, value: freezeTree(JSON.parse(data))});
      return {...mask, tracking: i};
    });
    compact = {...project, masks};
  }
  // Long transcripts often survive every style change. Keep a single frozen
  // copy and its JSON across adjacent snapshots. Only our own parsed copy is
  // trusted by identity: even a frozen input array can contain mutable rows.
  let captions;
  const field = Object.getOwnPropertyDescriptor(compact, 'captions');
  const list = field?.enumerable ? field.value : undefined;
  if (list?.length >= 512 && typeof compact.toJSON !== 'function' && typeof list.toJSON !== 'function') {
    const prior = previous?.captions;
    const bytes = prior?.value === list ? prior.data : JSON.stringify(list);
    captions = prior?.data === bytes ? prior : {data: bytes, value: freezeTree(JSON.parse(bytes))};
    compact = {...compact, captions: null}; // Keep the key in its original JSON position.
  }
  const data = JSON.stringify(compact);
  if (data === previous?.data && captions === previous?.captions &&
      paths.every((path, i) => path === previous.paths[i])) return previous;
  const copy = JSON.parse(data);
  if (captions) copy.captions = captions.value;
  if (paths.length) {
    for (const mask of copy.masks) {
      if (mask.tracking !== undefined) mask.tracking = paths[mask.tracking].value;
    }
  }
  return {data, paths, captions, project: freezeTree(copy)};
}
/** Bounded, per-document undo. Supply either a new project or an edit function. */
export function createHistory(project, limit = 100) {
  check(Number.isInteger(limit) && limit >= 1 && limit <= 1000, 'Invalid history size.');
  const past = [], future = [];
  let current = snapshot(project);
  return {
    get current() { return current.project; },
    // Inspect an immutable destination without moving either history stack.
    get undoTarget() { return past[past.length - 1]?.project; },
    get redoTarget() { return future[future.length - 1]?.project; },
    get canUndo() { return past.length !== 0; },
    get canRedo() { return future.length !== 0; },
    commit(change, ...args) {
      const next = snapshot(typeof change === 'function' ? change(current.project, ...args) : change, current);
      if (next === current) return current.project;
      if (past.length === limit) past.shift();
      past.push(current);
      current = next;
      future.length = 0;
      return current.project;
    },
    undo() {
      if (past.length) { future.push(current); current = past.pop(); }
      return current.project;
    },
    redo() {
      if (future.length) { past.push(current); current = future.pop(); }
      return current.project;
    },
    reset(next) {
      current = snapshot(next);
      past.length = future.length = 0;
      return current.project;
    },
  };
}
