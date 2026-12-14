const stamp = '(\\d{2,4}):(\\d{2}):(\\d{2})[,.](\\d{3})';
const cue = new RegExp('^' + stamp + '\\s+-->\\s+' + stamp + '(?:\\s+.*)?$');
function secs(parts) {
  let [h,m,s,ms] = parts.map(Number);
  if (m > 59 || s > 59) return NaN;
  return h*3600 + m*60 + s + ms/1000;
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

function clock(seconds) {
  const v=Math.max(0,Math.round(seconds*1000));
  return [Math.floor(v/3_600_000),Math.floor(v/60_000)%60,Math.floor(v/1000)%60]
    .map(n=>String(n).padStart(2,'0')).join(':')+','+String(v%1000).padStart(3,'0');
}

export function formatEditedSrt(project) {
  const segments = project.segments || [{start:0,end:project.duration,rate:1}];
  const captions = project.captions || [];
  let offset = 0;
  const out = [];
  const append = (rows, {start,end,rate}, cap, offset) => {
    const a=Math.max(cap.start,start), b=Math.min(cap.end,end);
    if (b>a) rows.push({start:offset+(a-start)/rate,end:offset+(b-start)/rate,text:cap.text});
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
    for (const {start,end,rate} of segments) {
      for (const cap of captions) {
        const a=Math.max(cap.start,start), b=Math.min(cap.end,end);
        if (b>a) out.push({start:offset+(a-start)/rate,end:offset+(b-start)/rate,text:cap.text});
      }
      offset+=(end-start)/rate;
    }
  }
  return out.sort((a,b)=>a.start-b.start || a.end-b.end).map((x,i)=>
    (i+1)+'\n'+clock(x.start)+' --> '+clock(x.end)+'\n'+x.text.replace(/\r?\n\r?\n/g,'\n')+'\n').join('\n');
}
