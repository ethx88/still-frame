/** First overlapping clip in original import order; intervals are [start, end). */
function firstHit(cues, scanSmall) {
  const scan = t => cues.findIndex(c => c.start <= t && t < c.end);
  if (scanSmall && cues.length < 64) return scan;
  let overlaps = false, previousStart = -Infinity, previousEnd = -Infinity;
  for (let i = 0; i < cues.length; i++) {
    const {start, end} = cues[i];
    if (!Number.isFinite(start) || !Number.isFinite(end) || start >= end) return scan;
    if (previousStart > start) return scan;
    if (previousEnd > start) overlaps = true;
    previousStart = start;
    previousEnd = end;
  }
  if (!overlaps) return t => {
    let lo = 0, hi = cues.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (cues[mid].start <= t) lo = mid + 1;
      else hi = mid;
    }
    return lo && t < cues[lo - 1].end ? lo - 1 : -1;
  };
  if (cues.length < 64) return scan;
  // The first prefix whose maximum end is after t introduces that end.
  // If its cue has not started, no later cue can have started either.
  const maxEnds = new Float64Array(cues.length);
  for (let i = 0, maxEnd = -Infinity; i < cues.length; i++) {
    maxEnd = Math.max(maxEnd, cues[i].end);
    maxEnds[i] = maxEnd;
  }
  return t => {
    let lo = 0, hi = maxEnds.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (maxEnds[mid] > t) hi = mid;
      else lo = mid + 1;
    }
    return lo < cues.length && cues[lo].start <= t ? lo : -1;
  };
}

export function buildLaneHitIndex(clips) {
  return firstHit(clips, true);
}

/** Keep binary lookup even for small disjoint lists on the playback path. */
export function buildCaptionPreview(cues) {
  const hit = firstHit(cues, false);
  return t => {
    const index = hit(t);
    return index < 0 ? '' : cues[index].text;
  };
}

/** Locate the selected source cue, not the first visually overlapping run.
 * Validate original index coverage once, without joining gaps in source time. */
export function buildClusterSelection(runs, count) {
  const scan = i => runs.some(r => r.cluster && r.index <= i && i <= r.lastIndex);
  if (runs.length < 64) return scan;
  let next = 0;
  for (const run of runs) {
    if (run.index !== next || !Number.isInteger(run.lastIndex) || run.lastIndex < next) return scan;
    next = run.lastIndex + 1;
  }
  if (next !== count) return scan;
  return i => {
    if (i < 0 || i >= count) return false;
    let lo = 0, hi = runs.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (runs[mid].lastIndex < i) lo = mid + 1;
      else hi = mid;
    }
    return lo < runs.length && runs[lo].index <= i && runs[lo].cluster;
  };
}
