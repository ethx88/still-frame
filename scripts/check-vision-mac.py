"""Run the packaged Vision helper on moving and occluded synthetic Mac inputs."""
import json
from pathlib import Path
import platform
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
HELPER=ROOT/"build/Stillframe.app/Contents/Helpers/stillframe-track-mask"


def pattern(path):
    width,height=68,44
    rgb=bytearray()
    for y in range(height):
        for x in range(width):
            if (y//6+x//9)%4==0:
                rgb.extend((223,155,44))
            elif ((x-48)**2+(y-14)**2)<60:
                rgb.extend((253,250,245))
            elif (y//4+2*x//15)%3==0:
                rgb.extend((169,57,110))
            else:
                rgb.extend((33,74,146))
    path.write_bytes(f"P6\n{width} {height}\n255\n".encode()+rgb)


def follows(data,target):
    if any(g["start"]<=target<g["end"] for g in data["lost"]):
        raise RuntimeError(f"Visible target marked lost at {target:.2f}s.")
    plausible=min(data["keyframes"],key=lambda k:abs(k["t"]-target))
    x=40+45*target
    if abs(plausible["t"]-target)>.08 or abs(plausible["x"]*320-x)>10 or abs(plausible["y"]*180-66)>8:
        raise RuntimeError(f"Native motion diverged around {target:.2f}s: {plausible}.")


def main():
    if platform.system()!="Darwin":
        raise SystemExit("This acceptance test requires macOS and a locally built helper.")
    if not HELPER.is_file():
        raise SystemExit("Run bash scripts/setup.command first.")
    with tempfile.TemporaryDirectory(prefix="sf-native-fixture-") as folder:
        d=Path(folder)
        img,source=d/"seed.ppm",d/"screen.mov"
        pattern(img)
        graph=("[0:v][1:v]overlay=x='40+45*t':y=66[visible];"
               "[visible]drawbox=x=95:y=58:w=124:h=60:color=0x314D4D:"
               "t=fill:enable='between(t,1.55,1.83)'")
        subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=0x314D4D:s=320x180:r=30:d=2",
                        "-loop","1","-framerate","30","-i",img,"-filter_complex",graph,"-t","2","-pix_fmt","yuv420p",
                        "-c:v","libx264","-crf","12",source],check=True,timeout=60)
        seed=d/"mask.json"; out=d/"result.json"
        seed.write_text(json.dumps({"start":0,"end":2,"anchor":1,
                         "x":85/320,"y":66/180,"width":68/320,"height":44/180}))
        subprocess.run([HELPER,"--source",source,"--mask",seed,"--output",out],check=True,timeout=60)
        result=json.loads(out.read_text())
        for t in (.4,.75,1.15,1.4):
            follows(result,t)
        if not any(g["start"]<=1.7<g["end"] for g in result["lost"]):
            raise RuntimeError("The hidden target was not marked lost.")
        print("Apple Vision fixture: followed in both directions and marked occlusion lost.")


if __name__=="__main__":
    main()
