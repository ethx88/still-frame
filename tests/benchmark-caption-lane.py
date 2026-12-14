"""Measure headless editor mount work against a previous Stillframe source checkout."""
import argparse,shutil,statistics as stats,subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory
from re import compile

p=argparse.ArgumentParser()
p.add_argument('baseline',type=Path)
p.add_argument('candidate',type=Path)
args=p.parse_args()
here=Path(__file__).resolve().parents[1]/"UI"
log=Path('/tmp/stillframe-caption-lane-traces');log.mkdir(exist_ok=True)
roots={'base':args.baseline.resolve(),'candidate':args.candidate.resolve()}
rx=compile(r'perf commit: (\d+) ops, ([\d.]+)(ns|µs|us|ms|s) \(list js [^)]+\), (\d+) mount items, (\d+) nodes')
scale={"ns":.001,"µs":1,"us":1,"ms":1000,"s":1e6}
with TemporaryDirectory(prefix='sf-dense-caption-lane-') as d:
    d=Path(d)
    sequences=['base','candidate','candidate','base','base','candidate','candidate','base','base','candidate']
    rows={k:[] for k in roots}
    for version,root in roots.items():
        work=d/version
        shutil.copytree(root/'UI',work/'UI',ignore=shutil.ignore_patterns('.nsh','connection.ts'))
        shutil.copytree(root/'Core',work/'Core')
        for f in ('dense-caption-lane-fixture.tsx','dense-caption-lane.test.tsx'):
            text = (here/f).read_text()
            if f.endswith(".test.tsx"):
                # Compare the same seek-only scenario; the new selected-cue
                # geometry assertion is meaningful only on the compact UI.
                prefix = " const lane=app.layout"
                assert prefix in text
                text=text.split(prefix,1)[0]+"});\n"
            (work/'UI'/f).write_text(text)

    for i,version in enumerate(sequences):
        path=log/f'pair-{version}-{i:02d}.log'
        with path.open('w') as out:
            sp.run(['nsh','test','--release','--trace','dense-caption-lane.test.tsx'],cwd=d/version/'UI',
                   stdout=out,stderr=sp.STDOUT,timeout=60,check=True)
        s=path.read_text()
        parts=rx.findall(s)
        assert len(parts)>10,(path,s[-1500:])
        row=(int(parts[0][3]),int(parts[0][4]),float(parts[0][1])*scale[parts[0][2]],
             sum(float(t)*scale[u] for _,t,u,_,_ in parts[1:]))
        rows[version].append(row)
        print(version,row,flush=True)
    for k,r in rows.items():
        print(k,dict(zip(('initial_mount_items','node_total','mount_us','subsequent_commit_sum_us'),
                         map(stats.median,zip(*r)))),flush=True)
