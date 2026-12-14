/** Analyze the source range over validated, ordered, disjoint project segments. */
export function buildRangeSelection(segments) {
  if (segments.length < 64) return (start, end) => {
    let picked = -1, media = false, firstRate = null, mixed = false;
    for (let i = 0; i < segments.length; i++) {
      const s = segments[i];
      if (s.start === start && s.end === end) picked = i;
      if (!(s.end > start && s.start < end)) continue;
      media = true;
      if (firstRate === null) firstRate = s.rate;
      else if (firstRate !== s.rate) mixed = true;
    }
    return {picked, hasMedia: start < end && media, rate: mixed ? null : firstRate};
  };

  // Every position points to the exclusive end of its equal-rate run.
  // Cut boundaries and gaps are unaffected: only the display of the uniform
  // selection rate uses run grouping.
  const size = segments.length, runEnds = new Uint32Array(size);
  runEnds[size - 1] = size;
  for (let i = size - 2; i >= 0; i--) {
    runEnds[i] = segments[i].rate === segments[i + 1].rate ? runEnds[i + 1] : i + 1;
  }

  return (start, end) => {
    let lo = 0, hi = size;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (segments[mid].end <= start) lo = mid + 1;
      else hi = mid;
    }
    const first = lo, entry = segments[first];
    if (!entry || !(entry.end > start && entry.start < end)) return {picked: -1, hasMedia: false, rate: null};
    hi = size;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (segments[mid].start < end) lo = mid + 1;
      else hi = mid;
    }
    return {
      picked: entry.start === start && entry.end === end ? first : -1,
      hasMedia: start < end,
      rate: lo <= runEnds[first] ? entry.rate : null,
    };
  };
}

/** Split is enabled only strictly inside a kept segment, never on an edge. */
export function canSplitAt(segments, time) {
  if (segments.length < 64) return segments.some(s => time > s.start && time < s.end);
  if (!Number.isFinite(time)) return false;
  let lo = 0, hi = segments.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (segments[mid].end <= time) lo = mid + 1;
    else hi = mid;
  }
  return lo < segments.length && time > segments[lo].start;
}

/** Equal to scanning every cut for any material outside the selected span. */
export function keepsMediaOutside(segments, start, end) {
  return segments.length > 0 && (segments[0].start < start || segments[segments.length - 1].end > end);
}
