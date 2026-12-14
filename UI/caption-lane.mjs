// Compact only touching/overlapping caption blocks that individually draw
// shorter than four pixels. Leave the hit-test list and actual cue data alone.
export function captionLaneRuns(clips, duration, width) {
  if (clips.length < 512 || !(duration > 0 && width > 1)) return null;
  for (let i=1;i<clips.length;i++)
    if (clips[i-1].start > clips[i].start) return null;
  const narrow = 4 * duration / width;
  const runs = [];
  for (let i=0; i<clips.length; i++) {
    const c=clips[i], last=runs[runs.length-1];
    const small=c.end-c.start<narrow;
    if (small && last?.small && c.start<=last.end) {
      last.end=Math.max(last.end,c.end);
      last.lastIndex=i;
      last.cluster=true;
    } else {
      runs.push({start:c.start,end:c.end,index:i,lastIndex:i,small,cluster:false});
    }
  }
  return runs.length < clips.length ? runs : null;
}
