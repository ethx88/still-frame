"""Build a local-use .app with a Swift helper; no downloads or keychain access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess as sp
import sys
import tempfile
from session import HOST_ID, stage_ui

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
APP = BUILD / "Stillframe.app"
APP_ID = HOST_ID + ".launcher"
CAPTURE_ID = HOST_ID + ".capture"
ICON = ROOT / "scripts/Stillframe.png"
MAC_TARGET = "15.0"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def tool(name):
    path = shutil.which(name)
    require(path, f"Thiếu {name}. Xem docs/SETUP.md.")
    return os.path.abspath(path)


def output(*args):
    return sp.check_output(args, stderr=sp.STDOUT, text=True).strip()


def toolchain(mac=False, need_nsh=False):
    require(sys.version_info >= (3, 9), "Cần Python 3.9 trở lên.")
    found = {name: tool(name) for name in ("node", "ffmpeg", "ffprobe")}
    found["python3"] = os.path.abspath(sys.executable)
    require(int(output(found["node"], "-p", "process.versions.node.split('.')[0]")) >= 22,
            "Cần Node.js 22 trở lên.")
    version = output(found["ffmpeg"], "-version").splitlines()[0]
    match = re.search(r"version n?(\d+)", version)
    if match:
        require(int(match[1]) >= 7, "Cần FFmpeg 7 trở lên.")
    for flag, names in (("-encoders", ["libx264", "aac"]),
                        ("-filters", ["palettegen", "paletteuse", "ass", "alimiter"])):
        supported = output(found["ffmpeg"], "-hide_banner", flag)
        for name in names:
            require(re.search(r"\s" + name + r"\s", supported),
                    f"FFmpeg thiếu {name}. Thử bản ffmpeg-full với libass.")
        optional = ["libx265"] if flag == "-encoders" else ["highpass", "afftdn", "loudnorm"]
        for name in optional:
            if not re.search(r"\s" + name + r"\s", supported):
                feature = "xuất HEVC" if name == "libx265" else "xử lý âm thanh nâng cao"
                print(f"Lưu ý: FFmpeg thiếu {name} cho {feature}.")
    if need_nsh or shutil.which("nsh"):
        found["nsh"] = tool("nsh")
        version = output(found["nsh"], "--version")
        require(re.search(r"^nsh 0\.9\.\d+\b", version),
                "Cần Native Shell của Longbridge phiên bản 0.9.x, không phải terminal shell trùng tên.")
    if mac:
        require(sys.platform == "darwin" and int(platform.mac_ver()[0].split(".")[0]) >= 15,
                "Cần macOS 15 trở lên.")
        for name in ("xcrun", "codesign", "sips", "iconutil", "curl"):
            tool(name)
        sdk = output("xcrun", "--sdk", "macosx", "--show-sdk-version")
        require(int(sdk.split(".")[0]) >= 15, "Cần macOS SDK 15 trở lên.")
        output("xcrun", "--find", "swiftc")
    return found


def info(name, bundle_id, executable, icon=True):
    result = {
        "CFBundleIdentifier": bundle_id,
        "CFBundleDisplayName": name,
        "CFBundleName": name,
        "CFBundleExecutable": executable,
        "CFBundleDevelopmentRegion": "vi",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "0.5.106",
        "CFBundleVersion": "97",
        "CFBundleSupportedPlatforms": ["MacOSX"],
        "LSMinimumSystemVersion": MAC_TARGET,
        "LSUIElement": True,
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
        "NSScreenCaptureUsageDescription": "Chọn màn hình, vùng hoặc cửa sổ để quay khi bạn nhấn bắt đầu.",
        "NSAudioCaptureUsageDescription": "Ghi âm thanh hệ thống cùng video khi bạn bật tùy chọn này.",
        "NSMicrophoneUsageDescription": "Ghi lời thuyết minh khi bạn chọn micrô.",
        "NSCameraUsageDescription": "Ghi video khuôn mặt khi bạn chọn camera.",
        "NSCameraUseContinuityCameraDeviceType": True,
    }
    if icon:
        result["CFBundleIconFile"] = "Stillframe"
    return result


def app_files():
    runtime = ["bridge.mjs", "subtitles.mjs", "Core/timeline.mjs", "Core/timeline.d.mts", "Core/source-motion.mjs",
               "scripts/check-capture-motion.py",
               "Demo/events.json", "Demo/screen.mov", "Demo/camera.mov", "UI/nsh.json",
               "UI/main.tsx", "Render/render.py"]
    for path in (ROOT / "Render").glob("*.py"):
        if not path.name.startswith("test"):
            runtime.append(str(path.relative_to(ROOT)))
    for path in (ROOT / "UI").iterdir():
        if (path.is_file() and path.suffix in (".ts", ".tsx", ".mjs", ".js", ".json", ".png", ".svg")
                and "fixture" not in path.name and ".test." not in path.name
                and path.name not in ("connection.ts", "connection.example.ts")):
            runtime.append(str(path.relative_to(ROOT)))
    return sorted(set(runtime))


def stage_runtime(dest, paths):
    dest.mkdir(parents=True)
    for rel in app_files():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest / rel)
    for asset in ("session.py", "Stillframe.png"):
        shutil.copyfile(ROOT / "scripts" / asset, dest / asset)
    (dest / "tools.json").write_text(json.dumps(paths), encoding="utf-8")


def fingerprint(paths, include_vision):
    digest = hashlib.sha256(json.dumps([paths,include_vision], sort_keys=True).encode())
    files = [ROOT / rel for rel in app_files()]
    files += list((ROOT / "Capture").glob("*.swift"))
    files += list((ROOT / "NativeTracker").rglob("*.swift"))
    files += [ROOT / "scripts" / name for name in ("session.py", "Launcher.swift", "build_mac.py", "Stillframe.png")]
    for file in sorted(files):
        digest.update(str(file.relative_to(ROOT)).encode() + b"\0")
        digest.update(file.read_bytes())
    return digest.hexdigest()


def compile_swift(sources, dest):
    target = f"{platform.machine()}-apple-macosx{MAC_TARGET}"
    sdk = output("xcrun", "--sdk", "macosx", "--show-sdk-path")
    sp.run(["xcrun", "--sdk", "macosx", "swiftc", "-swift-version", "5", "-parse-as-library",
            "-O", "-sdk", sdk, "-target", target, *sources, "-o", dest], check=True)


def sign(app):
    # Local developer build only, no Developer ID, provisioning or hardened runtime.
    sp.run(["codesign", "--force", "--sign", "-", "--timestamp=none", app], check=True)
    sp.run(["codesign", "--verify", "--strict", "--verbose=1", app], check=True)


def make_icon(tmp, output_path):
    folder = tmp / "Stillframe.iconset"
    folder.mkdir()
    for size in (16, 32, 128, 256, 512):
        for multiplier in (1, 2):
            suffix = "" if multiplier == 1 else "@2x"
            pixels = str(size * multiplier)
            name = folder / f"icon_{size}x{size}{suffix}.png"
            sp.run(["sips", "-z", pixels, pixels, ICON, "--out", name], check=True, stdout=sp.DEVNULL)
    sp.run(["iconutil", "-c", "icns", folder, "-o", output_path], check=True)


def assemble(tmp, paths, include_vision):
    app = tmp / "Stillframe.app"
    container = app / "Contents"
    capture = container / "Helpers/Stillframe Capture.app"
    resources = container / "Resources"
    for directory in (container, capture / "Contents"):
        (directory / "MacOS").mkdir(parents=True)
        (directory / "Resources").mkdir()
    (container / "Info.plist").write_bytes(plistlib.dumps(info("Stillframe", APP_ID, "Stillframe")))
    (capture / "Contents/Info.plist").write_bytes(plistlib.dumps(
        info("Stillframe Capture", CAPTURE_ID, "stillframe-capture")))
    stage_runtime(resources / "Studio", paths)
    make_icon(tmp, resources / "Stillframe.icns")
    shutil.copyfile(resources / "Stillframe.icns", capture / "Contents/Resources/Stillframe.icns")
    print("Biên dịch phần quay, bộ bám mask Swift và trình khởi chạy…", flush=True)
    compile_swift(sorted((ROOT / "Capture").glob("*.swift")), capture / "Contents/MacOS/stillframe-capture")
    swift_dir=ROOT/"NativeTracker"
    tracker=container/"Helpers/stillframe-track-swift"
    compile_swift([swift_dir/"TrackingContract.swift",*sorted((swift_dir/"Portable").glob("*.swift"))],tracker)
    sign(tracker)
    sp.run([tracker,"--version"],check=True)
    if include_vision:
        vision=container/"Helpers/stillframe-track-mask"
        compile_swift(sorted(swift_dir.glob("*.swift")),vision)
        sign(vision)
        sp.run([vision,"--version"],check=True)
    compile_swift([ROOT / "scripts/Launcher.swift"], container / "MacOS/Stillframe")
    print("Kiểm tra đóng gói Native Shell với dữ liệu thử…", flush=True)
    # Package once with an inert placeholder so failures show here, without exposing a token.
    ui = stage_ui(resources / "Studio", tmp, "0" * 64)
    sp.run([paths["nsh"], "package", ".", "--target", "macos", "--name", "Stillframe",
            "--id", HOST_ID, "--icon", ICON, "-o", tmp / "qa"], cwd=ui, check=True)
    sign(capture)
    sign(app)
    sp.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--if-needed", action="store_true")
    parser.add_argument("--doctor", action="store_true")
    args = parser.parse_args()
    paths = toolchain(mac=True, need_nsh=True)
    if args.doctor:
        print("Đủ công cụ cho bản build cục bộ.")
        return
    os.umask(0o077)
    BUILD.mkdir(exist_ok=True)
    stamp = BUILD / ".stillframe-build"
    include_vision=os.environ.get("STILLFRAME_BUILD_VISION")=="1"
    expected = fingerprint(paths,include_vision)
    if APP.exists():
        require(not APP.is_symlink() and (APP / "Contents/Info.plist").is_file() and
                plistlib.loads((APP / "Contents/Info.plist").read_bytes()).get("CFBundleIdentifier") == APP_ID,
                "build/Stillframe.app đã chứa ứng dụng khác. Hãy đổi tên thư mục này trước.")
        if args.if_needed and stamp.is_file() and stamp.read_text() == expected:
            if sp.run(["codesign", "--verify", "--deep", "--strict", APP]).returncode == 0:
                return
    # Keep the last build until the new one passes signing and package verification.
    with tempfile.TemporaryDirectory(prefix=".assemble-", dir=BUILD) as temp:
        tmp = Path(temp)
        candidate = assemble(tmp, paths, include_vision)
        prior = tmp / "previous.app"
        if APP.exists():
            APP.rename(prior)
        try:
            candidate.rename(APP)
        except OSError:
            if prior.exists():
                prior.rename(APP)
            raise
        stamp.write_text(expected)
    print(f"Đã tạo bản dùng cục bộ: {APP}\nMở bằng Finder hoặc bash scripts/run.command.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, sp.SubprocessError) as error:
        sys.exit(f"Không thể build: {error}\nXem docs/SETUP.md.")
