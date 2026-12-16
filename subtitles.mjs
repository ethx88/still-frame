const stamp = '(\\d{2,4}):(\\d{2}):(\\d{2})[,.](\\d{3})';
const cue = new RegExp('^' + stamp + '\\s+-->\\s+' + stamp + '(?:\\s+.*)?$');
function secs(parts) {
  let [h,m,s,ms] = parts.map(Number);
  if (m > 59 || s > 59) return NaN;
  // Convert once from exact SRT milliseconds. Adding fractional seconds to
  // whole seconds can put an imported cue one float past an identical cut.
  return (h*3_600_000 + m*60_000 + s*1000 + ms)/1000;
}
export function parseSrt(raw,duration) {
  if (typeof raw !== 'string' || !Number.isFinite(duration) || duration <= 0 || raw.length > 2_000_000) throw Error('Invalid subtitle source.');
  const blocks=raw.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trim().split(/\n[ \t]*\n+/);
  const rows=[];
  for (const block of blocks) {
    if (!block.trim()) continue;
    const lines=block.split('\n');
    if (/^\d+$/.test(lines[0].trim())) lines.shift();
    const m=cue.exec(lines.shift()?.trim() || '');
    if (!m) throw Error('Invalid SRT cue timestamp.');
    const start=secs(m.slice(1,5)), last=secs(m.slice(5,9));
    if (!(start<last)) throw Error('Invalid SRT cue interval.');
    if (start>=duration) continue;
    const text=lines.join(' ').trim().replace(/\s+/g,' ').slice(0,500);
    if (text) rows.push({start,end:Math.min(last,duration),text});
    if (rows.length>3000) throw Error('Too many subtitle cues.');
  }
  return rows.sort((a,b)=>a.start-b.start || a.end-b.end);
}

const millis = seconds => Math.max(0,Math.round(seconds*1000));
function clock(v) {
  return [Math.floor(v/3_600_000),Math.floor(v/60_000)%60,Math.floor(v/1000)%60]
    .map(n=>String(n).padStart(2,'0')).join(':')+','+String(v%1000).padStart(3,'0');
}

export class SrtTimingConflict extends Error {}
function noSlot(row) {
  throw new SrtTimingConflict('SRT not saved: no 1 ms slot near '+clock(row.from)+'. Lengthen the caption or slow the cut.');
}

// Only fragments whose two endpoints round to the same millisecond can move.
// Starts must remain in order. This lets us check a whole range of disjoint
// or overlapping neighbors at its boundary, even with nested captions.
function fitMilliseconds(rows) {
  let lastTiny=-1;
  for (let i=0; i<rows.length; i++) {
    if (rows[i].tiny) lastTiny=i;
    rows[i].lastTiny=lastTiny;
  }
  for (let i=0; i<rows.length; i++) {
    const row=rows[i];
    let lo=i+1,hi=rows.length;
    while (lo<hi) {
      const mid=(lo+hi)>>>1;
      if (rows[mid].start<row.end) lo=mid+1;
      else hi=mid;
    }
    row.next=lo; // First following fragment originally disjoint from this one.
    if (!row.tiny) {
      // Every overlapping tiny start must remain before this fixed end.
      const j=rows[lo-1].lastTiny;
      if (j>i) rows[j].high=Math.min(rows[j].high,row.to-1);
    }
  }

  let previous=0;
  for (let i=0; i<rows.length;) {
    let after=i+1, low=previous, high=Infinity;
    for (let j=i; j<after; j++) {
      const row=rows[j];
      // A 1 ms row and every later start that overlaps it must share
      // the same integer start. Merge these consecutive groups in one pass.
      if (row.tiny) after=Math.max(after,row.next);
      low=Math.max(low,row.free ?? 0,row.tiny ? row.low : row.from);
      high=Math.min(high,row.tiny ? row.high : row.from);
    }
    if (low>high) noSlot(rows[i]);
    // Earliest feasible start leaves the most room for later groups.
    for (let j=i; j<after; j++) {
      const row=rows[j];
      if (row.next<after) noSlot(row);
      if (row.tiny) { row.from=low; row.to=low+1; }
      const next=rows[row.next];
      if (next) next.free=Math.max(next.free ?? 0,row.to);
    }
    previous=low;
    i=after;
  }
}


// A blank line ends an SRT cue. Remove separator-like lines only from the
// cue body, leaving authored text (and the burn-in renderer) untouched.
function sidecarText(text) {
  if (!/[\r\n]/.test(text)) return text;
  const lines = text.split(/(\r\n|[\r\n])/);
  const blank = line => /^[ \t]*$/.test(line);
  let first = 0, last = lines.length - 1;
  while (first < last && blank(lines[first])) first += 2;
  while (last > first && blank(lines[last])) last -= 2;
  for (let i = first + 2; i < last; i += 2) {
    // Keep the original newline after the preceding nonempty row.
    if (blank(lines[i])) { lines[i] = ''; lines[i+1] = ''; }
  }
  return lines.join('');
}

export function formatEditedSrt(project) {
  const segments = project.segments || [{start:0,end:project.duration,rate:1}];
  const captions = project.captions || [];
  let offset = 0;
  const out = [];
  let needsFit=false;
  const append = (rows, {start,end,rate}, cap, offset) => {
    const a=Math.max(cap.start,start), b=Math.min(cap.end,end);
    if (!(b>a)) return;
    const x=offset+(a-start)/rate, y=offset+(b-start)/rate;
    const from=millis(x), to=millis(y);
    const row={start:x,end:y,from,to,text:cap.text,tiny:from===to};
    if (row.tiny) {
      if (!(y>x)) noSlot(row);
      // A repair must intersect the true fragment and stay in its rounded cut.
      row.low=Math.max(millis(offset),Math.floor(x*1000));
      row.high=Math.min(millis(offset+(end-start)/rate),Math.ceil(y*1000))-1;
      needsFit=true;
    }
    rows.push(row);
  };

  if (segments.length >= 64 && captions.length >= 64 &&
      segments.every((s,i)=>s.start<s.end && (!i || segments[i-1].end<=s.start))) {
    const offsets = segments.map(({start,end,rate})=>{
      const at=offset; offset+=(end-start)/rate; return at;
    });
    const buckets = Array.from({length:segments.length},()=>[]);
    for (const cap of captions) {
      // Find the first cut with end > cue start, then visit only intersections.
      let lo=0,hi=segments.length;
      while (lo<hi) {
        const mid=(lo+hi)>>>1;
        if (segments[mid].end<=cap.start) lo=mid+1;
        else hi=mid;
      }
      for (let i=lo;i<segments.length && segments[i].start<cap.end;i++)
        append(buckets[i],segments[i],cap,offsets[i]);
    }
    // Restore the old segment/cue ordering before the stable timestamp sort.
    for (const rows of buckets) for (const row of rows) out.push(row);
  } else {
    for (const cut of segments) {
      for (const cap of captions) append(out,cut,cap,offset);
      offset+=(cut.end-cut.start)/cut.rate;
    }
  }
  out.sort((a,b)=>a.start-b.start || a.end-b.end);
  if (needsFit) fitMilliseconds(out);
  return out.map((x,i)=>
    (i+1)+'\n'+clock(x.from)+' --> '+clock(x.to)+'\n'+sidecarText(x.text)+'\n').join('\n');
}
