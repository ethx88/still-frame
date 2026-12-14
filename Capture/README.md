# Stillframe Capture

The bundled helper targets macOS 15+ and runs on the current Mac's architecture. Build it with the parent project's `scripts/setup.command`, which includes the camera, microphone and screen usage descriptions. Launch Stillframe normally: the bridge starts a fresh helper for each source list or capture. Never add more sources silently after recording starts.

## Integration contract

- `list` requests Screen Recording permission if needed, then returns one JSON object: `displays` and `windows` contain numeric `id`, `name`, `width` and `height` in points; `microphones` and `cameras` contain string `id` and `name`. Only user-selected camera and microphone devices are opened by `record`.
- `record --output DIR (--display ID | --window ID) [--region X,Y,W,H] [--fps 30|60] [--mic ID] [--camera ID] [--system-audio]`. Region is relative to the display's upper-left corner in logical points. Device IDs may be `default`. A project folder containing known media or project files is rejected instead of overwritten.
- Keep stdin open. Send `STOP` followed by a newline, close stdin, or click the menu-bar **Dừng ghi** control to stop. The helper finalizes media before exiting. App state changes arrive as JSON lines on stdout: `{"status":"recording"}` after the first written screen frame, then `{"status":"finished","duration":SECONDS}`. A non-fatal `warning` with `message` may precede completion. An `error` with `message` exits nonzero and also writes to stderr.
- `screen.mov` is H.264, aspect-fit, capped at a 3840 × 2160 landscape or portrait envelope. It includes system audio when enabled and available. Optional `camera.mov` and `mic.m4a` are published only after their writers finish. A partial recording can leave private *.partial.mov or *.partial.m4a files for manual recovery. Failed or interrupted sessions are not automatically deleted.
- `events.json` contains `width`, `height` in recorded pixels, `duration` in seconds, and `events` with `t` (seconds), `x`, `y` (normalized, top-left origin), `kind` (`move`, `click`, `up`, `hide`). Cursor and button state are sampled at approximately 60 Hz only while recording. No typed characters, keyboard hooks or Accessibility events are captured. Extremely quick clicks can be missed, and a moved or obscured window can take approximately 100 ms to update the pointer mapping. Hardware load can reduce the effective frame or sample rate. The optional `writerPressure` object counts skipped submissions when each writer input reports backpressure (including held frames). It does not measure upstream device or OS drops. The helper warns if any such skips occur and preserves the original presentation clock.
- Keep raw projects private. Display capture includes the selected area, which may include notifications. A display crop does **not** crop audio: system audio follows ScreenCaptureKit's content filter. Window capture can include sound from the same application, not just one tab.

## Portable check

Run from the repository root with a Swift compiler:

```sh
swiftc -swift-version 5 -parse-as-library Capture/Contract.swift Capture/Tests/ContractTests.swift -o /tmp/stillframe-contract-test
/tmp/stillframe-contract-test
```

This checks argument handling, crop and Retina mapping, cursor events, metadata and overwrite protection. It does not exercise the Apple SDK, permission prompts, hardware encoders, real-time capture or A/V synchronization. For those checks use an actual Mac with a non-sensitive test window. Record a short static section plus a click, window drag and spoken clap; watch the source and exported video, then repeat with a display region, camera and system audio. Denying permission must produce an actionable error, never a fallback to a different source. Confirm that the menu-bar and app stop controls each finalize a usable recording in separate runs.
