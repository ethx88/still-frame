/** Read the first cue covering the source clock, preserving import order. */
export function buildCaptionPreview(cues) {
  const scan = t => cues.find(c => c.start <= t && t < c.end)?.text ?? '';
  let overlaps = false;
  for (let i = 1; i < cues.length; i++) {
    if (cues[i - 1].start > cues[i].start) return scan;
    if (cues[i - 1].end > cues[i].start) overlaps = true;
  }
  if (!overlaps) return t => {
    let lo = 0, hi = cues.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (cues[mid].start <= t) lo = mid + 1;
      else hi = mid;
    }
    return lo && t < cues[lo - 1].end ? cues[lo - 1].text : '';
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
    return lo < cues.length && cues[lo].start <= t ? cues[lo].text : '';
  };
}
