"""Actual NSH headless app -> localhost -> demo -> timeline -> FFmpeg."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import session


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--track',action='store_true',help='Exercise real local tracker; requires OpenCV and NumPy.')
    cli.add_argument('--swift-tracker',type=Path,help='Use the compiled Swift executable; no OpenCV required.')
    opts=cli.parse_args()
    if opts.swift_tracker:
        opts.track=True
    nsh=shutil.which('nsh')
    if not nsh:
        raise RuntimeError('Install Native Shell 0.9.x first.')
    with closing(socket.socket()) as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    session.PORT=port
    token=secrets.token_hex(32)
    with TemporaryDirectory(prefix='stillframe-live-ui-') as folder:
        temp=Path(folder)
        ui=session.stage_ui(ROOT,temp/'app',token)
        live=(ROOT/'tests/live-ui.test.tsx').read_text()
        (ui/'live-ui.test.tsx').write_text('const testTracking = '+str(opts.track).lower()+';\n'+live)
        manifest=ui/'nsh.json'
        cfg=json.loads(manifest.read_text())
        for rule in cfg['capabilities']['network']['http']:
            rule['port']=port
        manifest.write_text(json.dumps(cfg))
        projects=temp/'projects'
        env={**os.environ,'STILLFRAME_TOKEN':token,'STILLFRAME_PORT':str(port),
             'STILLFRAME_PYTHON':sys.executable,'STILLFRAME_DATA':str(projects),'STILLFRAME_CAPTURE':str(temp/'no-native-capture')}
        if opts.swift_tracker:
            env['STILLFRAME_SWIFT_TRACKER']=str(opts.swift_tracker.absolute())
        bridge=sp.Popen(['node',str(ROOT/'bridge.mjs')],cwd=ROOT,env=env)
        try:
            health=Request(f'http://127.0.0.1:{port}/api/status',headers={'X-Stillframe':token})
            for _ in range(50):
                try:
                    with urlopen(health,timeout=.5) as response:
                        assert json.load(response)['phase']=='idle'
                    break
                except URLError:
                    if bridge.poll() is not None:
                        raise RuntimeError('Bridge exited before readiness.')
                    time.sleep(.1)
            else:
                raise RuntimeError('Bridge readiness timed out.')
            sp.run([nsh,'test','--release','live-ui.test.tsx'],cwd=ui,check=True,timeout=60)
            files=list(projects.glob('*/Stillframe-*.mp4'))
            if len(files)!=1:
                raise RuntimeError('Expected one rendered MP4.')
            projectspec=json.loads((files[0].parent/'project.json').read_text())
            if projectspec['style']['borderWidth']<1 or projectspec['masks'][0]['kind']!='solid':
                raise RuntimeError('Mask or border edit did not reach the saved project.')
            if opts.track:
                tracking=projectspec['masks'][0].get('tracking')
                if not tracking or not tracking['keyframes']:
                    raise RuntimeError('Tracked position was not saved from the UI.')
            duration=float(sp.check_output(['ffprobe','-v','error','-show_entries',
                                            'format=duration','-of','csv=p=0',str(files[0])],text=True).strip())
            if abs(duration-2.5)>.04:
                raise RuntimeError(f'Expected 2.5 seconds after 2× timing, got {duration}.')
            print(f'PASS: genuine headless editor-to-export flow, {duration:.3f} seconds.')
        finally:
            session.stop(bridge,10)

if __name__=='__main__':
    main()
