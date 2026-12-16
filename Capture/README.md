# Stillframe Capture

The bundled helper targets macOS 15+ and runs on the current Mac's architecture. Build it with the parent project's `scripts/setup.command`, which includes the camera, microphone and screen usage descriptions. Launch Stillframe normally: the bridge starts a fresh helper for each source list or capture. Never add more sources silently after recording starts.

## Integration contract

- `list` requests Screen Recording permission if needed, then returns one JSON object: `displays` and `windows` contain numeric `id`, `name`, `width` and `height` in points; `microphones` and `cameras` contain string `id` and `name`. Only user-selected camera and microphone devices are opened by `record`.
- `record --output DIR (--display ID | --window ID) [--region X,Y,W,H] [--fps 30|60] [--mic ID] [--camera ID] [--system-audio]`. Region is relative to the display's upper-left corner in logical points. Device IDs may be `default`. A project folder containing known media or project files is rejected instead of overwritten.
- Keep stdin open. Send `STOP` followed by a newline, close stdin, or click the menu-bar **Dừng ghi** control to stop. The helper finalizes media before exiting. App state changes arrive as JSON lines on stdout: `{"status":"recording"}` after the first written screen frame, then `{"status":"finished","duration":SECONDS}`. A non-fatal `warning` with `message` may precede completion. An `error` with `message` exits nonzero and also writes to stderr.
- `screen.mov` is H.264, aspect-fit, capped at a 3840 × 2160 landscape or portrait envelope. It includes system audio when enabled and available. Optional `camera.mov` and `mic.m4a` are published only after their writers finish. A partial recording can leave private *.partial.mov or *.partial.m4a files for manual recovery. Failed or interrupted sessions are not automatically deleted.
- `events.json` contains `width`, `height` in recorded pixels, `duration` in seconds, and `events` with `t` (seconds), `x`, `y` (normalized, top-left origin), `kind` (`move`, `click`, `up`, `hide`). Cursor and button state are sampled at approximately 60 Hz only while recording. No typed characters, keyboard hooks or Accessibility events are captured. Extremely quick clicks can be missed, and a moved or obscured window can take approximately 100 ms to update the pointer mapping. Hardware load can reduce the effective frame or sample rate. The optional `writerPressure` object counts skipped submissions when each writer input reports backpressure (including held frames). It does not measure upstream device or OS drops. The helper warns if any such skips occur and preserves the original presentation clock. This aggregate can include a static or closing held frame, so the warning asks the user to review the affected picture or audio instead of guessing missed source updates or recommending a lower recording FPS from the aggregate alone.
- Keep raw projects private. Display capture includes the selected area, which may include notifications. A display crop does **not** crop audio: system audio follows ScreenCaptureKit's content filter. Window capture can include sound from the same application, not just one tab.

## Optional recorder lab counters

For a controlled development run on a Mac, launch the source package with:

```sh
STILLFRAME_CAPTURE_FLOW=1 bash scripts/run.command
```

The camera, mic, system audio, capture source, codec, stop routine, and permissions are unchanged. There is no new UI, network transmission, per-sample log, or automatic analysis. Leaving the flag unset (or using any value other than `1`) omits the new `screenFlow` section. Use only the `screenFlow` object for the aggregate test report; the existing sidecar also contains pointer coordinates intended to remain private.

`screenFlow.signals.complete` counts callbacks with an existing accepted screen status, valid sample/image and numeric PTS; `outsideRecording` is the subset rejected outside the recording interval. Neither field estimates callbacks the OS did not deliver. `writer` separates writes of real source pictures, interleave holds and closing tail; source/held input pressure; and source/held timestamp rejections. `sourceOvertakenByHold` is a subtype kept separate from other source timestamp rejections: the writer had just stored a held picture, and this real PTS was newer than the last written real picture but not newer than the last writer PTS. A held sample that itself met pressure does not advance that timestamp. Counts saturate and do not include other terminal failures such as a failed encoder append, so the totals are observations, not a frame-drop estimate. The `writerPressure` totals keep the same meaning and format; the warning does not depend on this opt-in report.

Validate these aggregates on an actual Mac before using them to choose a queue, hold-timing or size change. Portable Swift tests and a Linux syntax check do not exercise ScreenCaptureKit, AVAssetWriter, permissions, hardware encoder behavior, or A/V sync.

## Read-only recording cadence check

For a quick check after stopping, open **Source → Motion** in the editor, set In and Out around a moving passage of at most 30 seconds, select the original capture target (30/60 fps), and choose **Check motion**. The panel reads the saved screen track only. It measures observed intervals, not dropped frames, and does not sample audio, change the recorder, play or render anything automatically. To inspect the worst interval, choose the explicit **Go to** action. The box does not infer the capture target or equate the editor’s Export FPS with the recording. The Source panel declines tracks with reordered frames or a nonzero/unsupported Source clock; the standalone CLI remains the broader inspection tool.

After stopping a recording, point the CLI at its original project directory (not a Draft or exported file). Pass the capture FPS selected at record time, not a rate guessed from the file. For example, a test scene with deliberate fast scrolling from second 2 to 12 and a deliberately static reference from second 15 to 20:

```sh
python3 -B scripts/check-capture-motion.py "/local/path/to/recording" --fps 60 --start 2 --end 12 --static 15 20
```

Windows use seconds from the first screen presentation timestamp, inclusive start and exclusive end. Change the ranges for the actual recording. The optional static reference must be disjoint from the main window; its independently reported intervals are not counted as problems in the motion window. No image analysis infers whether a scene was static. Choose a passage known to contain motion. If fewer than two samples land inside, there is no estimate.

The JSON reports mean/worst intervals, the position of the worst interval, and intervals strictly greater than 1.5 times the selected frame period. A large interval does not prove an OS or writer drop; identical screen contents can legitimately leave a gap. If intervals look uneven during deliberate motion, compare the same scene with a smaller selected region or 30 fps before changing defaults. System/mic fields describe separate container track offsets, not physical A/V sync, recognition or audio continuity. Ambiguous or unreadable mic metadata is not counted against video pacing. Keep the test clip and report local unless sharing is intended.

No recording, permission prompt, render, upload, media modification, or pointer log read is performed. The tool uses FFprobe’s local stream metadata and packet timestamps without requesting a full video decode. H.264 packets are not sorted or stored; reordered/nonmonotonic input is rejected. See [FFprobe packet documentation](https://ffmpeg.org/ffprobe.html) and [ScreenCaptureKit idle status](https://developer.apple.com/documentation/screencapturekit/scframestatus/idle).

## Portable check

Run from the repository root with a Swift compiler:

```sh
swiftc -swift-version 5 -parse-as-library Capture/Contract.swift Capture/Tests/ContractTests.swift -o /tmp/stillframe-contract-test
/tmp/stillframe-contract-test
```

This checks argument handling, crop and Retina mapping, cursor events, metadata and overwrite protection. It does not exercise the Apple SDK, permission prompts, hardware encoders, real-time capture or A/V synchronization. For those checks use an actual Mac with a non-sensitive test window. Record a short static section plus a click, window drag and spoken clap; watch the source and exported video, then repeat with a display region, camera and system audio. Denying permission must produce an actionable error, never a fallback to a different source. Confirm that the menu-bar and app stop controls each finalize a usable recording in separate runs.
