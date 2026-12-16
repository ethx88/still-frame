"""Run the authenticated desktop session. No developer HTTP server or shell eval."""
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time

PORT = 7462  # The UI manifest deliberately limits network access to this port.
HOST_ID = "com.stillframe.studio"
HEALTH = f"http://127.0.0.1:{PORT}/api/status"


class LaunchError(RuntimeError):
    pass


def require_nsh_version(nsh):
    # Build and the saved Finder launcher share this gate. The manifest stays
    # on >=0.9.0, <0.10.0; never dispatch by an ambient PATH at launch.
    guidance = ("Giữ NSH 0.9.0 trong thư mục riêng, chọn đúng PATH rồi chạy lại "
                "scripts/setup.command. Xem docs/SETUP.md.")
    try:
        banner = sp.check_output([nsh, "--version"], stdin=sp.DEVNULL, stderr=sp.DEVNULL,
                                 text=True, errors="replace", timeout=5).strip()
    except (OSError, sp.SubprocessError) as exc:
        raise LaunchError(f"Không đọc được phiên bản Native Shell đã chọn. {guidance}") from exc
    part = r"(0|[1-9][0-9]{0,5})"
    match = re.match(rf"nsh {part}\.{part}\.{part}(?=[ \t+\r\n]|$)", banner)
    if not match:
        raise LaunchError(f"Không nhận diện được phiên bản Native Shell đã chọn. {guidance}")
    major, minor, _ = match.groups()
    if (major, minor) != ("0", "9"):
        version = ".".join(match.groups())
        raise LaunchError(f"Đang dùng Native Shell {version}; Stillframe cần 0.9.x. {guidance}")


