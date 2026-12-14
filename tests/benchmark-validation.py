"""Validation and actual Editor presses, paired in the same NSH headless process.
Synthetic only. No bridge, playback, native window or real display latency.
Run with the path to the trusted, extracted pre-change tree and nsh on PATH.
"""
import argparse
from pathlib import Path
import re
import runpy
import shutil
from statistics import median
import subprocess as sp
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
PREPARE=runpy.run_path(str(ROOT/'tests/benchmark-caption-history.py'))['prepare']

DIRECT="""  const project=p();
  const measure=(label:string, validate:typeof before)=>{
    const start=performance.now();
    for(let i=0;i<4;i++) validate(project);
    console.log("VALIDATE_"+label,(performance.now()-start)/4);
  };
  for(let i=0;i<20;i++) {
    if(i%2){measure("B",after);measure("A",before);}
    else {measure("A",before);measure("B",after);}
  }
"""
TEST="""import {open,test,expect} from "nsh/test";
test("paired validation and full undo",async()=>{
  const opts={width:1130,height:685};
  const probes=await open("./direct.tsx",opts);
  expect(probes.shows("editor")).toBe(true);
  const first=await open("./FIRST-fixture.tsx",opts);
  const second=await open("./SECOND-fixture.tsx",opts);
  const before=first.texts().find(t=>t.startsWith("B #"))!.split(" N ")[0];
  const palette=["57488D","256463","9D4E44","101115"];
  for(let i=0;i<20;i++) {
    for(const app of (i%2?[second,first]:[first,second])) {
      const color=palette[i%4],start=Date.now();
      await app.press("swatch-"+color);
      const elapsed=Date.now()-start;
      console.log(app===first?"PRESS_FIRST":"PRESS_SECOND",elapsed);
      expect(app.shows("B #"+color+" N "+(i+1))).toBe(true);
    }
  }
  for(let i=19;i>=0;i--) {
    for(const app of (i%2?[first,second]:[second,first])) {
      await app.press("undo");
      expect(app.shows((i?"B #"+palette[(i-1)%4]:before)+" N 20")).toBe(true);
    }
  }
  for (const app of [first,second]) {
    expect(app.enabled("undo")).toBe(false);
    expect(app.enabled("redo")).toBe(true);
  }
},120000);
"""


def prepare(baseline,dest,cuts,cues):
    # Only the timeline module differs. Reuse the existing release workload
    # and its history timer; label each temporary editor instance separately.
    ui=PREPARE(ROOT,dest)
    shutil.copyfile(baseline/'Core/timeline.mjs',dest/'Core/before.mjs')
    editor=(ui/'editor.tsx').read_text()
    fixture=(ui/'history-fixture.tsx').read_text().replace('512',str(cuts)).replace('3000',str(cues))
    for tag,path in [('A','before'),('B','timeline')]:
        src=editor.replace('HISTORY_STEP_MS','HIST_'+tag).replace('../Core/timeline.mjs','../Core/'+path+'.mjs')
        (ui/(tag+'-editor.tsx')).write_text(src)
        src=fixture.replace('"./editor"','"./'+tag+'-editor"').replace('../Core/timeline.mjs','../Core/'+path+'.mjs')
        (ui/(tag+'-fixture.tsx')).write_text(src)
    imports=('import {validateProject as before} from "../Core/before.mjs";\n'
             'import {validateProject as after} from "../Core/timeline.mjs";\n')
    anchor='  const stable=signal(0);'
    assert fixture.count(anchor)==1
    (ui/'direct.tsx').write_text(imports+fixture.replace(anchor,DIRECT+anchor))
    return ui


def paired(ui,count):
    metrics={key:[] for key in ['VALIDATE','HIST','PRESS']}
    for i in range(count):
        first,second=('B','A') if i%2 else ('A','B')
        (ui/'paired.test.tsx').write_text(TEST.replace('FIRST',first).replace('SECOND',second))
        result=sp.run(['nsh','test','--release','-v','paired.test.tsx'],cwd=ui,stdout=sp.PIPE,
                      stderr=sp.STDOUT,text=True,timeout=160)
        if result.returncode:
            raise RuntimeError(result.stdout[-1600:])
        for metric,runs in metrics.items():
            rows=[[float(v) for v in re.findall(metric+'_'+side+r' ([0-9.]+)',result.stdout)] for side in 'AB']
            assert all(len(row)==20 for row in rows), result.stdout[-1200:]
            runs.append(rows)
            print(i,metric,'median ms',[round(median(row),4) for row in rows],flush=True)
    for metric,runs in metrics.items():
        a,b=[[x for row in runs for x in row[side]] for side in range(2)]
        print(metric,'ms',dict(before=median(a),after=median(b),
            median_paired_saving=median(x-y for x,y in zip(a,b)),
            wins=sum(x>y for x,y in zip(a,b)),pairs=len(a)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    parser.add_argument('--pairs',type=int,default=6)
    args=parser.parse_args()
    if args.pairs<2:
        parser.error('Use at least two runs to alternate app order')
    with TemporaryDirectory(prefix='sf-validation-') as td:
        for cuts,cues in [(8,12),(512,3000)]:
            print('segments',cuts,'captions',cues,flush=True)
            paired(prepare(args.baseline,Path(td)/str(cuts),cuts,cues),args.pairs)

