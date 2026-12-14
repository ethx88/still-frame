"""Package the tracked product directories only; do not package media projects, tokens, or caches."""
import argparse
import stat
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT=Path(__file__).resolve().parents[1]
DIRS=("Capture","NativeTracker","Core","Demo","Render","UI","docs","scripts","tests")
FILES=(".gitignore","BAT-DAU.md","README.md","bridge.mjs","subtitles.mjs")
EXCLUDE={".git",".nsh","__pycache__","node_modules","connection.ts",".DS_Store",
         "build","dist",".env","tools.json"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("version",type=str)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-zA-Z0-9.]+)?",args.version):
        p.error("Expected a semantic version.")
    output=args.output.absolute()
    if output.suffix != ".zip" or output.exists():
        p.error("Output must be a new ZIP.")
    paths=[ROOT/name for name in FILES]
    dirs=[ROOT/name for name in DIRS]
    for d in dirs:
        paths.extend(p for p in d.rglob("*") if p.is_file() and not p.is_symlink())
    count=0
    with ZipFile(output,"x",compression=ZIP_DEFLATED,compresslevel=8) as z:
        for path in sorted(paths):
            rel=path.relative_to(ROOT)
            if any(part in EXCLUDE or part.startswith(".connection") for part in rel.parts):
                continue
            if path.is_symlink() or path.suffix in (".pyc",".nshc",".partial",".log"):
                continue
            if (path.suffix.lower() in (".mov",".mp4",".m4a",".gif",".wav")
                    and rel.as_posix() not in {"Demo/screen.mov","Demo/camera.mov"}):
                continue
            entry=ZipInfo("Stillframe-"+args.version+"/"+rel.as_posix(),(2026,12,13,0,0,0))
            entry.create_system=3
            entry.external_attr=(stat.S_IFREG | (0o755 if path.stat().st_mode&0o111 else 0o644)) << 16
            z.writestr(entry,path.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=8)
            count+=1
    with ZipFile(output) as z:
        assert z.testzip() is None
        names=z.namelist()
        for filename in ("README.md","Capture/Capture.swift","Demo/screen.mov","UI/main.tsx","bridge.mjs","Render/render.py","scripts/run.command"):
            if "Stillframe-"+args.version+"/"+filename not in names:
                raise RuntimeError("Missing "+filename)
    print(f"{count} files; {output.stat().st_size} bytes")


if __name__=="__main__":
    main()
