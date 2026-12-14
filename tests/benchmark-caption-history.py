"""Paired, synthetic NSH Editor measurements. No bridge, media, or actual display timing."""
import argparse
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import re
import shutil
import subprocess as sp

FIXTURE = """import {mount, signal, Text, View} from "nsh";
import {createProject, type Project} from "../Core/timeline.mjs";
import {Editor} from "./editor";
function Harness(){
  const p=signal<Project>({...createProject({duration:1800}),
    segments:Array.from({length:512},(_,i)=>({start:i*1800/512,end:(i+.9)*1800/512,rate:i%2?2:1})),
    captions:Array.from({length:3000},(_,i)=>({start:i*.599,end:i*.599+.7,text:"Line "+i})),
  });
  const stable=signal(0);
  const update=(next:Project)=>{
    if(next.segments===p().segments && next.captions===p().captions)stable.update(n=>n+1);
    p.set(next);
  };
  return <View style={{flex:1}}><Text>{"B "+p().style.background+" N "+stable()}</Text>
    <Editor project={p} update={update} report={()=>{}}
      videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} />
  </View>;
}
mount(Harness);
"""
TEST = """import {open, expect, test} from "nsh/test";
test("20 style edits and full undo with dense captions",async()=>{
  const app=await open("./history-fixture.tsx",{width:1130,height:685});
  const palette=["57488D","256463","9D4E44","101115"];
  const before=app.texts().find(t=>t.startsWith("B #"))!.split(" N ")[0];
  let pressed=0;
  for(let i=0;i<20;i++) {
    const color=palette[i%4], start=Date.now();
    await app.press("swatch-"+color);
    pressed+=Date.now()-start;
    expect(app.shows("B #"+color+" N "+(i+1))).toBe(true);
  }
  console.log("PRESS_SUM_MS",pressed);
  for(let i=19;i>=0;i--){
    await app.press("undo");
    expect(app.shows((i?"B #"+palette[(i-1)%4]:before)+" N 20")).toBe(true);
  }
  expect(app.enabled("undo")).toBe(false);
  expect(app.enabled("redo")).toBe(true);
});
"""
# Only the temporary copies are instrumented. Skip mount-time/no-op commits.
HOOK = """if (current !== history.current) {
      const prior=history.current, now=performance.now();
      history.commit(current);
      const elapsed=performance.now()-now;
      if(history.current!==prior)console.log("HISTORY_STEP_MS",elapsed);
    }"""


def prepare(root, dest):
    for name in ('Core','UI'):
        shutil.copytree(root/name, dest/name, ignore=shutil.ignore_patterns('.nsh','node_modules','connection.ts'))
    ui=dest/'UI'
    editor=ui/'editor.tsx'
    source=editor.read_text()
    needle='if (current !== history.current) history.commit(current);'
    assert source.count(needle)==1, 'Unexpected editor history hook'
    editor.write_text(source.replace(needle,HOOK))
    (ui/'history-fixture.tsx').write_text(FIXTURE)
    (ui/'measure.test.tsx').write_text(TEST)
    return ui


def run(ui):
    result=sp.run(['nsh','test','--release','-v','measure.test.tsx'],cwd=ui,stdout=sp.PIPE,
                  stderr=sp.STDOUT,text=True,timeout=90)
    if result.returncode:
        raise RuntimeError(result.stdout[-1600:])
    commits=[float(v) for v in re.findall(r'HISTORY_STEP_MS ([0-9.]+)',result.stdout)]
    presses=re.findall(r'PRESS_SUM_MS ([0-9]+)',result.stdout)
    assert len(commits)==20 and len(presses)==1, result.stdout[-1200:]
    return [median(commits),sum(commits),int(presses[0])]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path,help='Trusted, extracted pre-change tree')
    parser.add_argument('--pairs',type=int,default=6)
    opts=parser.parse_args()
    assert opts.pairs>=2
    names=['median_history_step_ms','sum_history_ms','sum_headless_presses_ms']
    with TemporaryDirectory(prefix='sf-caption-history-') as td:
        dirs=[prepare(root,Path(td)/str(i)) for i,root in enumerate(
              [opts.baseline,Path(__file__).resolve().parents[1]])]
        rows=[[],[]]
        for i in range(opts.pairs):
            for side in ([0,1] if i%2==0 else [1,0]):
                values=run(dirs[side])
                rows[side].append(values)
                print(i,'baseline' if side==0 else 'candidate',dict(zip(names,values)),flush=True)
        for k,name in enumerate(names):
            old,new=[[v[k] for v in runs] for runs in rows]
            print(name,dict(before=median(old),after=median(new),
                  median_paired_saving=median(a-b for a,b in zip(old,new)),
                  wins=sum(a>b for a,b in zip(old,new))))