def stage_ui(src, work, token, *, tests=False):
    """Private copy only. Never save the connection file in the project or app."""
    if not re.fullmatch("[a-f0-9]{64}", token):
        raise LaunchError("Không tạo được mã phiên nội bộ.")
    ui = work / "UI"
    extra = [] if tests else ["*.test.*", "*-fixture.*", "fixtures", "__tests__"]
    skip = shutil.ignore_patterns(".nsh", "node_modules", ".DS_Store", "connection.ts",
                                  "__pycache__", *extra)
    shutil.copytree(src / "UI", ui, ignore=skip)
    shutil.copytree(src / "Core", work / "Core", ignore=skip)
    descriptor = os.open(ui / "connection.ts", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(f'export const bridgePort = {PORT};\nexport const bridgeToken = "{token}";\n')
    manifest = ui / "nsh.json"
    values = json.loads(manifest.read_text(encoding="utf-8"))
    plist = values.setdefault("macos", {}).setdefault("infoPlist", {})
    plist["LSMinimumSystemVersion"] = "15.0"
    ats = plist.setdefault("NSAppTransportSecurity", {})
    if ats.get("NSAllowsArbitraryLoads", False):
        raise LaunchError("Không cho phép tắt App Transport Security.")
    ats["NSAllowsLocalNetworking"] = True
    manifest.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    return ui


def app_command(nsh, src, work, token):
    """NSH packages bytecode and signs this local, disposable UI ad hoc."""
    import plistlib
    ui = stage_ui(src, work, token)
    out = work / "Products"
    # Dev hosts serve JS over a reload server. Do not expose a session that way.
    cmd = [nsh, "package", ".", "--target", "macos", "--name", "Stillframe",
           "--id", HOST_ID, "--icon", str(src / "Stillframe.png"), "-o", str(out)]
    packaging = sp.run(cmd, cwd=ui, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    if packaging.returncode:
        raise LaunchError("Không đóng gói được giao diện NSH. Chạy bash scripts/setup.command "
                          "để xem lỗi build với dữ liệu thử.")
    info = out / "Stillframe.app" / "Contents" / "Info.plist"
    plist = plistlib.loads(info.read_bytes())
    exe = info.parent / "MacOS" / plist["CFBundleExecutable"]
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise LaunchError("Không tìm thấy ứng dụng Native Shell sau khi đóng gói.")
    return [str(exe)]


def stop(process, grace):
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=grace)
    except sp.TimeoutExpired:
        process.kill()
        process.wait()


def health(bridge, token):
    """Do not send the header if another process already owns the port."""
    deadline = time.monotonic() + 15.0
    with selectors.DefaultSelector() as ready:
        ready.register(bridge.stdout, selectors.EVENT_READ)
        line = b""
        while time.monotonic() < deadline:
            if bridge.poll() is not None:
                break
            if not ready.select(0.25):
                continue
            part = os.read(bridge.stdout.fileno(), 1024)
            if not part:
                break
            line += part
            if f"listening on http://127.0.0.1:{PORT}".encode() in line:
                break
            if len(line) > 8192:
                break
    if bridge.poll() is not None or f"listening on http://127.0.0.1:{PORT}".encode() not in line:
        raise LaunchError("Không mở được dịch vụ cục bộ. Đóng phiên Stillframe đang chạy, "
                          "kiểm tra cổng 7462 và quyền ghi thư mục phim.")
    # Use stdin, not process arguments or logs, for the ephemeral header.
    check = sp.run(["/usr/bin/curl", "-q", "--noproxy", "*", "--max-time", "4",
                    "--fail", "--silent", "--config", "-", HEALTH],
                   input=f'header = "X-Stillframe: {token}"\n'.encode(),
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    if check.returncode:
        raise LaunchError("Dịch vụ cục bộ chưa sẵn sàng. Hãy đóng rồi mở lại Stillframe.")


def launch(src, tools):
    # Finder starts with a different PATH from Terminal. Use the saved CLI,
    # but refuse a version changed in place before staging or starting jobs.
    for name, path in tools.items():
        if not os.access(path, os.X_OK):
            raise LaunchError(f"Thiếu {name}. Hãy chạy lại bash scripts/setup.command.")
    require_nsh_version(tools["nsh"])
    os.umask(0o077)
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(
        [str(Path(p).parent) for p in tools.values()] +
        [p for p in os.environ.get("PATH", "").split(os.pathsep) if p.startswith("/")] +
        ["/usr/bin", "/bin", "/usr/sbin", "/sbin", "/opt/homebrew/bin", "/usr/local/bin"]))
    os.environ.pop("STILLFRAME_TOKEN", None)
    os.environ.pop("STILLFRAME_RENDERER", None)
    os.environ.pop("STILLFRAME_TRACKER", None)
    os.environ.pop("STILLFRAME_NATIVE_TRACKER", None)
    os.environ.pop("STILLFRAME_SWIFT_TRACKER", None)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    helper = src.parent.parent / "Helpers/Stillframe Capture.app/Contents/MacOS/stillframe-capture"
    if not os.access(helper, os.X_OK):
        raise LaunchError("Thiếu công cụ quay. Hãy chạy lại bash scripts/setup.command.")
    helper_root=helper.parents[2].parent
    tracker=helper_root/"stillframe-track-swift"
    vision=helper_root/"stillframe-track-mask"
    use_vision=os.environ.get("STILLFRAME_USE_VISION")=="1"
    if sys.platform == "darwin" and not os.access(vision if use_vision else tracker, os.X_OK):
        raise LaunchError("Thiếu backend theo dõi đã chọn. Hãy chạy lại bash scripts/setup.command.")
    with tempfile.TemporaryDirectory(prefix="Stillframe-") as tmp:
        token = sp.check_output([tools["node"], "-p",
                                 'require("node:crypto").randomBytes(32).toString("hex")'],
                                text=True).strip()
        cmd = app_command(tools["nsh"], src, Path(tmp), token)
        env = dict(os.environ, STILLFRAME_PORT=str(PORT), STILLFRAME_TOKEN=token,
                   STILLFRAME_HOST_BUNDLE_ID=HOST_ID, STILLFRAME_CAPTURE=str(helper),
                   STILLFRAME_PYTHON=tools["python3"], STILLFRAME_FFMPEG=tools["ffmpeg"],
                   STILLFRAME_FFPROBE=tools["ffprobe"])
        if sys.platform == "darwin":
            env["STILLFRAME_NATIVE_TRACKER" if use_vision else "STILLFRAME_SWIFT_TRACKER"] = str(vision if use_vision else tracker)
        bridge = ui = None
        try:
            bridge = sp.Popen([tools["node"], str(src / "bridge.mjs")], cwd=src, env=env,
                              stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.DEVNULL)
            health(bridge, token)
            ui = sp.Popen(cmd, cwd=tmp, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
            while ui.poll() is None:
                if bridge.poll() is not None:
                    raise LaunchError("Dịch vụ cục bộ đã kết thúc. Kiểm tra dữ liệu trước khi mở lại.")
                time.sleep(0.25)
            if ui.returncode:
                raise LaunchError("Ứng dụng Native Shell đã đóng bất thường.")
        finally:
            stop(ui, 3)
            stop(bridge, 14)  # Allow ScreenCaptureKit to finalize the recording.


def terminate(*_args):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise SystemExit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    root = Path(__file__).resolve().parent
    try:
        launch(root, json.loads((root / "tools.json").read_text(encoding="utf-8")))
    except LaunchError as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, KeyError, sp.SubprocessError) as exc:
        # Do not include command output or URIs carrying a session credential.
        sys.exit(f"Không thể khởi chạy ({type(exc).__name__}). Hãy chạy lại bash scripts/setup.command.")
