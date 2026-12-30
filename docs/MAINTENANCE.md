# Stillframe maintenance

The working source is separate from a user's local Movies/Stillframe data. Never use a real recording to benchmark without explicit permission. The included demo is synthetic.

Start and end each iteration with [PHASES.md](PHASES.md). Keep its verified release, unresolved issues, and next concrete step current. Unchanged checks go in Activity; keep prior releases immutable.

## Checks

```sh
bash scripts/check.sh --require-nsh
python3 -B tests/check-live-ui.py
# Isolate closing while the encoder snapshot is being saved:
node --test tests/render-quit.test.mjs tests/storage-bridge.test.mjs
python3 -B Render/test_encoder_storage.py
# Paired headless profiling of background edits with large captions:
# python3 -B tests/benchmark-caption-history.py /path/to/extracted-baseline --pairs 6
# python3 -B tests/benchmark-validation.py /path/to/extracted-baseline --pairs 6
python3 -B tests/benchmark-preview.py
# With optional OpenCV and NumPy in the current Python:
python3 -B tests/check-mask-motion.py
python3 -B tests/check-live-ui.py --track
```

The benchmark verifies exact CFR presentation timestamps for a timed mask/effects fixture, records median synthetic preview/export time, and writes no project data. It is not a proxy for ScreenCaptureKit or AppKit playback. Repeat on a quiet machine before concluding performance changed. A 60 fps export of the demo preserves 60 fps presentation cadence but cannot add new motion detail to the 30 fps input. Actual capture quality, dropped frames, A/V synchronization, and scrubbing latency need a Mac.

For baseline draft-render cost versus edit location, use an existing synthetic 1080p/60 recording about 10 minutes long (never a real recording):

```sh
python3 -B tests/benchmark-long-draft.py /path/to/synthetic.mp4
```

The benchmark compares equal six-second edits at 12 and 552 seconds with alternating order; it validates decoded cadence and reports wall time, CPU time and per-process peak RSS. This measures draft rendering, not interactive scrubbing. Adjust `--late` for shorter fixtures.

To compare the Swift tracker from two builds on exactly the same synthetic
1080p/60 source, without timing the exporter:

```sh
python3 -B tests/benchmark-tracker.py --tracker /tmp/tracker-old --tracker /tmp/tracker-new
```

For a VFR seek-safety differential at a long gap, including an input
with different container and video start times:

```sh
python3 -B tests/check-seek-gap.py --tracker /tmp/stillframe-track-swift --probe-seek
```

Run on a quiet host. This prints wall time, CPU time, a per-process memory
high-water mark (not combined app RAM), and checks that positions and
lost intervals are identical. Add `--project-seconds 600 --start 540`
to measure a 60-second mask late in a 10-minute project.

For each maintenance pass: review automated output, select one narrow improvement if evidence warrants, test the actual affected route and rerun the regression check. Keep the last known-good source ZIP immutable. Build a new source ZIP only for tested changes:

```sh
python3 -B tests/source-release.py 0.2.0 /path/to/new-filename.zip
```

Do not conflate a source bundle with a signed installer or a native smoke-test result. See `QA.md` for Mac checks. Potential follow-ups: real native frame-drop triage, long project export/scrub performance, mask precision under different display scales, codec support and audio sync. Prefer measured regressions over speculative rewrites.


## Guarded late draft checks (0.5.6)

```sh
python3 -B tests/check-draft-fallback.py
python3 -B tests/check-bridge-draft-fallback.py --headless
python3 -B tests/check-draft-seek.py /path/to/synthetic-1080p60-10min.mp4 --matrix
```

Use only generated media. The benchmark compares the same render with and without guarded seeking and compares all decoded frame hashes and timestamps. To force sequential Draft previews, launch with `STILLFRAME_FAST_DRAFT=0`. Actual manual export is always on its previous path. Correct behavior on actual macOS capture devices remains a separate checklist.

For Motion Draft 60 only, 0.5.122 counts touching equal-rate 1× cuts as
their actual retained runs when the project previously exceeded the
eight-cut seek gate and still has 2–8 runs. This exception applies only
without masks, zooms, captions, camera or a separate mic. An events file
must have both pointer effects disabled. The multi-cut H.264, source
time, geometry, verified decoder entry and fallback predicates still
apply. A true ninth retained run, Draft 30, and manual export stay on
their previous paths. Regression: `python3 -B Render/test_draft_seek.py`.
The portable editor replay used an actual Split at 45.1 seconds and
byte-checked rerendered Draft and MP4. FFmpeg n7.1.6
[input seek reference](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/doc/ffmpeg.texi#L549-L556)
(LGPL-2.1-or-later core) informed the comparison only; no upstream code
or dependencies added.

To isolate the cost of individual media tracks in a late draft, run:

```sh
python3 -B tests/benchmark-draft-ingredients.py /path/to/synthetic-1080p60-10min.mp4
```

This profiles the sequential path for identical 6-second edits, then checks exact video timestamps and which exports contain audio. The extra tracks are generated, and reports separate wall time, CPU, and per-process peak RSS. The mask is static Solid; the benchmark does not measure tracking or masking safety. It does not measure native playback.


## Audio-aware guarded drafts (0.5.7)

```sh
python3 -B tests/check-av-draft-seek.py --long-source /path/to/synthetic-1080p60-10min.mp4
python3 -B tests/check-bridge-draft-fallback.py --av --headless
python3 -B tests/check-draft-fallback.py --av
```

Use only synthetic inputs. The A/B test uses `STILLFRAME_FAST_DRAFT_AUDIO=0` for the sequential reference; the candidate uses the default. It compares decoded frame hashes, audio samples and both presentation clocks. Camera, masks and manual export still use the old path, and native Mac capture remains unverified.

## Webcam-aware guarded drafts (0.5.8)

```sh
python3 -B tests/check-camera-draft-seek.py --long-source /path/to/synthetic-1080p60-10min.mp4
python3 -B tests/check-bridge-draft-fallback.py --camera --headless
```

The webcam A/B baseline sets `STILLFRAME_FAST_DRAFT_CAMERA=0`; the candidate uses the default. Check that only screen video seeks and compare composed decoded frames and timestamps, audio samples and audio presentation clocks. The audio switch still applies to projects with both audio and webcam. Masks and manual export do not seek. Test media must be synthetic.

## Delayed 1080p video and tracked masks (0.5.9)

With NumPy, OpenCV and a freshly compiled portable Swift tracker:

```sh
python3 -B tests/check-vfr-mask-hd.py --tracker /path/to/track
python3 -B tests/check-vfr-mask-hd.py --offset 0.375 --tracker /path/to/track
python3 -B tests/check-live-late-mask.py --tracker /path/to/track
python3 -B tests/check-live-late-mask.py --tracker /path/to/track --format-end-includes-gap
```

The fixture skips frames on a rapidly scrolling and dragged synthetic window. An identical nearby patch causes a loss of confidence. The positive control has no mask. Verify the visible marker, predicted full-screen fallback and exact frame times independently. With the older tracker, `--expect-rejection` reproduces the incorrect rejection in the live UI.

## Do not infer object identity from a frame gap

```sh
python3 -B tests/check-vfr-decoy-switch.py --tracker /path/to/default-swift-tracker
```

The original marked object changes appearance while an identical decoy moves to the position that a valid fast continuation would predict. The clock can prove that one input frame was missing; it cannot prove that the visually identical object is the same. The negative-control experiment exposed four synthetic marker frames. Use the zero-leak baseline as the release gate; keep the experiment out of the release. The working-tree check was added after the immutable 0.5.9 archive.

## Many-cut timeline and visual checks

```sh
node tests/benchmark-playback-index.mjs
python3 -B tests/check-live-indexed-timeline.py
python3 -B tests/check-live-indexed-timeline.py --direct --fps 60
python3 -B tests/check-live-indexed-timeline.py --direct --mixed
python3 -B tests/check-live-indexed-timeline.py --direct --mixed --fractional --fps 60
python3 -B tests/check-touching-cuts.py
# Report the known old render mismatch; this option is not a release gate.
python3 -B tests/check-live-indexed-timeline.py --root /path/to/0.5.9 --diagnose
```

The live regression stages 96 kept intervals in a private synthetic source. It checks the UI seeks in source and draft modes, rate changes and undo/redo, then verifies decoded per-cut colors and exact presentation times in the complete preview and MP4. Red in the output means a frame from a discarded interval entered the render. Keep the strict visual check for any future cut-clock change. The module benchmark only measures the timestamp lookup, not responsive playback.

The touching-cut oracle labels individual output samples with binary frame IDs through adjacent cuts, checks that sentinel frames in discarded source gaps never appear, and checks one-frame 30 fps slices. A valid count and cadence alone are not sufficient. Keep the source-selection and output-clock tree comparisons on the same integer AVTB ticks: changing only one tree can misroute entire spans. Single-cut edits, projects with any mask, and edits whose boundaries cannot be represented on that clock retain the original path.

## Several late cuts (guarded draft preview)

```sh
python3 -B tests/check-multi-draft-seek.py
python3 -B tests/check-multi-draft-seek.py --perf /path/to/synthetic-1080p60-60s.mp4
python3 -B tests/check-multi-draft-seek.py --perf /path/to/synthetic-1080p60-600s.mp4 --perf-av
python3 -B tests/check-bridge-draft-fallback.py --multi --camera --headless
python3 -B tests/check-multi-draft-threshold.py /path/to/synthetic-1080p60-60s.mp4
python3 -B tests/benchmark-multi-draft-static.py
```

The new route accepts two to eight kept intervals starting at or after 40 seconds, coded pixel area at least 1920 × 1080 (either orientation), and average source cadence at least 30000/1001 fps. The old single-cut gate is unchanged. The source must still be upright, zero-start avc1/H.264 MP4 or MOV without masks, and the existing decoder-entry and output checks must pass. Do not change the mask gate, sequential webcam/audio clocks, or the manual-export path. Review decoded image hashes, PCM and exact presentation timestamps against forced sequential rendering; keep failure/cancellation checks. The VFR+A/V case proves parity, not a speed claim. The lightweight counterexample stays sequential. A mostly static 1080p/30 case with a fourteen-second closed GOP, webcam, mic, and system audio verifies a usable entry at 28 seconds and a nearby rejected entry that must fall back. Measure total preview latency (including entry/output proof and fallback), aggregate CPU, and peak individual-process memory; the latter is not total app memory.

## Preview-ready status path

The preview action does not replace the renderer or media validation. The localhost bridge advertises an optional authenticated status wait while a preview is running. Up to four simultaneous waiters get the completed (or rejected) preview immediately after publication or get regular status after at most 600 ms. Ordinary status requests, idle polling, recording, and manual export retain their prior behavior. If the wait is unavailable, the editor falls back to ordinary status for that session. An edited project still invalidates the old draft; never publish a URL for an obsolete revision.

Repeat `python3 -B tests/check-bridge-draft-fallback.py --camera --headless --wait-status` to cover authenticated/local status, bounded held waits, encoder and audio recovery, and stale masked drafts. UI tests cover no extra waiting for idle/manual export and the fallback when a bridge cannot wait. To measure visible status latency, log click, spawn, validated output publication, the first terminal status response, and the editor’s ready message. Keep separate render and notification figures and compare with identical synthetic inputs; none of these checks proves native playback or recording latency on macOS.

## Screen decoder budget for high-rate drafts

Only the screen video input of eligible upright, unmasked MP4/MOV drafts may use four decoder threads. The existing H.264 gate retains its area threshold and exact average 30 or 30000/1001 fps or at least 50 fps average. The separate HEVC gate (0.5.138) requires both visible and coded dimensions exactly 3840 × 2160, exact average 60 fps and matching Main/yuv420p metadata (8-bit); Main 10 stays on auto. No physical CFR assertion or extra packet/frame probe. Manual export, camera/audio streams, seek-entry proof and output validation stay on their existing paths. Existing eligible failed fast-attempt rebuilds use the normal decoder; this is not a new universal retry policy. Set `STILLFRAME_LIMIT_DRAFT_DECODER=0` to force the ordinary decoder size; this is separate from the seek toggle.

```sh
python3 -B tests/check-draft-decoder-budget.py --rounds 4 /path/to/synthetic-1080p60-60s.mp4
python3 -B tests/check-bridge-draft-fallback.py --multi --camera --headless --wait-status
```

The differential generates an additional synthetic 4K source and compares alternating runs with decoded frame hashes, PCM and audio/video clocks. Peak RSS is maximum for a single process, not aggregate app memory. Keep the bridge checks that no decoder cap applies in HD previews, masked previews, manual exports or seek-failure fallback. A native macOS measurement remains separate.

## Title persistence and preview validity

A project title is library/editor metadata, not an input to video, sound, source selection, captions or export filenames. Persisted edits still advance the full project revision; only a title-only change leaves the separate preview-content revision unchanged. Any other field, including a mask edit, invalidates the preview; reopening a project keeps the existing reload behavior rather than reusing a previous session's draft. The authenticated title endpoint accepts only a project ID and title, then applies the title to current server contents. Other editor actions remain disabled while a preview is rendering. Older bridges that do not advertise this feature keep the previous behavior.

```sh
python3 -B tests/check-title-preview.py --headless
python3 -B tests/check-title-preview.py --diagnose --root /path/to/0.5.13
```

The real synthetic bridge test holds the renderer at a deterministic barrier and changes the title, then repeats with opaque-mask content changed. Verify both persisted metadata and the current draft URL, exact decoded A/V, invalidation of obsolete URLs, and no duplicate renderer. The headless UI adds in-flight rename and position/play state assertions; it does not establish native display timing.

## Source-to-draft navigation at a removed span

Opening a draft from a source point removed by a cut picks the next retained source segment; if only a removed tail remains, it lands at the draft endpoint. Kept points keep their existing mapping, and navigating a deleted frame while already in the draft can still leave the draft to inspect the original. No timeline structure or mask changes. The headless 96-cut test asserts the source/draft clocks and separately verifies actual decoded preview/export outputs. It does not measure native displayed frame or playback timing.

Refreshing an existing draft while remaining in draft mode keeps the current playable position; a first render still starts at the beginning. The live indexed test covers this independently from cut-boundary navigation.

If the user is watching Source after leaving a draft that is refreshing, a new draft URL updates availability only; it does not pause source playback, change the source clock or switch players. An explicitly selected player mode during a render takes priority over automatic opening. An ordinary first render still opens the draft at its start. The real title/preview harness holds the renderer during a mode switch and checks the source clock and paused/playing state after publication, then opens the new draft manually. This is a headless state test, not native Mac playback verification.

## Draft files after a failed refresh (0.5.17)

The active bridge retires the previous draft URL as soon as a refresh begins. If the encoder then fails, the old scratch preview must not accumulate on disk or be accessible through the job. The 0.5.17 bridge removes only the exact previous bridge-generated draft on job completion, whether the new encode succeeded or failed during normal operation. A shutdown interruption intentionally preserves the last completed draft. No directory sweep, no manual-export/source deletion and no changes to draft authorization, rendering or mask behavior.

`python3 -B tests/check-bridge-draft-fallback.py --camera --headless --wait-status` reproduces and checks the two-failure path after exercising stale mask invalidation. The old bridge left two generated drafts (43,707 bytes each in this fixture); the candidate left none when only the current draft should remain. Rendered mask output and audio are unchanged, and the test verifies original files and a synthetic manual export by SHA-256. Real macOS runtime and crash leftovers are outside this result.

Extended Linux verification: the bridge integration test and the 1080p60 multi-cut + webcam/mic recovery matrix with status waiting also passed. The complete Linux integration suite also passed before packaging.

When a refresh fails, the editor clears its now-invalid draft URL and returns to Source without moving the source playhead. The real editor test (`check-title-preview.py --headless`) deliberately fails the refresh while viewing the draft at 1.20 s, checks the Draft control is disabled and Source remains at 1.20 s, then verifies a retry reopens a working draft.

## Normal quit draft retention (0.5.18)

Linux synthetic runs across three completed-draft quit/reopen cycles retained 1, 2, and 3 temporary drafts before the change, and 0 after it. The exact current bridge-owned draft is retired only when there is a completed draft at normal quit; quitting during a render preserves the last completed draft (and existing all-current safety checks). No search for other files, no hard-kill or crash cleanup. `python3 -B tests/check-session-draft-retention.py` also verifies SHA-256 of the source, project and a manual export through all three cycles. The held-FFmpeg quit case confirms both encoder processes stop and restart can recreate identical output. This validation is not for macOS.

The Linux range regression (`python3 -B tests/check-paused-playback-range.py "$PWD" quit`, then `refresh`) holds the client after the first 4 KiB of a synthetic draft range. The fixture pads a valid synthetic MP4 with a legal free box to exceed socket buffers. A normal quit explicitly cancels active media responses; a refresh failure while still running may finish the open response byte-for-byte. The normal playback path and byte ranges are unchanged before quit. The regression also confirms restart and input/manual-export bytes.

## Pointer metadata demand

A render needs raw pointer events only for visible cursor/click effects or a visible camera that avoids clicks. Existing saved zoom edits do not depend on parsing pointer events during render. The selective read changes no draw or path math; a malformed optional log is ignored only when no feature needs it. To compare decoded outputs (and timings), use `python3 -B tests/check-pointer-event-demand.py --baseline /path/to/0.5.18 --rounds 5`; add `--full-length` for a synthetic 20-minute source. The fixture has no actual user recordings. Both the short render test with the full event log and the 20-minute source A/B are reported separately; the first is not a capture-duration benchmark.

## Backdrop geometry parity

Generate the same PPM raster with less work: emit solid rows as one byte run, reuse the horizontal distance, and calculate the hypotenuse only outside both sides of a rounded rectangle. Run `python3 -B tests/check-backdrop-parity.py /path/to/0.5.19` for 50 deterministic byte comparisons and `python3 -B tests/check-backdrop-render.py /path/to/0.5.19` for decoded draft/export checks. The Linux per-asset timings are separate from whole-preview timing, not native macOS measurements.

## Caption interval lookup parity

Render edit validation guarantees sorted non-overlapping cuts. For each cue, bisect the sorted cut ends then visit only intersecting cuts in original order; continue escaping ASS characters before emitting text. The original 0.5.20-era ASS-byte comparator called the pre-frame-clock five-argument API. After 0.5.97 that invocation is obsolete; it failed before comparison in the 0.5.165 rebase review. Do not count that historical result as a pass.

Current supplemental gate: `python3 -B tests/check-caption-index.py /path/to/current-frame-clock-baseline` (baseline must support all seven arguments). Keep the six seeded sizes up to 1,500 cuts/5,000 requested cues; exercise 15, 30 and 60 fps and the explicit frame count from the current Graph contract. Compare complete ASS bytes and boolean results against the current baseline. Independently invert every rational edited tick to source time, apply half-open cue intervals with original-row ordering, and verify each per-cut fragment, including empty-frame exclusion, canonical ASS timestamps strictly between positive adjacent ticks and literal Unicode/multiline escaping. Mutated synthetic ASS controls reject a one-tick onset shift, missing/duplicate fragment, overlapping order change, unescaped override and a merge of adjacent fragments that leaves sampled membership unchanged. The supplementary gate does not replace `Render/test_caption_clock.py` or actual decoded `python3 -B tests/check-caption-render-parity.py /path/to/current-frame-clock-baseline`. There is no timing threshold or performance, native or capture claim. No renderer, encoder, mask, audio or app version change.

## Transparent audio splits

For audio stretching only, coalesce adjacent source intervals when their endpoints and playback rates are exactly equal. Real gaps, even sub-frame ones, and rate changes remain separate. Group sample counts use the original accumulated output endpoints. Video, masks, captions and project cuts are not rewritten. Exercise tests/check-split-audio-continuity.py against 0.5.21 and compare tests/check-joined-audio-performance.py on synthetic fixtures. A constant-rate run may still have its own tempo-transient behavior; the change removes additional restart seams only.

The 96-way stress comparison uses video decode passthrough (no extra decoder-side vsync insertion) and compares all frame record timestamps/hash plus exact mixed PCM reference; five Linux paired runs were 3.441 → 2.107 s median for this particular adjacent 0.5× fixture. The wider set also covers delayed mic, mono pitch-preserving changes, normalization/noise reduction and tiny real gaps.

## Transparent video splits without masks

For plain source/camera video, normalize only touching equal-rate intervals before the source-frame selection clock. Keep the original cut objects for pointer/zoom/captions, and bypass this video normalization entirely if any project mask is present. Run `python3 -B tests/check-fractional-split-visual.py "$PWD" /path/to/0.5.22` to compare same-rate splits on 60000/1001 fps media, actual-gap/rate-change controls, exact masked output and delayed-camera preview/export. This tests output equivalence, not native playback latency.


## Very thin source canvas

In automatic source-aspect sizing only, add background margin when the shorter output edge would be below 64 px; the source layer retains its normal fit and the mask is still applied before compositing. Source-aspect drafts above 15:1 keep the 960 px long-edge budget (the bridge does not request a width when reported source metadata is beyond 15:1). Explicit requested dimensions retain existing validation. Run `python3 -B tests/check-live-thin-source.py` for genuine Linux headless draft/MP4/GIF from a horizontal 32:1 source, portrait 1:32 with opaque coverage, and decoded cadence. No native screen capture or display performance is proven by this fixture.


## Source caption lookup and standalone SRT

`UI/caption-preview.mjs` keeps the first overlapping source cue and exclusive end. On start-sorted overlapping lists of 64 or more, binary search on prefix maximum ends selects the first possible cue. Small overlapping or unsorted lists retain original-order scans; non-overlapping cues keep the existing binary search. `node tests/check-caption-preview.mjs` checks exact parity and times lookups only, not displaying native frames.

`formatEditedSrt` bisects cut endpoints for dense valid projects and restores original segment/cue order before stable timestamp sorting. Timing excludes disk writes and UI. Run `node tests/check-caption-sidecar-index.mjs /path/to/0.5.24` and `python3 -B tests/check-live-srt-index.py /path/to/0.5.24` for exact text and an actual editor-to-SRT export respectively. These changes do not touch the video renderer or mask policy.


## Dense caption lane

For the caption overview only, at 512 or more start-sorted cues, combine touching or overlapping blocks narrower than four CSS pixels into coverage runs. Do not fill gaps, mask changes, reorder cues or change hit-testing. Keep label-bearing blocks separate and draw the selected underlying cue. Normal small and unsorted lanes use their original geometry. `node tests/check-caption-lane.mjs` checks exact covered intervals and no compaction for several controls; the headless suite checks cue priority, selecting and deleting the actual underlying cue. Run `python3 -B tests/benchmark-caption-lane.py /path/to/0.5.25 "$PWD"` for the paired comparison. The synthetic dense-lane `nsh test --release --trace` evidence describes NSH tree work, not AppKit responsiveness or video decoder latency.


## Timeline range index
`UI/range-selection.mjs` returns exact-picked index, range overlap, and common speed from ordered validated cuts. For dense lists it caches the exclusive end of each equal-rate span and locates range endpoints without allocating an array on each handle movement. Equal rate does not close gaps or merge stored cuts. The exact-reference microbenchmark is `node tests/check-range-selection.mjs`. Compare the same headless fixture and accessibility assertions with `python3 -B tests/benchmark-range-selection-ui.py /path/to/0.5.26 "$PWD"`. The trace times summed commits after initial mount, not decoder latency or individual interactions. Source media, rendering, audio and masks are unchanged.

### Kiểm tra Split và Cut ở mép đoạn

`node tests/check-cut-controls.mjs` đối chiếu luật nút Split/Cut với cách quét cũ ở 0–2.048 đoạn, bao gồm hai mép và vùng trống. Ca NSH trong `UI/range-selection.test.tsx` thử tua tới/lùi, Split và hoàn tác. Đây chỉ là công việc trong editor, không đo lúc khung hình thực sự xuất hiện trên macOS.

### Tra vị trí trên lane Clip và Phụ đề

`node tests/check-lane-hit-index.mjs` so với quét cũ trên dải có khoảng trống, đoạn chạm nhau, phụ đề chồng nhau và thứ tự không chuẩn. Bài `UI/lane-hit.test.tsx` kiểm chọn rồi sửa đúng đối tượng thật. Phép đo helper chỉ nói về khâu tìm đối tượng, không phải độ trễ khi tua hay hiển thị video native.


## Giữ bản nháp khi kéo qua khoảng đã cắt

`UI/scrub.test.tsx` checks the same release point after both fast and held intermediate drags in Draft, including reverse direction, a tiny real gap, and tail clamping. Intermediate removed time keeps the last playable draft position; a final seek into removed source still opens Source as before. NSH headless checks the player mode and timeline clock, not displayed frames on macOS.


## Đọc thư viện dự án theo nhóm nhỏ

The local bridge reads and validates at most two manifests per Projects GET, retaining only their list metadata. Equal mtimes remain in directory enumeration order. There is no cache; changed and repaired manifests are picked up on the next request. `node --test tests/projects-bridge.test.mjs` uses a disposable library to check fresh metadata, stable ties, per-request concurrency, and independent handling of a missing/invalid file. This does not time macOS or video decoding.


## Tìm và mở dự án trong thư viện

Search filters only the visible display name and the eight-character project ID in the UI. It does not change the authenticated Projects API, send a request per key or automatically open a project. Show more adds 24 rows in existing order; Refresh retains the query and resets the shown count. The UI tests in `UI/library.test.tsx` cover empty and single result, unaccented Vietnamese, short ID, clear, refresh and opening the intended item. Node counts refer to one list commit in a Linux headless trace, not native frame time.


## Nhảy qua điểm dựng

The cut buttons navigate strictly among retained clip starts, with an existing Source-to-Draft mapping and a binary search on click. They do not select Range, rewrite project state, request a new render or navigate to a discarded gap. A one-segment timeline disables both controls. See `UI/edit-points.test.tsx` for both player clocks and repeated edge targets. Linux trace checks seek targets, not native displayed frames.

## Tải nguồn cho phiên quay mới

Clear the old source list before mounting the recorder after a successful New recording action. The initial Load sources uses fresh inventory without carrying over device choices. Refresh in the existing recorder does not silently pick another source. Two NSH regressions cover source disappearance and reordering, with optional input disabled. Tests and screenshot use synthetic device lists; native capture and device permissions remain unverified.

## Đồng bộ công tắc âm thanh và làm mới bản nháp

The System audio switch keeps its existing NSH semantics, disabled state, and default. The thumb aligns with the same checked value as the track color. Draft entry remains disabled from refresh acceptance until a valid replacement is confirmed. A rejected preflight still allows a confirmed existing preview; an unavailable status does not reuse a retired URL. Linux tests cover playback and time display in Source, late responses, keyboard activation, and both visual switch states. No native decoder validation.

## Giữ focus sau khi chỉnh timeline bằng bàn phím

After a focused keyboard action disables its own Split, Cut, Undo or Redo control, return focus to the timeline player. Pointer activation does not move focus to the player. Only capture available history commands locally on the stage; the timecode and other text inputs keep native text editing. Do not submit an edit when the history direction is empty or the editor is busy. Linux Web verification does not establish native macOS keyboard behavior.

## Giảm phần đọc trước cho nháp nhiều đoạn

The first eligible preview attempt groups neighboring audio branches without resetting timestamps. A one-second margin protects the unchanged per-run sample trim and retiming. Both AAC tracks, cut boundaries and workload must meet the gates; masks, manual exports and ordinary retries keep the flat graph. STILLFRAME_DRAFT_AUDIO_GROUPS=0 disables this path independently. Only an identified grouped-filter failure or eligible draft output validation failure permits a flat retry; do not retry storage errors or cancellation. See Render/test_draft_audio_groups.py. Linux evidence does not establish performance or timing on Mac.

## Giữ Draft khi thao tác không đổi timeline

Guard the current range speed, redundant trim and unsplittable keyboard Split before moving Range, updating history or saving. Mixed-rate selections and real Trim, Split and speed edits still follow the existing commit path. Tests compare preview mode, Range, playback, project writes and subsequent edit history on synthetic 96- and 200-segment timelines. No renderer, model or mask changes.

## Tính bước tua liên tục từ mốc ban đầu

Accumulate the integer seek step count from a fixed source or draft anchor, not from the previous converted timestamp. Direct seeks, playback and timeline changes invalidate the current keyboard run. Do not use an epsilon to snap typed times or trim boundaries. The cut regression at a mixed-rate boundary uses 200 synthetic segments and verifies that no unintended microscopic clip is written.

## Seeking while editing captions (0.5.45)

Check the same selected cue and two positions in a blank lane while editing.
These seeks must keep the unsaved caption text, including an intentionally
empty value, without saving the project or recording an undo step. Selecting
a different cue must load its own text; explicit Update/Add must still save.
Native text editing and interactions remain on the macOS QA checklist.

## Dense video lane visibility (0.5.46)

Use a synthetic project with short retained clips and actual removed gaps.
Compare the Video lane before and after resizing, including widths below and
above three layout points per clip. Verify both clip fill and blank gaps;
do not enforce a minimum width or modify hit tests for appearance. Check the
existing cut/seek behavior separately from the visual comparison.

## Unapplied caption status (0.5.47)

An unapplied caption draft must not show “All changes saved” when otherwise
idle. Test text edits, a blank existing cue, an empty/new cue, a range
without retained video, and real status messages taking priority. Typing
must not save, and explicit Add/Update/Delete must not change behavior.

## Scrubber release and repeated player seeks (0.5.48)

Run `python3 -B tests/check-scrub-seeks.py` with NSH on PATH in addition
to the usual suite. It compares actual release-build player commands across
14 mixed Source/Draft gestures. Verify the final target when dragging faster
than the seek throttle, switching media, entering a cut gap, cancelling or
starting playback. Distinguish command counts from native decoding latency.

## Leaving an editor with an unapplied caption (0.5.49)

Check Projects, its shortcut and New recording with and without unapplied
caption text, including text entered during a pending list request. Escape,
dismissing, or Stay must keep the editor and draft; accepting discard must
never apply the text. A failed project list/save must leave the editor intact.
Close/Quit and moving between subtitle cues are not changed in this release.

## Measuring range-only updates (0.5.50)

Run `python3 -B tests/check-range-updates.py` with NSH on PATH alongside
the baseline suite. Compare the same Range movements at 96 and 512 clips,
including moves that leave selection unchanged and real selection changes.
Report UI operation counts separately from latency, rendering and FPS.

## Accessible project opening (0.5.51)

Check Open button accessibility names for duplicate titles and blank titles,
including unaccented search, pagination and refresh after a rename. Confirm
button activation opens the correct project. NSH Web DOM evidence alone
does not verify native VoiceOver announcements or focus.

## Keyboard pagination in Projects (0.5.52)

From a filtered list with more than 48 results, activate Show more by
keyboard. Verify the first newly included project is visible and focused,
Tab and Shift+Tab reach its neighbors, and Enter opens the correct ID.
Check pointer behavior separately and ensure refresh or filter changes
cannot apply a stale focus target. NSH Web focus is not native VoiceOver.

## Reapplying appearance settings (0.5.53)

Check exact repeats of the effective style in a paused and playing Draft.
The selection, playback position and draft must be preserved without
saving. Check that actual changes still invalidate the draft and undo
properly. Do not normalize custom values on this path.

## Focus after starting a Draft (0.5.54)

Activate Render preview and Refresh draft with Enter and Space. Once
the button disables, use the timeline arrow keys without an extra Tab.
Check that moving to a different control while rendering is respected
on completion and that pointer use does not receive the keyboard focus
handoff. Use a synthetic project and verify one preview request only.

## Latest frame while a paused seek is held (0.5.55)

After a move is coalesced, pause the pointer without releasing. Verify
one catch-up to the most recent target, no repeated seek on release,
continuous motion uses the prior cadence, and a removed gap does not
switch modes until release. Verify clearing pending work on player and
project replacement, playback, cancellation or unmount. Range drags
must not gain seek requests. Report browser callback timing separately
from display latency on macOS.

## Selection update work in the subtitle lane (0.5.56)

Use gapped cue lists (48, 500 and 1,000) as well as adjacent cues that
merge visually. Check Next/Previous, deselection and remount with the
same colors, clock and mounted node count. Current caption edits must
remain pending until applied or explicitly discarded. Trace NSH style
operations separately from timing and memory; do not infer Mac FPS.

## Unapplied subtitles across other undo steps (0.5.57)

For the same source and captions, verify unrelated aspect or cut
undo/redo preserves a pending edit, including New and explicit empty
text, without writing that draft. A cut can make the range temporarily
unusable; do not move the draft, and keep edit actions disabled there.
When the saved cue list really changes, keep the existing history
semantics rather than attaching the draft to a different cue.

## Confirm subtitle-history changes with a pending draft (0.5.58)

Peek at the next undo/redo snapshot without mutating history. If a
meaningful caption draft would be lost, Stay and dismissal must preserve
input and history without a request; confirmation applies exactly the
current requested history step, not the draft. Reject stale results if
selection, range, project, draft or history changes while waiting. An
unrelated history step still preserves the draft without a dialog.

## Escape scope during capture countdown (0.5.59)

Keep the window Escape shortcut only while a synthetic capture
countdown is active. On Web, use Escape on the caption-history prompt
when idle: it must dismiss without a write, with the draft kept. Check
three- and five-second cancel, repeated starts and one normal expiry
in fixture scope; do not start a real recording from Linux.

## Focus after an edit-point jump (0.5.60)

Check Prev cut at the first cut boundary, Next cut at the last and
the Go button after a valid typed time. A keyboard-activated action
that disables itself should return focus to the timeline. Do not take
focus on pointer actions, while the button stays enabled, or from
the timecode field on Enter. Check one seek, unchanged Range and no
project write; cover Source and the Draft clock in fixtures.

## Reopening projects with saved masks (0.5.61)

From Projects, open synthetic projects with no mask, static masks, and
tracked masks with and without known frames. Preview mode/source accessors
must exist before an eager overlay computation. Keep the current Source
fallback and don't add a live overlay on an already rendered Draft.
Fixes to editor initialization must not change the mask or export policy.

## Reselecting the active Region (0.5.62)

Verify a custom crop survives pointer and keyboard selection of the
active Region tab, including source refresh. For a blank or off-screen
crop, keep Start disabled; do not silently replace it with a larger
default crop. Explicit Reset, genuine mode changes and selection of
another display retain the current setup rules. Use synthetic sources
only for Linux checks.

## Exact typed endpoint on the Draft clock (0.5.63)

Test the three-cut floating-point duration that displays 2.00 but sums
just below it. Typing the true endpoint should clamp to the existing
model endpoint. A real overshoot, including 1 ns in the small fixture,
still fails, and Source keeps its existing boundary. Verify Go and
field submit, mixed rates, unchanged Range and one seek only.

## Timecode warnings do not replace operation status (0.5.64)

Submit an invalid time and then correct it with both the field and Go.
Only the inline timecode warning should clear. Keep previous export
receipts (including Copy path), real preview/save details and offline
status. Test a late operation result while the field is invalid. Keep
the timing model unchanged, with zero seek on invalid input and one
seek for a successful correction.

## Selection update work in the Zoom lane (0.5.65)

Compare separated Zoom lists of 48 and 500 against the same 96/512 cuts.
Check selecting each direction, deselection and remount: visual styles,
hit targets and seek count must match, with no project POST. Compare
NSH trace work separately from native timing and memory.

## Recovery guidance for a capture source that changed (0.5.66)

Preserve the original error. Check a locally acknowledged Start that moves
from starting to error, with the matching display/window/region and only the
exact helper source-preflight messages. Use Refresh sources manually and
select a valid source or reset an invalid crop. Verify the UI never adds a
new request, retries, changes the source itself, or guesses that permissions
or unavailable devices are a stale capture source. A Web fixture does not
validate ScreenCaptureKit or recording permission behavior.

## Frame filters during a pending Draft preview (0.5.67)

Verify Natural, Warm and Mono are disabled and skipped by Tab only during a
pending preview. They must recover on success or failure, without queuing a
filter edit or taking focus from the timecode field. Check pointer and keyboard
start and a short status interruption. Keep autosave, player and mask logic
unchanged. A Web check does not validate macOS keyboard or VoiceOver behavior.

## Timeline button updates while the playhead moves (0.5.68)

Compare five playhead-dependent disabled flags during paused drag and ordinary
progress: previous/next cut, In, Out, and Split. Recheck busy state,
boundaries and transitions across cuts, undo, Source/Draft and keyboard
focus. Compare counts with the same ordered fixture and no project write;
do not infer native render time or FPS from the NSH dispatch count.

## Mix audio switches while project editing is busy (0.5.69)

Only the microphone noise reduction and audio normalization switches reflect
the existing editor lock. Check a press before debounced autosave, a press
during the request, a keyboard pass, and an explicit Save retry following an
I/O error. Preserve the value and error after a failed write. Do not enqueue
another edit or focus a switch automatically. Other switches, save timing,
audio DSP and mask rules are unchanged. Native macOS remains unverified.

## Delayed webcam start in Draft and export (0.5.70)

For a MOV/MP4 H.264 camera with a positive consistent stream origin, map
the first usable camera frame into retained source cuts and gate the final
camera composite, including its border. Test empty edits, dropped gaps,
fractional times, timing after a draft seek, real encoded black and zero or
unknown origins. Preserve later frames, audio PCM, frame count, masks and
the existing decoder path. Mac capture writer behavior on a device remains
to be tested.

## Audio level controls across an editor lock (0.5.71)

Check the two audio Adjust controls and their ± buttons under the existing
busy predicate. A scrub that started before the lock cannot commit a stale
value on a post-lock release. Check end, cancel, and a new input after unlock;
preserve autosave and unrelated control focus. The Web thumb can still follow
a pointer already held during the lock until release or cancellation; the
readout and stored value must remain truthful. Native macOS is unverified.

## Appearance switches across editor busy states (0.5.72)

Check the seven camera, pointer and appearance toggles under the existing
busy predicate during Preview, Export and Save. Off and on values must
stay visible, locked controls cannot take Tab or activate, and idle input
and explicit save retry retain existing behavior. Keep output, player,
autosave and mask logic unchanged. Native macOS remains unverified.

## Direct appearance edits and color drafts during editor jobs (0.5.73)

Check Frame and Camera shape/position, preset swatches, color Apply and
the relevant sliders under the existing edit lock. Leave the text field
editable and retain its value on a blocked Enter or Apply while it stays
mounted. Do not stage a command or save automatically. Verify idle or
post-lock explicit Apply, failed Save and manual retry, no stale drag
write on release or cancellation, and stable keyboard focus. Leave
preview filter buttons, audio, mask and render behavior unchanged.

## Preserve an unapplied cue when replacing captions (0.5.74)

Open a saved cue, stage an unapplied edit, paste replacement SRT, then
cancel or escape. The selected cue, source range, clock and pending text
stay unchanged, including on rejected SRT. Recheck a changed draft before
dispatch, an authorized success, and newly typed text after dispatch.
Do not treat a draft as saved or attach it to a replacement cue at the
same index. No change to timeline mapping, export or mask logic.

## Millisecond boundaries in standalone SRT export (0.5.75)

Keep ordinary rounded timestamps and retain existing order. Place a
collapsed positive fragment in a legal 1 ms interval only when its retained
cut and original caption relationships permit it. Check leading and trailing
cuts, coincident and overlapping cues, both formatter paths, and a round
trip through the SRT parser. If no safe interval exists, report the timing
conflict before any output write or path receipt. Do not touch video burn-in
or try to infer a wider interval.

## Render error labels for Draft versus export (0.5.76)

Use the explicit preview job flag rather than the MP4 quality preset: a
manual export at Draft quality is still an export. Preserve the diagnostic
text and exit codes (1 on failure, 130 on cancellation), and leave actionable
storage and process errors unchanged. If the child fails silently or leaves no
output, report the matching generic label without adding a retry. Recheck
missing mic, failed refresh, manual retry, preserved Source clock/range and
retired draft files in a disposable project; do not touch mask or export
settings.

## Export receipts and late local replies (0.5.77)

The paired UI and bridge match export status by project, request ID and
single-use slot. The slot is scoped to a bridge session, rotated on accepting
an export, changing the project or saving new project contents. An accepted
correlated job is visible before the first snapshot write, even if disk setup
then fails. The slot and request ID are not credentials; existing loopback and
session authentication still apply. Legacy local callers may omit all three
fields together; they keep their prior setup-failure status behavior.

If the POST outcome is ambiguous, check status, never replay the POST
automatically, and use the existing offline poll on connection loss. Never
show “Saved” or “Copy path” from a different job. If status is unconfirmed,
ask the user to check project outputs before retrying. The slot also rejects
late original submissions racing a deliberate retry against the same slot.
Keep the tests for project switch, save, stale ID/slot, finished-before-check,
lost status, disk-full setup, and byte-identical video after recovery.

## Consume debounced saves when an operation has already tried (0.5.78)

A scheduled save belongs to the originating project and exact edit. Any
operation that starts saving that edit consumes the matching pending timer,
including on rejection or an unconfirmed response. Do not silently retry or
mark the edit clean without a successful reply. A later deliberate edit
gets a new timer; replacing the active project or disposing the app
invalidates pending work. A failed flush does not navigate to the library
or open another project. Preserve explicit retry, Undo, source media,
caption drafts and export receipts. Test quickly and slowly rejected saves
on both sides of the existing 1.1 second debounce.

## Focus during a Web Mix level keyboard autosave (0.5.79)

Only System audio or Microphone can retain a focusable slider during its
own keyboard-triggered autosave. Tie the owner to the debounced edit
snapshot; do not carry it across title or other edits, manual Save, project
switch, preview or export. Show the busy state and lock pointer and keyboard
writes; do not queue keys or restore focus programmatically. Test the next
key after save, Tab away, held or cancelled pointer surviving a lock, save
failure without retry, and no cross-channel edit. The native host controls
and the bridge, renderer, and mask paths are unchanged.

## Stage a bounded SRT selection in Web (0.5.80)

The Web Text panel may request one manually selected .srt through the
pinned NSH picker. The explicit 256 KiB limit applies before reading any
file bytes and is below the existing subtitle and JSON limits, including
sixfold worst-case JSON escaping. Reject too-large, wrong-extension,
unreadable or malformed UTF-8 selections; do not use or report any file
path or selected contents. The draft is still local until Import from
text and, when applicable, Replace. Keep Paste SRT available and do not
overwrite nonempty text or an unapplied cue. Discard a reply when its local
editor, tab, project or draft has changed. Native continues with Paste SRT;
no change to the bridge, renderer, masks or import parser.

## Safe final output errors (0.5.81)

Only handle filesystem failures when setting private permissions on the
validated staged media or renaming it into place. Do not include either
absolute path in user-facing errors. Distinguish a conflicting file/folder
from denied writes, and preserve the existing disk-full and quota result.
The operation-specific Preview/Export prefix still applies to other failures.
Do not retry a publish failure or remove an external blocker, older output,
or working Draft. Keep the renderer/validation/rename sequence and the export
receipt lifecycle. Test with a genuinely blocked destination and a manual retry.

## Local SRT draft when opening Projects (0.5.82)

Check after listing projects and again at navigation. Leave the ordinary cue
prompt first; when both drafts exist, mention both. Stay, Escape or an outdated
confirmation keeps the editor and both drafts. Do not send the draft to the
shell or the bridge from this path: the editor exposes only the identity of a
nonblank local buffer. Clearing the field is not a project edit. After the
current project confirms an explicit import, clear only the submitted text;
keep text entered during that request if different. No implicit import or
project mutation, no persistent draft storage, and no changes to other exit
paths, masks, renderer or permissions. macOS interaction is not exercised by
the Linux tests.


## Explicitly exclude a missing webcam (0.5.83)

Only a missing canonical camera.mov may be omitted when style.showCamera is
exactly false. Use a non-following filesystem check to distinguish absence
from an existing directory or symlink. A malformed, external or dangling
reference still goes through ordinary validation; a missing camera with the
switch on (or omitted) still fails. Keep the missing original name reserved
and do not edit any asset reference or delete media. Test a screen-only draft
and export with the webcam off, then restore the synthetic webcam and confirm
it appears when explicitly enabled. No automatic retry, and no change to
masks, captured audio, or other missing inputs.


## Media recovery after a preview connection loss (0.5.84, Web)

On a failed preview POST followed by a failed status GET, do not replay any
mutation. Drop the visible draft URL. The next authenticated status may
re-enable Draft only on the same editor project and matching slot/source,
with a completed preview receipt. The old URL requires the old revision;
a new revision also requires a new URL. Never reselect a player on recovery.
Use the Source and Draft clocks already tracked by the editor.

For a player error while the connected Web editor is idle, Reload video
replaces the current video node only and loads the same validated media URL
again, paused. Late events from a replaced instance must not move the clock
or clear the current error. An undecodable file still shows an error, with
no automatic retry. Browser Range requests for one player are not app
retries. Never put the URL, credentials or raw player error in the hint.


## Web-only two-color Source guide (0.5.85)

The renderer blends normalized x and y equally. In the Web Source guide,
calculate the CSS angle from the fitted canvas dimensions: a normalized
horizontal step and a normalized vertical step must have equal projection
onto the gradient line. This is paint only, not media, storage or a
renderer change. Keep the native guide angle and the path for a solid fill.
Probe screenshots from actual packaged Web at portrait, landscape and
square sizes; sample background away from the source picture, shadow,
rounded edges and stroke. Compare the matching Draft and export bytes
against the prior release. Layout changes must not rebuild media or save.

## Global tracking-gap Review (0.5.86)

Consecutive global Review presses walk the existing start/mask-order warning list by mask ordinal and kept source interval, even when a previous seek's midpoint passes the next warning's start. The editor drops that cursor on a new play, seek, view, mask or cut intent. Per-mask Inspect still uses chronological selection within its mask. Navigation changes neither the saved project nor fail-closed rendering. Run the NSH gap-review.test.tsx regressions from the release suite; validate with synthetic nested, coincident and disjoint gaps in the packaged Web app. Native macOS remains unverified.

## Draft sampling after aligned cuts (0.5.87)

A valid 30 fps PTS sequence did not prove smooth source sampling: a 60 Hz screen could produce IDs 0, 2, 5, 6, 8, 11. The first `fps=60` filter already maps the actual decoded PTS (including VFR) to the screen timeline. Odd 60 Hz ticks on a 1× edit lie exactly halfway between 30 Hz ticks. The integer microsecond representation and subsequent PTS arithmetic can put some just below that tie. After the original select and setpts operations, `settb=1/60` restores their nearest 60 Hz tick before the final 30 Hz sampling. This is a time-base conversion, not a decoder pass, source-rate inference, or fallback encode.

The original 0.5.87–0.5.126 route was limited to local H.264 MP4 draft preview jobs at 30 fps, with an upright, zero-start H.264 MOV/MP4 screen as the only asset (embedded system audio allowed). Exclude omitted as well as present cameras, all masks/tracking, separate mic, pointer event files, zoom, captions and input seeks. The 0.5.87 path was Natural-only. Since 0.5.88, an explicit allowlist includes Mono and Warm: both are fixed per-frame planar LUTs applied after the screen grid. Their existing pixel math and limited-range behavior are unchanged. Do not generalize this allowlist to new effects or move grades before the grid. Keep the existing integer AVTB cut gate on at least two distinct source runs. Every original boundary must round-trip exactly through `round(t * 30) / 30`; every rate must equal 1. No millisecond snapping. Each retained run then contains whole pairs of 60 Hz ticks, so edited tick 2k corresponds to draft tick k. Through 0.5.126 manual exports, even at draft quality, used the old path; see 0.5.127 below for the narrow Natural manual export extension. Do not infer cadence from avg_frame_rate.

Run `python3 -B Render/test_draft_grid.py`. Decode IDs, not just PTS; compare the independently quantized input clock and the even ticks of a real 60 fps MP4. Include a VFR source with a misleadingly exact 60 fps average. Check odd and fractional boundaries, masks, late starts and camera projects against the previous version before broadening the gate. The 1440p screen and system-audio test is synthetic; this does not establish macOS playback, capture latency or an encoding speed improvement.


To check a grade, run the same command above. The tests verify decoded source frame IDs on the 30/60 grids for Natural, Mono and Warm with CFR and deliberately irregular H.264 inputs, and exact YUV bytes and VFR PTS across the grade alone. Also exercise NSH Web changing Natural → Mono → Warm → Natural with a real loopback bridge. Each actual change retires the old URL; repeated selection must not save or render. Compare manual exports, PCM and excluded paths byte-for-byte against 0.5.87.

## Draft completion after editing during a lost reply (0.5.89)

The editor can accept a content edit while a preview POST and immediate
status check are unconfirmed. The bridge can still be rendering the last
saved project. A later running-to-done status is not proof that its video
represents those unsaved edits. Require the same editor project and Source,
no outstanding content edit, and a matching observed run before publishing
a Draft from completion. A Web reconnect also checks the interrupted slot
when it recovers an existing Draft or an in-progress refresh. An unverified
running status must not become confirmed merely because it was polled again.
Keep title-only changes separate and allow the normal connected title-save
case, which can rotate the slot without changing frames.

Test a genuinely accepted refresh with its reply and the first status reply
dropped at the client. Change speed to 2× while offline, then let the UI see
the old render still running through its save debounce. Completion should
leave Source selected and Draft disabled, with the edit pending and no retry.
A manual save must retire the old URL; a deliberate rebuild must produce the
new duration on both tracks. Also check normal completion, matching clean
reconnect, already-finished reconnect, title-only saves, foreign slot or
project, and an acknowledged job whose status temporarily stops responding.
Do not change the bridge, renderer, permanent project data format or mask
behavior for these tests. The packaged Web evidence does not verify macOS.


## Frame color filters across the existing edit lock (0.5.90)

Keep Natural, Mono and Warm disabled while any editor job blocks appearance
edits. Retain the explicit pending-preview guard as well. In packed Web,
check Tab and pointer affordance during autosave and active export, and
verify a blocked choice adds no write, is not replayed, and leaves no
obsolete wait message after a successful save. Confirm the selected color,
explicit Save after failure, and real preview/export artifacts. Keep native
focus handling, renderer and project persistence unchanged; Web accessibility
checks do not verify VoiceOver or native behavior.

### Zoom gesture ownership (0.5.91)

The magnification and X/Y focus sliders bind a drag to one editor, immutable
project edit, selected zoom and uninterrupted editable Zoom tab. A stale
release is not a project edit; changing back to the same selection or
unlocking cannot revive it. Keep the gesture guard opt-in for these controls.

Regression: test the three sliders with two synthetic zooms and mixed-speed
cuts. Drag the first zoom, keep holding the mouse, use Shift+Tab and Enter
to choose Next, then release. There must be no project POST or change to
either zoom. Repeat through Frame → Zoom, Next → Previous, Delete → First,
and a save that finishes before the release. A new valid drag, ArrowRight
on the actual slider thumb, and Undo each persist once. Compare decoded
frames and exact MP4 bytes after a rejected gesture. The NSH test file
`UI/zoom-gesture.test.tsx` covers the simulated headless path; also check the
real packaged Web player and bridge. Do not change the renderer or masks to
fix a gesture ownership bug, or treat this as native macOS validation.

### Standalone SRT cue text (0.5.92)

Export treats empty or ASCII-space/tab-only lines inside each cue body as
separator-like and removes them in the sidecar only. Leave other text,
including indentation, accents, nonbreaking spaces and single line breaks
(LF/CRLF/CR), alone. The source caption, burn-in renderer, import validation,
cue numbering, cut mapping, and 1 ms timing repair do not change. Import
already flattens cue whitespace. Exported times refer to the edited video;
use a matching edited source for reimport when playback alignment matters.
Use tests/subtitles.test.mjs for ordinary byte parity, dense and small cut
paths, whitespace/EOL pairs, and timing conflicts. On packed Web, edit a
caption across mixed-rate cuts, export it and verify that the app accepts
its own sidecar. Check that export alone does not save the project or
rerender video, and a rejected malformed SRT still leaves the draft intact.

### Appearance slider focus across own Web autosave (0.5.93)

Padding, Corners, Border, Camera size and Camera border opt in. Only a
Web keyboard edit's scheduled autosave can keep its initiating slider
focusable with a Saving label. The token is local to the mounted slider;
there is no focus call on completion. Keep edits and the adjust buttons
locked; an unrelated save, click or drag does not get keyboard ownership.
If the panel is unmounted, its replacement does not own the pending save.
Animation, render settings, audio mixing, Zoom gestures and native behavior
do not change. Under a save error keep the visible edit, allow an explicit
Save or a fresh key, and never replay a blocked input.

Run appearance-key-focus.test.tsx plus the Mix and Zoom tests. On packed
Web, Tab to the thumb, change once, await acknowledgement, then press
another arrow without refocusing. Exercise two window sizes, real held
acknowledgements, a rejected save, mouse release through an unrelated save,
deliberate Tab/pointer/blur and switching projects. Compare the 9:16 Draft,
MP4 and decoded audio against 0.5.92 for the same saved style.

### Pointer and click cut boundaries (0.5.94)

The pointer compositor uses the first output frame at or after each exact
decimal cut boundary; the last cut remains the fallback for the tail.
Fixed-point frame bounds are outward-rounded. Only an ambiguous ceiling
uses the rational prefix, never a global time tolerance or per-frame
rational arithmetic. The existing source-time interpolation, event
lookahead and halo lifetime still apply inside the selected cut. Since
0.5.147, only unmasked exactly touching equal-rate pieces may share the
pointer event window; the selected cut and source clock stay unchanged. Do not
reuse this change to relax the renderer's video, audio or privacy clocks.

Run `python3 -B Render/test_pointer_clock.py` for 15/24/30/59/60-fps
clocks, mixed rates, ±1 ns and cuts shorter than one frame. On packaged
Web with an authenticated bridge, render a labeled 60 Hz synthetic
source at 30 fps with both effects, each alone, and neither. Compare the
first frames around exact and fractional cuts in both Draft and MP4;
check source-frame order, PCM, PTS and an ordinary unaffected control.

### Exact Source keyboard step grid (0.5.95)

Only Source arrow runs starting on an exact existing 1/30-second grid
position use integer tick addition before dividing. This grid belongs to
the keyboard, not the recording or export frame rate. No epsilon or
minimum clip duration is added. Do not alter typed seeks, off-grid
anchors, Draft clock conversion, saved edits or render behavior.

Run the NSH `keyboard-steps.test.tsx` cases. In the packed Web editor,
open kept ranges [0, 2.3), [3.4, 3.7), [5.4, 7.4) with known source frame
IDs and 48 kHz audio. From 3.4 in Source, press right nine times, then S.
Check disabled Split, unchanged Range, saved project and cached Draft
with no POST. Compare a typed 3.7 and the equivalent Draft seam.
Verify an intentional off-grid seek still permits a split, then check
a normal Split/Cut/Trim with Undo/Redo and compare decoded frame IDs,
PTS and PCM for two gaps. A fixture at 60 fps must still use 1/30-second
key steps, and its frame IDs differ from the 30 fps fixture. Native
macOS keyboard behavior and real capture are not verified by these tests.

### Exact millisecond input for SRT round trips (0.5.96)

SRT timestamps accumulate integer milliseconds across hours, minutes and
seconds, then divide once. The supported four-digit hour range remains
exact in integer arithmetic. Do not add a fuzzy intersection to the
export formatter or round typed project times. The real no-slot error,
source clock for import, edited clock for export and line folding remain.

Use a three-second source split at 1.14 s and 1.15 s, with both touching
1× segments kept so both clocks agree. Export, import replacing captions,
and export again. Require exact UTF-8 bytes for a single-line cue;
for an authored multiline cue with an internal whitespace-only
spacer, compare both time boundaries and the unchanged import text
normalization documented in 0.5.92 rather than comparing authored
line breaks. Recheck an occupied one-millisecond source cue at 4×
still rejects without changing earlier sidecars or the project.
Run `node --test tests/subtitles.test.mjs` for a 5,999-split matrix and
hour/minute limits. Compare real packed bridge export/import and smoke
test Draft/MP4 pixels, PTS and PCM against the last tested release.

### Frame-aligned burned captions (0.5.97)

Keep ASS text, layer order and clipped spans. Project caption time is still
source time, and Source guides and standalone SRT are not burn-in clocks.
For the five editor speeds, build the edited clock from exact decimal cut
coordinates. After intersecting each cue with kept cuts, use the first
frame at or after each endpoint. An empty frame range emits no Dialogue.
For CFR frame n>0 the last ASS centisecond strictly before n/fps is still
strictly after the previous frame for integer fps≤60. Use 0 for frame zero.
Only the ASS Dialogue thresholds change; never retime a compositor,
change the mask graph, or add a subtitle filter to a frame-empty result.
Valid hand-authored speeds outside the editor keep their prior behavior.
59.94 Hz source footage is valid; render output presets are integer rates.

Use `python3 -B Render/test_caption_clock.py` for exact frame membership,
disjoint/overlapping cuts and cues, no-frame cases, and actual filter-input
CFR PTS. Compare ordinary packed Web/SRT import, Draft and MP4 30/60
against the 66–266 ms cue, 60–260 ms control and an interval containing
exactly one frame. A sidecar comparison alone cannot verify burn-in.

### Pointer-only placement in the Web Zoom canvas (0.5.98)

When a manual zoom is selected in Source, the Web placement canvas is
not a Tab stop. Ignore a keyboard-synthesized press (click count zero)
on that canvas rather than inventing a source coordinate. Do not reject
a real pointer coordinate of zero. Other player shortcuts and the native
view follow their original path; the two named focus sliders are still
reachable by keyboard.

Run `UI/zoom-gesture.test.tsx`. On packaged Web with the real bridge and
two synthetic zooms, start with an off-center focus, tab through it,
and exercise Enter and Space separately. There must be no autosave or
history item. Check a real pointer and touchscreen placement near (0,0),
arrow adjustment, Undo, and ordinary playback outside placement mode.
Compare Draft and MP4 frames, PTS and PCM for equivalent saved projects.

### Clipboard ownership after export (0.5.99)

A displayed export path represents one receipt, not just a string. A
clipboard result may update the footer only while the same receipt and
latest copy attempt are current. Opening Projects or another project,
starting a later export, or replacing the saved path supersedes it even
if a later receipt uses the same filename. Do not cancel or overwrite an
already requested clipboard write; its result simply cannot alter another
receipt. If the current request fails, retain the selectable path and Copy
path button so an explicit retry or manual copy remains possible. This
does not change bridge/media/export behavior or native clipboard policy.

Use headless controlled clipboard results plus real packaged Web with two
distinct synthetic projects and actual H.264/AAC exports. Hold/release
only browser clipboard acknowledgements; verify trusted real writes and
failure with the browser's fallback declined, then verify one output per
explicit export, prior files intact, exact frame/PTS/PCM parity and no
project edit. Native clipboard behavior needs a Mac.

### Local transcript receipt and uncertain acknowledgement (0.5.100)

Supported bridges advertise transcriptionReceipts. A request with a complete
project ID, slot and request ID consumes the slot only on acceptance and
publishes its own matching running/done/error receipt. A deliberate reopen
rotates the slot; an old request cannot later affect the same or a different
project. Clients without the capability retain the earlier endpoint
contract. A definite validation response stays an error. After ambiguous
transport, get status without re-running transcription. Only adopt a matching
receipt for the open project. If status is idle, unavailable, or unrelated,
keep the editor fenced against writes until a confirmed receipt appears or the
project is deliberately reopened through Projects; reconnect checks do not
send a second transcription. Never infer ownership from captions alone.

The test uses a local deterministic SRT emitter after real microphone
extraction, not Whisper recognition. Confirm old preview retirement only
for the actual successful content change, manual SRT text still editable,
capsule output/PCM, Undo/Redo, before-dispatch and after-acceptance failure,
delayed old-slot submission and equivalent media on the ordinary path.

### Existing-project save diagnostics (0.5.101)

Only direct content/title saves translate unexpected errors from the atomic
write to the existing project settings. A real rename-over-directory of
`project.json` gives an actionable path-free message; other raw write errors
from these two save routes give generic guidance, while known storage/quota
and validation responses retain their existing statuses and messages. Do
not change failures for rendering, loading, other project mutations or
validation. Do not move/replace an external blocker or make an automatic
retry. Keep the dirty edit, history, current-project ownership and old
render receipts subject to the existing validity rules. Test with a
directory at the actual destination and with controlled unexpected I/O.

### Original capture cadence baseline (0.5.102)

Prioritize smooth original recordings, especially fast scrolling and window movement. Keep source, system/mic audio, and A/V clock intact. Local speech recognition is basic maintenance, not the priority. Distinguish original recording PTS from the fixed-rate Draft/export clocks. Do not change ScreenCaptureKit or encoder settings based on Linux or average-FPS evidence alone.

Run `python3 -B tests/test_capture_motion.py` and use the [offline measurement procedure](../Capture/README.md#read-only-recording-cadence-check). The measurement is opt-in and has no capture hot-path work; it scans saved H.264 screen packets in order, uses integer time-base math, and rejects missing/reordered timestamps. A manually labeled separate static reference never adds to the main motion-window count. Intervals above 1.5 nominal periods are observations, not drop counts. Existing writer-pressure counters include held submissions; neither statistic proves upstream OS loss. The diagnostic reports only container timing and presence of system/mic tracks, not playback offsets through devices or the time of spoken words. The waveform and frame files are not modified and pointer-event files are not read.

Before tuning the native capture queue, record a non-sensitive scene with static, fast scrolling, window movement and separately identifiable audio/video markers. The recorder already offers Capture frame rate (30 fps default in the app; 60 fps selectable) separately from the export frame rate. Compare repeats on actual hardware at fixed size and rate, then vary one knob at a time; separate clock gaps from expected static holds and verify real decoded audio/PTS and stop/recovery. If high-resolution 60 fps demonstrably overloads the current path, A/B a bounded 1080p60 capture option with the same selection, clock and audio configuration before considering a default change. Portable fixtures do not prove native capture speed, device behavior or smoothness.

### On-demand Source Motion panel (0.5.103)

Use original Source In/Out, rounded to microseconds, with an explicit 30/60 fps target and a range no longer than 30 seconds. Motion is a separate one-shot, bounded loopback inspection, not a playback or renderer clock. No implicit check, progress polling, auto retry, cache/file mutation, audio/mic read, automatic seek, or export. The optional Go to action seeks in Source only. This path requires a zero-start, non-reordered H.264 screen track: do not guess a mapping into editor time for other files. Read the current project’s regular screen file only; reject linked/external assets and discard results after a source/project switch, job cancel, range/target change, or file replacement. A quiet/static source may legitimately have long intervals; no claim of dropped frames/smooth playback or actual capture speed.

A future native A/B candidate is a separate opt-in 1080p60 capture size cap, with default and geometry/filter scope untouched. The current Capture 60 fps still uses the Retina/aspect-fit 4K envelope and a five-frame queue. A 1920×1080 geometry requests 75% fewer output pixels than 3840×2160, not 75% less native work or measured RAM. Before a release, test actual window/region privacy borders, odd/aspect-fit/Retina point mapping, actual encoded dimensions, both audio tracks and A/V signals, stop/recovery, and repeat 30/60 fps on Mac. Do not introduce a second Draft clock, force 60 fps, or change the live writer to ship this panel.

### Optional capture outcome counters (0.5.104)

Lab opt-in only: `STILLFRAME_CAPTURE_FLOW=1 bash scripts/run.command`. Counts share the existing capture sample queue and completed sidecar; no new timer, buffer, lock, permission, resource, remote event, UI task, per-frame logging, or writer decision. A disabled/absent flag omits `screenFlow`. Capture window/timer guards and end-session/finish ordering are unchanged. The only extra timestamp held in memory is the last successfully written real screen sample while observing; it is never serialized. Capturing neither requires nor turns on audio.

Keep source/write pressure distinct from hold/write pressure. A later delivered source picture rejected at or before the last written timestamp is only counted as overtaken by a hold when that last write was a hold and the new picture's PTS is newer than the last successful real PTS. Otherwise it is another timestamp rejection. Writer errors and events excluded by pre-observation guards are not an exhaustive count. Neither these counters nor original packet gaps prove an OS/hardware drop, an unchanged picture, or a physical A/V offset. Existing pressure warnings stay as-is.

Portable Swift coverage runs `ScreenFlowTests.swift`: missing opt-in metadata remains absent, counts saturate, JSON contains counters only, a delayed real frame can be modeled with zero pressure, blocked holds do not advance the clock, static/tail behavior stays separate, and the same 7,200 simulated source and audio outcomes survive observation. Native source parse is not a macOS SDK typecheck. Begin actual Mac lab testing with alternating equal-source 30/60 trials, visual motion IDs and separate audio markers. Retain the geometry, audio and positive stop/recovery gates before A/B of an optional 1080p60 capture cap. No native FPS or sync improvement is established by this phase.


### Optional edited-motion Draft (0.5.105)

The default Render preview action still sends the legacy request and renders a
30 fps Draft. The explicit Motion → Edited motion action renders at 60 fps,
standard Draft size and H.264 Draft quality, through the same single worker.
The UI shows the profile of the authenticated, confirmed preview, not the
export dropdown. No background render, second profile cache, or capture changes.

A profile switch is scoped to a project and attempt. Its prior preview can be
served during the switch and restored on failure only if the edit revision and
allow-listed local source-file identities are still valid. Successful switches
retire the prior file; a changed source or saved edit must not restore it.

On .104's unchanged renderer, the synthetic 960×540 command for the comparison was:
`python3 -B Render/render.py --project /path/to/synthetic/project.json --output /path/to/output.mp4 --width 960 --height 540 --fps 60 --quality draft --codec h264 --preview-job`.
Use the same fixture and repeat alternating `--fps 30` and `--fps 60` runs.
For the short moving 1080p/4K source fixtures and a 6 s selection late in a
120 s source, three paired medians (30→60) were 1.04→1.51, 2.14→2.61 and
1.28→1.59 seconds; peak per-process RSS medians were about 203→211, 307→336
and 126→132 MiB. Reconfirm on an actual Mac before judging native performance.

### Capture warning: do not infer source loss from a writer aggregate (0.5.106)

`writerPressure` still counts rejected writer submissions, including repeated
screen pictures such as a static/closing hold, plus audio buffers. The user
warning only lists positive components and suggests reviewing the relevant
part of the recording. It neither recommends an FPS nor attributes a cause
based on those totals. The lab-only `screenFlow` stays optional and is not
needed for the warning. Replay controls in `Capture/Tests/ScreenFlowTests.swift`
cover the exact 600-tick/s 60 fps closing boundary at 30→31 ticks, writer
ready/blocked, real source pressure and audio-only pressure. Capture decisions
and presentation clocks are not changed. The Linux replay is not a macOS
measurement.

### NSH startup version guard (0.5.108)

Build and the saved launcher share the NSH 0.9.x check in `scripts/session.py`.
Probe the exact stored executable before staging or starting the local bridge.
Do not search for a substitute or copy a binary. Show a recognized numeric
version, not raw tool output or its path; missing, failed, or timed-out
probes stop safely. Keep separate 0.9.0 and 0.10 installations and put the
chosen bin first only for that app's shell command. See [Setup](SETUP.md).

Run `python3 -B tests/test_nsh_startup.py` and `bash scripts/check.sh --require-nsh`.
For a portable integration check, run the same Python entry as the launcher
with a disposable resource tree and a sacrificial project sentinel; use
official 0.9.0/0.10.0 and stop the macOS package subprocess at the boundary.
The real packed Web check remains on 0.9.0. Finder and capture still need
Mac QA.

### Single trimmed screen ingress (0.5.109)

After the existing 60 Hz projection and `settb=AVTB`, a single trimmed
screen run without masks uses integer PTS for its leading admission edge.
The edge is the already-selected input sampling position, not a new
rounding of the edit. Keep the existing seconds-based exclusive out edge,
output clock, multi-cut branch, camera and all masked paths. The change
does not add a media pass or change source/session capture timing.

Run `python3 -B Render/test_draft_grid.py`. Decode IDs and frame PTS for
the 0.450 s ingress, the 0.500 s control, off-grid in-points, exact
out-points, slow motion and an offset screen with a zero-origin audio
track. Check unchanged PCM and masked renders against 0.5.108. The browser
end/replay check uses the same media and does not measure native macOS.

### Owning a Source Go during Motion Draft readiness (0.5.110)

A successfully validated Go to time in Source during its pending Motion
Draft 60 takes the same keep-Source path as choosing Source explicitly.
Keep the existing pending attempt/profile and mounting checks. Invalid or
unsubmitted time text does not opt out of the normal first-Draft switch.
Draft 30, ongoing Draft playback, seek math, media graphs and bridge
validation are unchanged. When explicitly opening Draft after a Go in a
removed span, keep the existing next-retained-scene behavior.

Run the focused cases in `UI/preview-switch.test.tsx`, then actual packed
NSH 0.9 Web with a paused speed seam and a genuinely pending local renderer:
Go twice, check the last decoded Source picture, and open Draft explicitly.
Check passive and invalid Go controls, explicit Source, stale status and
opening another project. Require the same rendered picture IDs, PTS and
decoded audio. This does not certify AppKit, macOS capture or live playback.

### Source transport during Motion Draft readiness (0.5.111, Web)

Only the current pending Motion Draft 60 may retain its exact Source player.
A changed slider value counts once on completed release, including keyboard
steps. In NSH 0.9 Web, a canceled pointer interaction also emits Slider
`onChangeEnd`; observe the surrounding touch lifecycle to reject it.
Don't infer intent from a held drag, a cancel, or an unchanged seek. Source Go
and explicit Source remain supported independently.

After an explicit Source Play, require an advancing clock across two
reports from the same loaded player. Existing progress reports are every
50 ms; keep the same rate. If its matching ready reply wins this race, the
file is immediately marked ready and available to open. Defer only the
automatic player switch, once and for at most 150 ms of scheduled delay.
There is no polling or grace period without an unconfirmed explicit Play.
A rejected/non-advancing Play falls back to the ordinary first-Draft view;
later confirmations cannot alter a stale attempt, replaced player, or
another project. The scheduled delay is not a wall-time guarantee on an
overloaded browser.

Use packed NSH 0.9 Web and a moving synthetic numbered clip. Time the
matching genuine ready reply both before the first playback progress
report and well after Play. Compare passive, Go, explicit Source,
mouse/keyboard seek, unchanged seek, held and canceled touch, rejected and
non-advancing Play, direct player-only Play, and late replies after changing
projects. Inspect actual frames and record unexpected Play/pause/seek counts.
Check that Draft frame IDs, PTS and decoded audio are unchanged. This is a
Web UI policy, not a native capture or pacing optimization.

### Visible MP4 frame-rate context (0.5.112)

The export FPS picker shows a visual MP4 label without widening its 92 px
trigger. Hide the redundant static label from accessibility: the existing
“MP4 frame rate” combobox name, selected value and options remain the
authoritative announcement. Other pickers keep the ordinary one-line
trigger. On packed NSH 0.9 Web, compare at 1000 × 660 and 1440 × 900.
Check menu label/value and the adjacent toolbar rectangles, select 60 fps
while the Source Motion target is 30, and verify no seek, save, diagnostic
or render request. Do not treat export FPS as a change to capture or Draft.

### Source Motion target state for assistive technology (0.5.113)

The two choices remain buttons with the existing separate Tab stops and
Space/Enter activation. Use NSH 0.9's `accessibilityState.pressed` here:
`selected` on these buttons changed the visible state but did not appear
in the Chromium accessibility tree. Keep the labels stable, with only the
chosen target pressed. Do not replace them with imagined radio/tab keyboard
behavior or change the shared editor actions.

In a packed NSH 0.9 Web build at 1000 × 660 and 1440 × 900, inspect the actual
accessibility tree with neither target chosen, with each one chosen, and
after leaving and reopening Motion. Check pointer and keyboard changes during
Source playback: the same video and clock continue, no extra pause/seek/Play,
no automatic diagnostic request, no save or render. A manual check still
reads only the selected Source range; choosing the same target keeps a valid
result. A new target or reopening clears it. macOS/VoiceOver is separate QA.

### Recorder System audio scope before Start (0.5.114)

The scope text describes the native source filter, not microphone, mask, or
audio isolation. Show it only with System audio on and a valid selected
Region or Window source. Region crops the picture, not sound; Window can
include audio from other windows of the selected app. See
[Capture integration notes](../Capture/README.md) and [Apple's ScreenCaptureKit
audio-policy explanation](https://developer.apple.com/videos/play/wwdc2022/10155/).

Keep one visible, readable, non-live text block directly after the switch.
Reserve one line in eligible modes so switching on or off does not move
the target under the pointer; the off state has no text or AX entry.
In packed NSH 0.9 Web/Linux at 1000 × 660 and 1440 × 900, check the exact
mode, switch state, focus order and in-panel placement; leave it absent
for Display, off, and a missing selected source. Use synthetic inventory
and a bridge that rejects Start so request JSON can be compared without
opening a device or asking for permissions. The native check still needs
separate synthetic tones outside a Region and across two selected-app
windows (and another app as a control), plus VoiceOver in the Mac bundle.

### Storage errors after capture stop (0.5.115)

When the helper exits successfully, the bridge checks the screen file, reads
the capture events and validates the candidate project before it saves
`project.json`. If only that write fails with no space or quota, show the
failed run's local folder name and state that no editing project was created.
The active editor in status may still be the previous project. Never use
its ID or Source URL for this notice. Do not include an absolute path or a
media URL, or auto-open raw media. Keep earlier helper or missing-sidecar
failures distinct; a file left by a failed writer is not a recovery promise.

Run `node --test tests/capture-storage.test.mjs` with FFmpeg and FFprobe.
The authenticated synthetic fixture isolates the one failed manifest write,
full-decodes the retained MOV, and checks unchanged prior-project bytes,
missing Projects entry, clean success, helper failure and missing events.
This does not exercise native recording or AVAssetWriter on macOS.

### Source Motion interval containment (0.5.116)

The Source UI explains that a gap is counted only when both packet frame
times lie in In/Out: the In endpoint is included and the Out endpoint
is excluded. An overlapping gap can be omitted even when the remaining
intervals are measured. Widen or slide the selection to include a sample on
each side of a suspected hitch; do not change the diagnostic or Go to to
infer unobserved coverage.

A packed NSH 0.9 Web/Linux regression fixture uses 60 Hz source packet
timestamps with a 500 ms hole. It compares an empty range, one sample,
a partially overlapping range, a padded range, and the exact Out boundary
versus Out 1 ms later. Check actual loopback results against integer FFprobe
timestamps. There is no new seek, save, or render when checking. Packet
timestamps do not establish unique pictures, dropped frames, or native
capture performance.

### Draft wait text with no measured percentage (0.5.117)

The bridge initially reports numeric zero for both sequential and verified
late-seek Draft jobs. A successful optimized attempt intentionally publishes
no tentative percentages before it validates output. Present its zero as
“Rendering preview…”; reserve a numbered status for real positive progress.
Do not estimate from elapsed time, alter the progress bar or status polls, or
change export's original formatting. Ready, failure, and explicit retry use
their original paths. The packaged .116 baseline shows the difference on an
actual 60 fps synthetic H.264 late cut [24,30) with a verified entry at 20 s;
the sequential [0,24) control reports a real positive percentage before
completion. Compare PNG status, decoded IDs/timestamps, audio and output bytes
on the same .9 Web/Linux fixture. macOS remains a separate gate.

Conceptual comparison only: [Kdenlive preview rendering](https://docs.kdenlive.org/en/tips_and_tricks/tips_and_tricks/timeline_preview_rendering.html)
separates pending, working, and ready preview states. No Kdenlive code or
caching strategy is incorporated.

### Source toolbar transport during first Motion Draft (0.5.118)

The explicit one-second and clip-start controls use the existing pending
Motion60 Web transport opportunity only when a loaded Source position
actually changes. Do not move this claim into the shared seek routine:
passive playback, a clamped no-op, a regular Draft, another player or a
new project must not inherit it. Source Go and automatic readiness
without a new explicit action keep their original policy. Native behavior
and output settings do not change.

Use an authenticated packed NSH 0.9 Web app, a short synthetic numbered
60 fps source with a removed gap and a speed change, and hold the actual
first ready reply. Issue a toolbar seek after the render starts, confirm
the decoded Source picture before releasing the reply, then verify it
remains without another media load. Compare an untouched auto-open, a
clamped no-op, and a normal Draft. Verify manual Draft selection and a
real 720p60 MP4; compare rational timestamps, decoded picture IDs and PCM
with the same baseline data. This is not a native or capture test.

Conceptual reference: [NSH 0.9 Video](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/website/elements/video.md)
documents time-based seek. Apache-2.0; no upstream code was incorporated.

### Stage arrows while Motion Draft 60 is pending (0.5.119)

After calculating the existing key-step target, use the same ownership
check as the toolbar. Limit it to an actual change of a loaded Source
position for the current pending Motion60 Web attempt. Do not move that
check into the generic seek, alter the integer/fractional time arithmetic,
or capture keys in editable inputs. A clamped no-op and the normal Draft
continue to auto-open; users can still select the completed Draft.

In the packed NSH 0.9 browser use Tab to focus the Stage and observe
trusted Arrow/Shift+Arrow. On the same synthetic clips, a one-second
step from 0.375 to 1.375 seconds must retain decoded Source frame 82
during readiness without a new load or seek. Include a plain arrow,
right then left, a clamped press, selection inside the timecode input,
toolbar, typed Go, passive and Draft30 controls. Check manual Draft and
actual 720p60 MP4 by frame IDs, rational timestamps, and stereo PCM.
No native or capture claim.

Conceptual reference only: [Kdenlive 26.12 navigation shortcuts](https://docs.kdenlive.org/en/user_interface/shortcuts.html#navigation-and-playback)
also distinguish a one-second Shift+Arrow move. See [upstream license text](https://github.com/KDE/kdenlive/blob/v26.12.0/COPYING).
No code copied; Stillframe retains its own 1/30-second plain-arrow step.

### Sparse cursor samples and smoothing (0.5.120)

Interpolation already treats consecutive pointer positions more than 150 ms
apart in the source clock as a hold. A symmetric smoothing window must not
include samples beyond that same sparse future boundary while the earlier
position is still current. Clamp the existing right sample index only in
that case. Leave close samples, the visibility boundary, current
click-point anchoring and the separate click halo clock unchanged.

Check `python3 -B Render/test_pointer_clock.py` and an actual packed NSH
0.9 Draft60/MP4 comparison at 0% and 80%. A move from x=.25 at .700 s to
x=.75 at 1.000 s keeps the old position through frame 59. Include an
equivalent click, hide, cut, close samples, and dense alternating jitter.
Compare decoded background/timestamps, audio, and the prior saved export.
This checks the synthetic renderer, not pointer latency during macOS capture.

### Clicks under a moving webcam (0.5.121)

Only consider an isolated out-and-back leg with visible click highlights,
a camera active at frame zero, one retained 1x segment, no active zoom and
no masks. Use at most 64 projected retained targets. A swept rectangle
through an active click interval can advance the existing outbound easing
by whole output ticks, capped at 260 ms, only if that earlier trajectory
avoids all retained targets during the changed interval. If no such move
is available, keep the existing route. The return and resting corners do
not change. Do not extrapolate to arbitrary click patterns or native
ScreenCaptureKit scheduling.

Run `python3 -B -m unittest discover -s Render -p test_av_enhance.py` and
the packed 0.9 Draft60/720p60 test: nearby retained clicks at 1.500 and
1.710 seconds were alternatively occluded in 0.5.120. Check both decoded
target patches and camera bounds, then compare outgoing position samples
to their earlier copies with no worse maximum per-frame step. Compare
screen and webcam IDs, PTS and decoded PCM; preserve avoidance-off bytes,
Undo, saved exports, and the previous cut/zoom and solitary-click controls.
[FFmpeg n7.1.6 overlay](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_overlay.c)
is an LGPL-2.1-or-later reference for per-frame overlay timing and color
alignment only; no copied code or additional dependency.

### First screen ingress with stationary solid covers (0.5.123)

For masked screen video with multiple retained cuts and only stationary
solid covers, compare the first admitted tick as integer AVTB PTS. The
seconds representation of tick 200000 can fall just below 0.2. Keep
later selectors, exclusive Out, the source/edit clock expression and
both cover stages. Never switch to the unmasked graph. Single cuts,
tracked or non-solid masks, camera and audio retain their prior policy.

Run python3 -B Render/test_draft_grid.py for decoded IDs and an
independent protected region at ingress. Packed NSH 0.9 Web/Linux
compares 0.2 with delayed camera and mic. Retain ordinary 30/60,
fractional edges, VFR, short cuts and opaque controls before changing this
guard. This does not verify Mac capture, playback performance or tracking.

### Clicking the Video or Text lane during a Motion Draft (0.5.124)

A positioned click on either lane is an explicit source seek, as are the
transport buttons. Reuse the loaded-player and active-Web-Motion-attempt
guards. Do not change caption selection from the inspector, regular Draft
autoplay, range math, media retries, encoding, or any mask path. Test with
a held real preview acceptance, then release it. A kept point remains in
Source until the user opens Draft; a deleted-gap point still advances to
the next kept frame only on explicit Draft selection. Run the optional
packaged-Web regression: `python3 -B tests/check-web-lane-motion.py
--chrome /path/to/chromium`. It also checks the Text cue, same-position
click and ordinary Draft using synthetic files.

[Kdenlive's timeline manual](https://docs.kdenlive.org/en/user_interface/timeline.html)
describes moving the playhead on timeline clicks. This is a conceptual
reference; no code or dependency is reused. Web/Linux only, not native QA.

### An explicitly muted missing microphone in a copied project (0.5.125)

Only a genuinely absent canonical `mic.m4a` and a numeric Microphone
gain of exactly zero can omit this track. Keep the reference in the
manifest, reserve its original name, preserve stream checks for any
present or invalid inputs, and do not expand fast-Draft eligibility.
For a profiled Draft (Motion 60 or a profile switch), include absent-at-zero
in the existing before/after input pins. If the final recheck detects that
the file has appeared or disappeared, reject the new Draft rather than guess
which source was read. The two checks do not lock the filesystem or detect a
change after the last check. Ordinary Draft and manual export retain their
existing publication rules; a missing optional mic is excluded only at
numeric zero. Keep the screen, camera, events, masks, transcription and all
other channels unchanged. A nonzero or default microphone level requires a
valid mic track. Restore the original and retry explicitly.

Linux QA: the packaged NSH Web 60 fps Draft/MP4 keep all 186 decoded frame
IDs and timestamps, and 148,800 stereo samples; the kept tone centers are
within one sample. The absent-muted and present-muted outputs match byte for
byte with and without a stationary solid mask; the 93-frame ordinary Draft
also matches its stable reference. Check that neither a restored mic during
a profiled render nor a missing screen can pass the input pin. Next, verify
the same copied-project recovery and explicit restoration on native macOS.

Concept only: [Kdenlive 26.12, Mute](https://docs.kdenlive.org/en/effects_and_filters/audio_effects/volume_and_dynamics/mute.html)
explains excluding audio from a mix. The [pinned manual source](https://github.com/KDE/documentation-docs-kdenlive-org/blob/d687cc9440894d24e3efef503365bdf4e3c72b4e/effects_and_filters/audio_effects/volume_and_dynamics/mute.rst)
states Creative Commons License SA 4.0; [application tag v26.12.0 COPYING](https://github.com/KDE/kdenlive/blob/v26.12.0/COPYING)
contains GNU GPL version 3. No upstream text, code or assets were reused.

### Original-aspect Draft sizing without recorded dimensions (0.5.126)

When the bridge does not supply either dimension for an Original-aspect
Draft, keep the long edge at 960 px using the renderer's existing coded
source dimensions. This also preserves the old thin-source behavior and
64 px minimum canvas edge. No new source probe, no metadata mutation,
no different mask admission or tracking path. Explicit width/height,
non-source automatic aspect, GIF, and full MP4 exports retain their
previous rules. Existing rotated/anamorphic source interpretation is
not extended; do not relax the upright-source guard for masks.

Run `python3 -B Render/test_draft_size.py`. The packaged NSH 0.9 Web/Linux
fixture pairs a project without sourceSize with the same project with
recorded dimensions. Test landscape, portrait and stationary solid
cover, both Draft rates (162 exact 60 fps slots; 81 reference 30 fps
slots), rational PTS, decoded stereo audio, original file preservation
and full MP4 equality. Compare the new automatic Draft to the existing
960 px metadata-backed Draft, not to the accidentally larger 1920 px
Draft. A halved long edge is a geometric reduction of 75% in output
pixels for the tested 16:9 and 9:16 sizes, not a measured equivalent-
quality speedup. Next: native Mac measurement of preview responsiveness
and memory on legacy projects, with recording and full export unchanged.

Concept only: [Kdenlive proxy settings documentation](https://docs.kdenlive.org/en/project_and_asset_management/project_settings/proxy_settings.html)
describes smaller working copies with full-resolution originals for final
render. The [pinned source](https://github.com/KDE/documentation-docs-kdenlive-org/blob/d687cc9440894d24e3efef503365bdf4e3c72b4e/project_and_asset_management/project_settings/proxy_settings.rst)
states Creative Commons License SA 4.0; [Kdenlive v26.12.0 COPYING](https://github.com/KDE/kdenlive/blob/v26.12.0/COPYING)
contains GNU GPL version 3. Stillframe renders Drafts, not proxy clips;
no upstream code, text, assets or dependency reused.

### Natural manual H.264 30 fps sampling (0.5.127)

Share the existing Draft lattice restoration with a manual H.264 MP4
30 fps job only when its Frame effect is Natural (none). Natural is
the color filter, not an MP4 Quality choice; Draft, Balanced and High
manual encoding keep their existing profiles. Keep the previous
screen-only, upright, zero-start H.264 MOV/MP4, no seek, no masks,
zoom or captions, no separate mic/event/camera, no omitted camera/mic,
integer AVTB edges,
multiple effective cuts, exactly round-tripping 30 Hz edges and all-1×
scope. Embedded system audio is allowed. The first fps=60 projection
uses actual input PTS; a VFR input can legitimately hold or skip
pictures. Restore the edited 60 Hz lattice after the original selection
and clock arithmetic, before final 30 Hz sampling. No additional scan,
decoder path, retiming or source-rate inference. Do not extend this to
masks, mixed rates, off-grid edits, HEVC, other export rates or manual
Mono/Warm; the old preview grade allowlist remains intact.

Run `python3 -B Render/test_draft_grid.py`: the independent source-PTS
quantization includes 60, 30, 60000/1001 and a VFR input with exact
60 fps average yet unequal intervals. Both regular Draft and eligible
manual MP4 30 must equal the even ticks of an actual 60 fps output.
Packaged NSH Web/Linux CFR and irregular VFR fixtures check decoded
IDs, rational PTS and stereo PCM at 48 kHz, not just container metadata.
On the CFR fixture the 79 within-cut steps all move two projected
ticks instead of the prior one/two/three-tick pattern; VFR retains real
held pictures. All three eligible H.264 quality choices correct the
sampled IDs without changing encoder profiles. HEVC/other-rate,
fractional and non-microsecond edges, mixed rates, omitted inputs,
masks, camera, mic, pointer-event
asset, zoom, captions, rotated and non-H.264 input controls retain
previous bytes. This is not a native recording, playback or
encoding-speed measurement.

Conceptual reference: [FFmpeg n7.1.6 vf_fps.c](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L103-L114)
uses nearest timestamp rounding and [discards an earlier queued frame
when the next rounded timestamp already reaches the output slot](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L279-L299).
File license LGPL-2.1-or-later. The app restores its own existing exact
edited lattice; no upstream code/text/assets or dependencies reused.

### Very short 4× audio runs (0.5.128)

After merging the existing touching equal-rate audio runs, the 48 kHz
audio graph may see a retained run shorter than the fragment windows of
two consecutive 2× tempo stages. Test the rounded source and output
sample lengths: exact rate 4, 1–1600 source samples and 1–400 edited
samples. If there are at most eight qualifying runs in a track, append
9600 samples of silence after trimming and timestamp reset, before
the existing tempo filters. Otherwise skip the new context altogether.
The existing final padding and exact output sample trim remain in
place. No adjacent discarded audio, extra decoding, rate or video-clock
changes. Existing runs above the threshold and all other rates keep
their old graph. The cap bounds added zero context to 1.6 seconds
per track; this is a bound, not a time/memory benchmark.

Run `python3 -B Render/test_short_fast_audio.py`. Check a one-step
source clip at 4×, which previously had 400 zero output samples in the
test; compare retained 997 Hz synthetic tone, independent left/right
flank canaries, silent run, touching cuts and 8/9-run gate. The actual
Web Draft60/MP4 and Undo preserve all decoded video frames and PTS,
presentation/sample counts, the sampled stationary solid mask and
distant PCM marker windows. AAC can change neighboring decoded samples
around the newly recovered content; do not describe all PCM outside
the run as necessarily identical. Embedded 44.1/48 kHz sources, an
independent AAC microphone and a short pulse have synthetic controls.
The existing noise cleanup, gains, normalization and limiter still run
after the original edit concatenation; when enabled, their response
can naturally change with the recovered content. No guarantee of
arbitrary pitch or transient preservation in sub-frame audio edits.
Native capture, real listening and hardware performance require
separate Mac QA.

Conceptual reference: [FFmpeg n7.1.6 af_atempo.c](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/af_atempo.c#L267-L276)
selects an analysis window based on sample rate for WSOLA time scaling;
very brief input may be inadequate for successive stages. The file
is LGPL-2.1-or-later. Stillframe adds only bounded zero context to its
existing path. No upstream code, text, assets or dependency copied.


### Inactive pointer metadata and 30 fps edited grid (0.5.129)

Capture writes events.json and the bridge preserves that recorded asset
reference. If the only assets are screen and events, and both
showCursor and showClicks are **explicitly false**, no overlay reads
the event records; this may now satisfy the existing plain-grid asset
gate. Source-only behavior and all other existing gates remain intact
(including separate microphone/camera, static/tracked masks, zooms,
captions, source orientation, codec, source start and exact cut clocks).
Manual export retains the Natural-only restriction. Active pointer
effects and the existing decoder-seek paths are not changed. Asset
resolution still validates every referenced file; the inactive path
already did not parse event contents.

Run the two inactive-pointer tests in Render/test_draft_grid.py. Use
independently decoded frame IDs/timestamps rather than frame counts,
with both CFR and irregular 60 Hz projection. Use actual Web toggles,
compare 30 fps Draft and MP4 to the independent 60 Hz source markers,
preserve exact PCM/edited duration and compare active/solid-mask
controls against the prior release; Undo restores the prior effects.
No performance or native capture inference.

Conceptual reference: [FFmpeg n7.1.6 avfilter.h](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/avfilter.h#L175-L182)
distinguishes an enabled filter from a passthrough when its timeline
enable condition is false. LGPL-2.1-or-later. Stillframe uses this
concept only to separate inert metadata from rendering work in its own
existing graph; no upstream code, assets, text or dependencies reused.


### Active pointer, Natural and 30 fps edited grid (0.5.130)

If the only recorded inputs are screen and events, Natural appearance
and both pointer flags explicitly boolean may satisfy the existing
30 fps H.264 edited-grid asset gate. The inactive-event gate for
preview grades remains intact. Keep every other pre-existing
condition: zero-start upright H.264 MOV/MP4, aligned disjoint unit-rate
cuts and integer microsecond boundaries, no mask/camera/mic/zoom/
caption/omitted input and no verified input seek. No change to native
recording, output frame count, smoothing, event reads, cursor/halo
projection, ring phase, audio or encoder policies. Active Mono/Warm
remain excluded. A malformed non-boolean flag retains its prior path.

Run the active Natural pointer tests in Render/test_draft_grid.py,
including independent decoded CFR/VFR projected ticks and RGB target/
arrow/click geometry. At zero smoothing on the synthetic moving
target, visible cursor/target and click onset should refer to the same
sample; hide and removed-click seam controls remain. This is not a
guarantee that intentionally smoothed coordinates or arbitrary sparse
capture events coincide with the picture. The Web toggle/UI and
manual export A/B preserve exact PTS, PCM and unchanged profile/masked
outputs, and restore inactive state on Undo. No speed inference.

Conceptual reference: [FFmpeg n7.1.6 framesync.h](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/framesync.h#L78-L96)
documents how multiple streams are selected by timestamp distance.
LGPL-2.1-or-later. Stillframe keeps its overlay on the same output
clock and restores only the existing earlier screen-sampling lattice;
no FFmpeg framesync setting or upstream code/text/assets/dependency
copied or changed.


### Motion Draft 60 one-frame keyboard transport (0.5.131)

The shared editor uses 60 Hz arrow steps only while the confirmed
Motion Draft profile is actually displayed. Standard Draft, Source
and MP4 fps preference are independent; Shift still advances or
rewinds one second. Store the Hz with the keyboard sequence. For
Motion ticks use exact inverse-source equality as well as exact
output-grid equality to identify an anchor, so round-trip ULPs at a
retained seam do not become a different edit; do not introduce a new
time tolerance.

Web-only presentation detail: if a keyboard target before the
endpoint maps to exactly the same source point as a 60 Hz tick, seek
the first whole millisecond at or after that tick (ceil(tick*1000/60)
 / 1000). This avoids the observed fractional-ms boundary selecting
the preceding picture. The logical playhead and source passed to
Split/Mark In/Out are unchanged. A distinct off-grid source point,
typed seek, scrub, Source/Draft30, native dispatch or clamped end
retains its original path. Exact inverse equality at a reversed
summed end addresses ULPs without modifying project duration. No
extra media seeks, project requests, renders or sample-grid changes
are introduced by the correction.

Run UI/keyboard-steps.test.tsx, including Motion60 profile changes,
Shift, exact seams, reversals, distinct near-grid Split and Undo.
Actual Web tests should independently inspect decoded frame IDs,
not only the timecode; record which frame was shown, which logical
source coordinate is saved, and the browser seek clock separately.
The synthetic fixture checked rapid repeated keys, the start/end,
source/ordinary draft and unchanged exports, including stationary
opaque mask controls. Frame identity and timing do not establish
native decoder behavior or seek latency.

Conceptual API reference: [NSH v0.9.0 ElementRef::seek](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/element/element_ref.rs#L702-L706)
takes seconds as f64 rather than a picture index, repository Apache-2.0
(official LICENSE-APACHE). The observed millisecond behavior is from
actual packaged Web/Chromium, not an assumption about native NSH.
No upstream code, assets, text or dependency copied or changed.


### Revoked displayed Draft pauses Source fallback (0.5.132)

Stop before changing from a displayed Draft to Source if the previously
confirmed draft URL becomes empty. Keep the stored source-coordinate
playhead; the existing onLoad seek is responsible for the new source.
Do not pause an explicitly selected Source when a background Draft fails,
or a still-authorized old Draft retained after profile-switch failure.
Keep all bridge asset/receipt checks, media errors and deliberate Play,
render/retry, masks and export behavior unchanged. The shared UI state
policy does not prove native AVPlayer timing or make the Source guide a
rendered-mask privacy guarantee.

Run UI/preview-switch.test.tsx for terminal error and idle, playing Draft,
playing Source and paused Draft. In real packed NSH Web use same-project
cut markers, a real FFmpeg hold/failure, and record the actual browser
video events, decoded IDs and clocks. The old app started the original
with no Play request and let progress replace the mapped source point
with a near-zero time. The new app pauses with the last reported source
coordinate, not an exact decoder-pause-frame guarantee. With Source
already playing or a valid retained profile, the original player should
continue. Check no automatic POST on fallback, old draft retirement,
manual Play/retry, exact A/V bytes/PTS/PCM across renderer outputs,
stationary opaque-mask control, Split/Undo and retained original/export
files. Native Mac and physical audio/video playback remain separate.

Conceptual API: [NSH v0.9.0 Video props/events](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/website/elements/video.md#L85-L108)
uses declarative pause state and progress reports while playing. Apache-2.0
(LICENSE-APACHE). The actual autoplay/reset and correction were observed
in packed Web/Chromium; no upstream code, text, assets or dependencies
copied or changed.


### Exact-average 30 fps 4K Draft decoder budget (0.5.133)

Retain the original 50+ average-rate gate and opt-out
STILLFRAME_LIMIT_DRAFT_DECODER=0. The additional class requires
exactly 30 as a rational average rate (not CFR), coded area >=
3840 × 2160, upright unmasked H.264 MP4/MOV and the existing
eligible preview attempt. At .133, 30000/1001 was excluded; .135 adds
only that exact average (see below). Do not broaden this H.264 branch to nearby rates,
rates between 30 and 50, lower-resolution sources, HEVC, masks, manual export,
or the verified fallback renderer. The separate HEVC class is documented below. Only the screen input receives
-threads:v 4; the encoder and other demuxers/decoders are unchanged.

Run Render/test_draft_decoder_threads.py. Compare actual alternating
renders on the same synthetic motion input, geometry, frame rate,
quality and cut list; record separate renderer wall time, actual
FFmpeg child CPU and peak RSS (one process, not combined app memory).
Both short 2.5 s and more detailed 7 s synthetic 4K30 fixtures
with three disjoint cuts retained exact output bytes, independently
decoded markers, frame PTS and PCM in four paired runs of each
profile. The detailed fixture's median FFmpeg peak RSS in KiB was
499482 vs 319980 (Draft30) and 506526 vs 359812 (Motion60);
individual timing results varied, so do not claim a speedup.
The packed NSH .9 Web test compared 13 complete MP4 pairs, including
an irregular-PTS source with exact average 30, HD, opaque-mask and
manual export controls, and Split/Undo. Only five eligible preview
calls capped the screen input. All files, PTS and PCM matched; the
existing masked Motion60 sampled-frame difference was unchanged.

For an additional opt-in mixed-rate camera/microphone/system-audio
control, use the existing synthetic fixture benchmark with:

```sh
python3 -B tests/check-draft-decoder-budget.py --only 4K30-early --rounds 4 /path/to/synthetic-1080p60-60s.mp4
```

The existing default benchmark cases are unchanged. Repeat on
comparable hardware; native capture and playback remain separate QA.

Conceptual reference: [FFmpeg n7.1.6 codec thread option](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/doc/codecs.texi#L669-L676)
documents automatic versus explicit codec threading. LGPL-2.1-or-later
core. No upstream code, text, assets or new dependencies; apply the
existing app policy to this measured class only.


### Source Go/Play when returning from Motion60 to Draft30 (0.5.134)

An explicit return profile is identified when requesting Draft30 with
an already confirmed nonempty Motion60 preview URL. Keep valid Source
Go during that attempt, just as the existing Motion60 Go policy.
For Web, allow only explicit Source Play to use the existing
attempt/player/URL/instance-bound progress confirmation and scheduled
150 ms readiness grace. Do not broaden lane, scrub, nudge or arrow
ownership in the reverse direction in this release; ordinary Draft30
first/refresh and all forward Motion60 intent rules are unchanged.
A failed switch may retain only the previously authorized Draft as
before, and a successful result retires its previous URL.

Use UI/preview-switch.test.tsx and the opt-in real-Web checks:

```sh
python3 -B tests/check-web-lane-motion.py --chrome /path/to/chromium --reverse-profile
```

The original forward lane checks are the default. In packed NSH .9
Web/Chromium on Linux, verify actual decoded Source frame IDs and
clock continuity during a real held profile change, not just the
Play label. Exercise latest Go, advancing Play (including an early
ready reply), passive, invalid, explicit Source, ordinary Draft30 and
forward Motion60 controls; lane/nudge reverse behavior stays old.
Also exercise Play immediately followed by Pause without advancing
clock, and a reverse-profile failure that keeps the valid Motion60.
Verify zero unintended POSTs, old retained URL during the job and
retirement after success, independently decoded Draft/MP4 frames,
PTS/PCM and source/Undo/export integrity. The synthetic 13-case lab
compared 37 actual outputs and one additional copy of the retained
Draft; all corresponding files matched. The existing mask sample
differences (2/144 at 60 fps and 48/72 at 30) remain unchanged.
Use an opaque static mask as a renderer parity control only, not a
Source privacy claim.

Conceptual API: [NSH v0.9.0 Video props/events](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/website/elements/video.md#L85-L108)
documents declarative paused state and periodic progress while playing;
Apache-2.0 (LICENSE-APACHE). Keep the app's existing Web confirmation,
no new upstream code, text, assets or dependency. Real native decoder
timing, latency and screen-capture motion remain separate.


### Exact-average 30000/1001 4K Draft decoder budget (0.5.135)

Only the exact Fraction(30000, 1001) joins exact 30 and the
existing >=50 average-rate gate; no rate tolerance, including
no exact decimal 2997/100. Preserve the same opt-out, area,
upright, mask, codec, format and eligible-preview guards.
Only the screen input receives the cap, not the encoder,
webcam, audio, manual export or verified fallback.

Run the unit checks in Render/test_draft_decoder_threads.py
and the opt-in authenticated bridge check:

```sh
python3 -B tests/check-bridge-4k-budget.py --fractional
```

Two independently decoded synthetic streams had the same
exact average but different cadence (90-frame CFR moving
target and 120-frame irregular-PTS moving texture).
On identical 960 × 540 outputs, four alternating A/B pairs
per stream/profile all lowered the actual FFmpeg process
peak RSS. Median KiB auto → four threads: CFR Draft30
460162 → 292894, Motion60 471820 → 303928; VFR Draft30
438332 → 264760, Motion60 473736 → 270886. All 32 outputs
within each fixture/profile group were byte-identical;
independent projected frame IDs, exact output PTS and
independent cut-concatenated 48 kHz/AAC PCM matched.
The measured memory is the FFmpeg child PID, not the app
or renderer process tree. Wall/CPU varied, no speed guarantee.
Do not infer CFR or a new physical picture per 60 Hz output
slot. Keep manual export, HD, opaque-mask and Undo controls.

Conceptual reference: [FFmpeg n7.1.6 codec thread options](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavcodec/options_table.h#L218-L219)
LGPL-2.1-or-later; automatic versus explicit per-codec
threading. No upstream code or dependency reused.
Mac capture/playback/whole-app memory remain unverified.


### Webcam single-trim ingress (0.5.136)

The existing integer-microsecond entrance check now applies to the
camera label for one effective unmasked video run after the existing
merge of touching equal-rate segments. Preserve the prior
screen check, all exclusive Out and output clock expressions, independent
camera delay/onset/border and tail hold behavior, and all masked or
genuinely multiple-run camera paths. No source decoder seek, DSP, encoder
or capture change. Test the actual camera ID at .45 both at zero and
positive consistent .20 source origin, rather than inferring identity
from a solid-colour frame or output frame count. The new moving-picture
test in Render/test_draft_grid.py covers actual 60-fps Draft and MP4,
slow and off-grid covering points, and graph guards for masked camera.
Actual NSH 0.9 Web/bridge diagnostics on seven synthetic projects
executed 40 successful POSTs and decoded 32 MP4s / 1,776 video slots
per version: 16 corrected unmasked camera slots across 12 pairs; 20
pairs byte-identical. All screen IDs, rational output PTS and decoded
signed stereo PCM matched A/B; the independent trim/rate/concat/mix/AAC
control matched exactly. Include VFR camera, short camera EOF hold,
late camera and positive/negative border visibility, keyboard toggle,
Undo, 25 paused video ID reads per version, source and prior export
receipt preservation. Disjoint and opaque-mask controls were byte
identical. Both versions retain the pre-existing first-frame identity
mismatch in the masked control; the tested black ROI remains covered.
Do not widen this change to masked ingress or tracking. The fixtures
validate projected 60 Hz edit-time selection, not native camera FPS,
long-session drift, real-device A/V latency or macOS capture smoothness.

Conceptual reference: [FFmpeg n7.1.6 select filter](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/f_select.c#L359-L360)
LGPL-2.1-or-later exposes PTS and floating seconds separately.
Only use the project's already-established integer clock at the
initial retained tick; no upstream code reuse or dependency.


### Paired projected screen/camera grid (0.5.137)

Only extend the existing integer-cut 30 Hz lattice to both tracks of
a Natural H.264 30 fps render when there are multiple effective 1x
video runs, all original edges exactly on the 30 Hz grid, and every
effective run start/end passes the existing integer-microsecond AVTB
cut eligibility (for example, an effective boundary at 1/30 s cannot
pass even though it lies on the 30 Hz grid). Existing equal-rate
touching split coalescing is unchanged. No screen decoder seek, masks,
zoom or captions, and only screen/camera plus
optional inactive event file. Require explicit camera on, cursor/click
and camera avoidance off; no separately recorded mic (including a
muted or omitted mic), camera omitted/disabled, or other effects.
Both upright H.264 MOV/MP4 video streams must have exact nominal average
60; require zero screen origin and consistent nonnegative aligned camera
origin based on start_pts, time_base and start_time. No packet scan or
physical CFR assertion: fps=60 already projects real decoded timestamps.
Restore both tracks together after the existing select/clock, never just
the camera during a screen seek. Preserve all legacy screen-only, mixed
rate, other-codec, mask, source/end/visibility, and audio policies.

Conceptual reference: [FFmpeg n7.1.6 fps filter](https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L248-L275),
LGPL-2.1-or-later: PTS conversion rounds to output time base. The local
graph's already established 60 Hz lattice avoids microsecond tie jitter
when sampling to 30 fps. No copied or executed upstream code, or new
dependency. Actual direct controls compare nominally exact-average VFR
with three decoded PTS intervals, a nearby but different average, late
onset/short tail, mixed rate, 60 fps, masked and disabled camera; decoded
marker IDs, rational timestamps, stereo PCM and visibility, not average
fps alone. No inference about native camera delivery, real-device A/V
latency, sample capture FPS, performance or macOS smoothness.

Actual trusted Web/bridge acceptance on nine synthetic projects: 56
HTTP 200 POSTs and 46 MP4s / 4,380 output video slots per version. Only
12 aligned Natural 30 fps pairs changed, correcting 372 screen IDs and
198 corresponding webcam IDs on the independent projected clock; the
remaining 34 MP4 pairs are byte-identical (including mixed rates, 60 fps,
masked and disabled camera, incompatible VFR and restored original).
All rational video PTS, decoded signed stereo PCM and independent
trim/rate/concat/AAC reference matched, 4,473,600 presented samples per
channel per version. Camera visibility and border presence unchanged.
Real Trim/Cut/Cut, 2x/.5x and Undo, 99 paused source/Draft picture reads
per version; preserved 22 source assets and 23 previously saved exports.
Separate direct comparison with both screen and camera actually VFR and
nominal exact average 60: 27 of 54 pair positions outside even projected
ticks became 0 of 54 in Draft30 and manual MP4; near-rate screen VFR
(3686400/61441 average), 60 fps controls byte-identical (four pairs).
Additional eleven exclusions (fractional origin, active cursor/click/
camera avoidance, separate mic, Mono, zoom, caption, off-grid edge,
touching equal-rate effective single run, HEVC) confirmed twenty-two
byte-identical output pairs. The fractional source clock was read from
actual media, not inferred from requested remux offset. No performance
or native claims.


### Exact 4K60 HEVC Main Draft screen decoder budget (0.5.138)

Keep the existing H.264 gate unchanged. For HEVC, require both visible
and coded 3840 × 2160 landscape dimensions, exact rational average 60
and matching Main/yuv420p (8-bit). Main 10 is deliberately excluded.
The additional fields come from the existing stream metadata probe.
No packet/frame scan, new dependency, resampling rule or CFR claim.
Missing, unknown or mismatched metadata, portrait/larger, 60000/1001,
30/30000/1001, other rates, unsupported profiles, rotated/mirrored,
non-MP4/MOV, masked, manual and fallback paths must not receive the
new scope. Only the screen video's input option changes; audio/camera
decoders and encode settings stay unchanged. The existing decoder
opt-out and applicable fallback stay intact.

Run `Render/test_draft_decoder_threads.py` and opt-in authenticated
`python3 -B tests/check-bridge-4k-budget.py --hevc`, plus prior legacy
and `--fractional` H.264 cases. Default workload stays unchanged. The
opt-in Main fixture validates exact measured metadata and actual draft
input option, same-graph MP4 picture parity and opaque mask.

Actual FFmpeg 7.1.6 child wait4 measurements (not Python or whole app
RSS) on two exact-average60 HEVC Main 8-bit 4K synthetic inputs,
180 distinct source markers each/3s, three disjoint 1× retained runs
totaling 2s, output 960 × 540 identical settings. Main CFR had 132
decoded B pictures; four AB/BA pairs per rate on the original input
option experiment plus two AB/BA using the actual prototype's opt-out
and on path. All 12 pairs lower peak RSS, median paired changes
−37.17%/−37.29% (Draft30/Motion60); median CPU −38.89%/−35.56%.
Ten of twelve renderer wall pairs lower, two higher (+12.4%, +3.3%);
no general speed claim. Detail-matched Main8 VFR has actual PTS gaps
1/150, 1/60, 2/75 seconds, with holds/skips on the projected clock.
Four actual AB/BA pairs per rate plus A/A and B/B for each rate, no
option injection. All eight pairs lower RSS, median paired change
−40.84%/−39.18%; CPU median −11.22%/−17.22%; FFmpeg child wall
median +10.68%/+2.72%; end-to-end renderer wall median +1.77%/+0.73%.
Individual renderer wall changes +51.57%, −3.98%, −20.33%, +7.51%
and −13.29%, +29.45%, +0.92%, +0.54%. Same-code wall variation
39.14%/15.87% and 7.37%/3.18% (absolute). Shared timing is variable;
these data do not prove a latency improvement or absence of regressions.
All twenty Main A/B pairs (40 actual MP4) and eight detailed
same-code outputs match byte-for-byte within their fixture/profile,
with independently decoded picture IDs (60 exact projected, 30 in
retained two-tick windows), rational PTS and signed stereo PCM including
AAC padding matching references. Separate screen + H.264 webcam +
AAC microphone measurements on Main checked three paired byte-identical
outputs including manual HEVC60; 300 screen and camera slots per side,
complete mix oracle and source integrity. No cap on the other inputs
or manual export.

Deliberately **do not enable Main 10**. A broader held prototype had
eight initial alternating Main10 VFR pairs, then four actual opt-out/on
pairs with lower RSS but unsettled latency. Actual product renderer
wall medians 4.75→5.71s (Draft30), 4.08→6.77s (Motion60); both actual
Motion60 pairs higher (+71.6%, +59.4%), CPU also higher. A/A and B/B
context varied, not evidence the latency cost is absent. Leave Main10
on auto unless comparable future low-latency tests justify a change.

Conceptual upstream: FFmpeg [n7.1.6 HEVC decoder](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavcodec/hevc/hevcdec.c)
uses thread-specific local contexts and advertises frame/slice threading;
[options_table.h](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavcodec/options_table.h)
exposes the thread-count option including auto. LGPL-2.1-or-later
(source headers; distribution build configuration is separate). This
suggests measuring memory versus concurrency; it does not establish
Stillframe's limit or codec parity. No upstream source copied into
the product, executed or added as a dependency.

Packed NSH .9 Web/Chromium/bridge A/B covers qualified Main CFR and
detailed Main VFR, Main10 VFR explicitly uncapped, 60000/1001 HEVC, HD
HEVC and a stationary opaque mask. All 25 paired actual MP4 (including
H.264 and explicit HEVC exports) match byte-for-byte, 2280 rational
video slots and complete PCM per side; 44 paused Draft Go picture
checks, 27 deliberate HTTP200 POSTs, 5 qualified Main drafts capped
and 20 uncapped outputs. Main10 Draft30/60 bytes match both the stable
version and the held broader prototype without its cap. All 360 masked
slots per side have zero interior RGB, six source copies and twelve
saved exports per side stay intact; Split/Undo restores the model and
Draft. Chromium raw HEVC reported videoWidth/videoHeight=0; successful
H.264 Draft playback and FFmpeg import/export are not raw HEVC visual,
AVPlayer or Mac capture verification.


### 0.5.139: Web Source picture-size note (metadata only)

On the packed NSH .9 Web/Linux host, an HEVC MOV with a diagnostic
audio track reached readyState 4, zero video dimensions and zero
observed decoded pictures, without a media error. A deliberate Play
advanced its clock while the stage remained blank; a manually rendered
H.264 Draft had real, identifiable pictures. This is an observed host
behavior, not a codec-availability or native capture guarantee.

Only the Web Source load's nonpositive size sets a small informational
note beneath the stage, with the conditional existing manual Render
preview or available Draft/Draft 60 action. It records the load-time
fact, not a claim of persistent missing pictures. Reset on new media,
retry, error and positive load; suppress when rendered or offline.
No new request, timer, transport behavior, automatic render or selection
change; no renderer/encoder, mask or native playback changes. The lost
Sensitive guide still covers the original and actual rendered output.

Conceptual upstream: Native Shell [Video component, v0.9.0](https://github.com/longbridge/nsh/blob/v0.9.0/website/elements/video.md),
exact commit `24aaed6cad66d4456cbaae5145694dd9c1aafae0`, Apache-2.0
(LICENSE-APACHE). The official packed .9 Web runtime's Video wiring
forwards `loadedmetadata` dimensions via `onLoad`, not later standalone
resize or presented-frame events. VideoRef exposes seek rather than
a live size query. This informs neutral event-specific copy; do not
infer unavailable codec or continuously sample/probe the native player.
No upstream code copied, run as a separate project, or added as a dependency.

Real opt-in regression (existing Chromium/Playwright test tools, no
product dependency):

```sh
python3 -B tests/check-web-source-picture.py --chrome /path/to/chromium --compact --require-blank
```

`--require-blank` requires the tested host's audio-ready, zero-sized
HEVC result on the pinned browser. Without it, the test instead checks
the actual dimensions during `loadedmetadata`: later resize/pictures do
not change that historical fact or require another NSH onLoad. Use
synthetic inputs only. Checks verify actual metadata and decoded markers, retained real HTTP response before load,
real authenticated 404 and explicit Reload, manual Draft selection and
stale Source response, Source/old outputs unchanged, opaque mask, and
compact note geometry and `aria-live=polite`. Differential release QA
compares 5 cases on old/new with three actual outputs per case, rational
video PTS and independent retained-window IDs, complete PCM including
AAC padding and saved output/source pins. In-browser frame callbacks
and canvas reads are not a synchronized compositor recording; report
only bounded sampled picture comparisons, not smooth/native FPS.


### 0.5.140: Exact generated encoder output path in failure diagnostics

A genuine ordinary FFmpeg encoder failure in the Web editor displayed
its absolute, generated `.stillframe-*/output.mp4` pathname in the
error footer/Details. It is a deleted staging file, not the user's
destination. After existing storage, group, cancellation and libass
classification, replace only the exact staging output pathname in the
returned encoder diagnostic with `[temporary output]`. Preserve the
actual cause, unrelated input/encoder diagnostics, operation labels,
user destination guidance and all existing retry/cleanup/publication
semantics. This deliberately does not redact other paths or promise to
sanitize an arbitrary/truncated diagnostic.

Conceptual upstream: FFmpeg [n7.1.6 CLI](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/fftools/ffmpeg.c),
commit `bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee`, LGPL-2.1-or-later
(source header/COPYING.LGPLv2.1; distribution configuration separate).
The CLI propagates parse/transcode errors through cleanup and process
return. Stillframe must use its existing actual process result and
validated file/receipt, not a progress or invocation as success. No
upstream code copied, run as a separate project or added as dependency.

Run `python3 -B Render/test_encoder_storage.py`. The targeted regression
checks exact generated-path replacement with other input diagnostics
retained for MP4, GIF and the pre-existing Draft fallback; it also runs
a real unavailable-encoder error through an isolated test wrapper.
The negative controls retain the original output, no MP4 retry, storage
classification and temp cleanup. Genuine NSH .9 Web/bridge differential
with numbered synthetic H.264 and signed diagnostic stereo PCM keeps
a rendered Draft30 playing through an accepted, held MP4 60 job. Only
the test-owned encoder invocation is faulted; actual FFmpeg exits nonzero.
Explicit Go across a retained cut, playing, disabled mutation controls,
prior output and Draft pins, no stale Copy path or automatic retry,
manual retry with new receipt/same settings, rational frame timestamps
and independent picture/audio oracle are checked. A lost-sensitive
mask fixture remains opaque black. The output/path classification is
not a claim about encoder availability, live capture, native Mac,
compositor FPS or performance.


### 0.5.141: Explicit Web Motion60 retained-cut presentation seek

On the packed .9 Web/Chromium fixture, the logical retained cut at
output 65/60 seconds maps to source 2.4 seconds, but the old Prev/Next
cut dispatch presented time 1.083 and the preceding decoded frame
(ID 105 rather than ID 144). A 31/60 cut rounded up correctly. Use
the existing exact inverse-source Motion60 presentation condition
from .131 for explicit Prev/Next cut only on the confirmed Web Motion60
player. On an eligible target, ask for the first whole millisecond
inside the intended tick; when that picture exists this avoids the
preceding picture. A very short final retained run can round away in
the renderer, so no new picture exists and the tested Web player clamps
to the last available picture while the logical source cut stays exact.
No second command or logical clock change.
The shared arithmetic of the previous frame-key rule is unchanged.
Keep distinct off-grid cuts, typed Go, scrub, Source, regular Draft30,
one-second nudges and native dispatch on the existing paths. No changes
to rendering, sampling, profile ownership, mask, history or export.

Conceptual upstream: MLT [v7.30.0 producer seek](https://github.com/mltframework/mlt/blob/v7.30.0/src/framework/mlt_producer.c),
commit `d6eaddcf916b1f7f560ea3325ca407acf52770b4`, LGPL-2.1-or-later
(source header/COPYING). Its producer seeks separate the cut-relative
playhead from the absolute frame property. Stillframe uses a different
seconds-based NSH VideoRef and retains its exact source coordinate; only
the proven Web Motion60 presentation dispatch is adapted. No MLT code
copied, executed or added as a dependency.

Run `python3 -B tests/check-motion-cut-seeks.py` with the pinned NSH CLI.
The trace verifies 40 single Seek commands from four headless host/edge
fixtures, including ordinary Source/Draft30 and typed controls. A separate
actual packed-Web comparison checks independently numbered moving H.264
pictures at two seams, round-up/round-down and a distinct off-grid cut,
mixed rates, both directions, consecutive clicks and keyboard activation,
exact source Mark In/Trim and Undo, old output receipts, opaque lost-mask
output, and decoded rational frame PTS and stereo PCM from retained
source slices. A separate 1/240-second final-run control has 65 actual
Motion60 frames, not a frame at tick 65: old/new both show last decoded
frame 64 (source ID 105), preserve exact source Mark In/Trim at 2.4 s
and Undo, and have identical rendered files. Do not treat headless macOS dispatch or sampled browser
pictures as native playback, compositing FPS or measured seek latency.

 
### 0.5.142: Exact unchanged Zoom values keep the current player

On a playing, confirmed Draft30 in packed NSH 0.9 Web, selecting
"Use current range" at the exact already-saved Zoom span previously
called commit/mode(false) and sent a redundant project POST. The
browser switched to paused Source. The bridge already detected the
equal project and kept its current Draft file/receipt; there was no
backend data loss. Compare only the fields actually requested with
the selected Zoom before editing. Strict equality of the requested model fields is deliberate;
do not introduce crop-equivalence or a fuzzy threshold. The existing
four-decimal focus-coordinate quantization before this comparison stays
unchanged.
A true change still validates, saves, invalidates the old Draft and
enters history exactly as before. Keep mask, renderer, native player/capture code, actual focus selection,
slider gesture guards and other transport policy intact.

Conceptual upstream: Qt [QUndoStack v6.8.3](https://github.com/qt/qtbase/blob/v6.8.3/src/gui/util/qundostack.cpp#L388-L406),
commit `c07c2d5a527a644d36e7853d55132ae38921682f`. Source SPDX options:
Qt Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only.
Obsolete/no-effect commands should not consume history; Stillframe
instead avoids dispatch of a known unchanged edit before any transport
side effect. No Qt code, execution or dependency is used.

Run `nsh test --release zoom-noop.test.tsx`: two host fixtures exercise
repeated existing range while playing a Draft, real selected-Zoom range
change and Undo; another repeats the same real pointer-placement position
after an actual source edit. Supplement with actual packed Web and
bridge, 30/60 fps Draft, mixed-rate synthetic clips, click and keyboard,
repeat an already-saved focus while Source plays. Require no new
project POST or change of confirmed player/receipt for equal values.
The wide actual Web A/B has seven encoded outputs per case (plain and
lost-sensitive), 2,310 video frames per side including 1,155 opaque RGB-zero
frames, exact rational PTS and independent signed stereo PCM parity.
Each case has 14 vs 11 deliberate project/render/export POSTs, eliminating
exactly three duplicate project requests. Real focus/range changes and two
Undo actions still save correctly. The actual prior Draft receipt and file
remain verified through an unchanged edit, and saved export/source pins
remain intact.
No native capture or general performance claim.

 
### 0.5.143: Exact mixed-speed projected 60 fps clock

At 2×, a projected 60 Hz source tick can fall exactly halfway between
two 60 Hz output ticks. AVTB quantization before the final fps filter
can move a half tick to the wrong side of FFmpeg's existing nearest
rounding. For the measured 1×/2×/0.5× edit, restore 1/120 **after**
source sample admission and edit timestamp mapping, not before
input projection. Restrict the guard to exact integer-microsecond
and 60 Hz source cut edges, exact whole 60 Hz output slice lengths
and offsets reconstructed from the declared cuts with Fraction,
multiple effective runs and at least one 2× rate. The admitted rates
can be any subset of 0.5×, 1×, 2× that contains 2×; two separated
all-2× runs are eligible. No approximate
true-CFR detector: MOV/MP4 H.264 upright zero origin and exact
average 60 are metadata guards; the already existing fps=60
projection uses real input presentation timestamps, including
VFR picture holds/skips. The change affects only Natural H.264
60 fps sequential screen-only Draft/manual output, with absent
events or both explicit pointer switches off. Exclude mask,
camera, separate mic, zooms, captions, all other rates/fps/codecs,
off-grid edges, input seek and omitted assets. Keep real audio cuts,
encoder configuration, other grid decisions and fallback policy.

Conceptual upstream: FFmpeg [n7.1.6 vf_fps.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_fps.c#L107-L112)
and timestamp rescaling around L249, commit
`bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee`, LGPL-2.1-or-later source
header. The existing nearest rounding is not changed; restore only
the exactly representable edited lattice. No upstream code copied,
run separately or added as dependency. No new packet scan.

Run `python3 -B Render/test_speed_grid.py`. The source-PTS oracle
rounds actual decoded input timestamps onto the existing 60 Hz
projected clock, keeping the last frame on a tie, then independently
maps retained intervals/rates onto rational output ticks. Compare
ordinary CFR and exact-average adversarial VFR (not equivalent
physical cadence). Direct renderer A/B of 22 synthetic cases:
five eligible 210-slot pairs correct 21 positions each (including
an exact touching equal-rate Split with encoded/PCM equivalence to
its unsplit counterpart); two separated all-2× runs correct 37 of
48 positions. Six eligible pairs match the projected ID oracle.
16 excluded pairs retain exact filter graph and encoded bytes,
including full opaque mask. Independently decode exact PCM from
the source sample slices, standard atempo/limiter and AAC; validate
output PTS, source identity and prior receipts. Actual Web editor
test applies 2× from a precisely selected Source interval, checks
Motion60 vs manual60, excluded Draft30, playback across the rate
boundary and exact Undo. Do not treat the projected grid as physical
capture FPS, a native playback guarantee or encoding latency claim.


### 0.5.144: A bounded 0.5x retained audio tail context

The established 4x context remains untouched. On the tested FFmpeg
7.1.6 host, a single atempo=0.5 flush of 768 retained samples may
return zero samples, so the existing output padding yields complete
digital silence for the user's 1,536-sample slowed range. Count
effective source runs (after touching same-rate coalescing). Admit
only exact declared rate .5, positive rounded 48 kHz source range
length <=800 samples and positive rounded output length <=1600
samples, no more than 8 eligible runs per track. Append 3,200 zeros
after the existing atrim (not to the source track), then the existing
tempo, precise output trim/pad and concat. This is bounded added
context, not a promise of reconstructed, pitch-perfect or longer
speech. The added context contains only zeros, not extra discarded source
samples. Existing decoding and resampling can already spread a coded
marker near a boundary; downstream cleanup, normalization, limiter and
AAC can change neighboring samples or the full mix. No global clock
correction, filter coefficient or video/mask change.

Conceptual upstream FFmpeg [n7.1.6 af_atempo.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/af_atempo.c#L236-L269)
and [fragment flush](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/af_atempo.c#L830-L920),
commit `bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee`,
LGPL-2.1-or-later in source header. WSOLA is a windowed
overlap algorithm; the tested input may end before it has a usable
fragment. Preserve the installed filter and supply only zero context
to the already-selected slice. No upstream code copied/executed
separately or added dependency.

Run `python3 -B Render/test_short_slow_audio.py` alongside the prior
4x regression. Test exact 800/801 declared sample boundary, 8/9
runs, merged same-rate slices, no other rates, signed diagnostic
channel polarity and true silence with opposite-channel discarded
neighbors. The independent oracle physically slices source bytes,
appends zeros, uses float format as in the actual audio path, and
compares the retained output before AAC, including exact other
kept samples. The direct old/new check on 19 paired MP4s keeps
all 1,109 decoded video slots and clocks intact; 11 excluded/silent
pairs byte-identical and 8 eligible pairs change audio. System PCM,
separate lossless ALAC and AAC mic, 44.1 kHz source, both tracks,
camera and lost-sensitive mask controls. A longer 0.5x cleanup/normalize
case is excluded by length, not by effect switches. Eligible tiny
runs still pass through the existing effects. Five additional direct
pairs cover ALAC mic start 1.404 s inside the short slice, 1.420 s
after it (unchanged silent retained slice), and tiny mic cleanup,
normalize, or both. All ten full decoded PCM outputs match the
independently sliced source plus original downstream processing.
The same real packed Web
entrypoint selects the 16 ms range, applies .5x, renders, exports
and Undoes; independently derive PCM from the physically retained
slices and actual rendered duration. Existing normal-speed output
duration rounding and AAC padding are not newly fixed by this path.
No native, physical listening, measured speed or general audio quality
claim.


### 0.5.145: Quantized final GIF hold at the editor's 15 fps

GIF packet timestamps use a 1/100 second time base. The muxer
uses the next packet's start to determine the previous delay
and an explicit final_delay at trailer. Keep the existing sample
count and timestamps. On the default 15 fps GIF path only,
choose the last hold as round(N*100/15) - round((N-1)*100/15),
computed from the exact Fraction, where N is the number of rendered
pictures (at least one). The denominator is odd; no ambiguous
half-ties occur. This yields 6 or 7 centiseconds and closes the
loop at the nearest representable N/15 seconds. The older constant
7 adds 1 centisecond to N=2,5,8,17 etc. No other explicit GIF
frame rate or encoder/decoder, video projection, audio or mask
policy changes.

Conceptual upstream: FFmpeg [n7.1.6 libavformat/gif.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavformat/gif.c#L75-L200),
commit `bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee`,
LGPL-2.1-or-later source header and 1/100 time base. The installed
muxer's final_delay option is in centiseconds; preserve it, simply
use the intended quantized final difference. No upstream code
copied, separately executed or added dependency.

Run `python3 -B Render/test_gif_loop_clock.py` against the actual
GIF encoder/muxer. Compare packet timestamps and delays for 1–5,
8, 17 frames plus existing explicit FPS controls. Direct 20
paired actual GIFs, 151 decoded slots per side: 9 eligible pairs
are identical except one changed byte in the final GCE delay,
11 others byte-identical. Compare raw full RGBA, loop extension,
all flags, palette/image descriptors, previous GCE/packet timing;
includes 131 frame-update GCEs carrying a transparency flag
(composited RGBA still identical), static repeats, actual VFR screen, camera, mixed-speed trimming, opaque mask and
other explicit frame rates (10/24/25/30/60). The real editor
workflow uses typed Source range, Trim or 2x, Motion Draft, manual
GIF and MP4, Undo and receipt preservation. Independently decode
source picture IDs and timestamps using the existing AVTB
quantized projector, verify GIF centisecond packets and complete
source-sliced signed PCM for the unchanged Motion60/MP4. Four
actual wide Web A/B cases: 12 GIF pairs / 78 frames each side,
8 Draft60/MP4 pairs / 108 frames each side, 5 GIF pairs change
only the last GCE low byte; all other pairs byte-identical.
No GIF audio, perceptual quality, playback, performance or native
macOS claim.

### 0.5.146: Frame-sampled pointer uses the existing zoompan window gate

Motion.filter already admits zoom windows at ceil(position*fps-1e-7).
The old frame-sampled projection instead bisected continuous float
positions. A sum such as 2.8000000000000003 could keep the preceding zoom
in the overlay at frame 168 even though zoompan chose its successor.
Store the existing admitted frame indices once; both the existing
filter and frame-sampled cursor/click projection use them with the
same rightmost-window rule, including coincident quantized boundaries.
Only the branch choice changes; do not alter zoom coefficients, position
of events, time-domain smoothing, click lifetime, or output clocks.
The default continuous projection remains unchanged for camera avoidance;
the mask and source/audio pipelines are not modified.

Conceptual reference: FFmpeg [n7.1.6 vf_zoompan.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_zoompan.c)
and [vf_overlay.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_overlay.c),
commit `bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee`, LGPL-2.1-or-later
source headers. Zoompan evaluates on the output frame index; overlay
evaluates on its own per-frame counter. Use the app's existing output
frame gate rather than converting back to a floating time for selection.
No upstream code copied, executed separately or dependency added.

Run `python3 -B Render/test_pointer_zoom_clock.py`. Verify the
exact 2.8 s mixed-speed seam at 15/30/60 fps, 24 fps off-grid,
an interval between ticks, and actual RGB positions of a diagnostic
marker and click accent. Separate unchanged continuous projection from
frame-sampled projection. Preserve the input media and prior saved
exports; compare actual editor Draft30/Motion60, manual MP4/GIF
and Undo, decoded IDs/PTS/PCM and lost-sensitive control. Compression
and integer crop geometry limit pixel coordinates; do not claim exact
subpixel alignment, native capture cadence or whole-app speed.

### 0.5.147: Continuous pointer windows for an exact touching Split

The historical transparent video-split change in 0.5.23 deliberately
left the original pointer cut list alone. With a pure Split in a
retained source run, that made an already-visible click halo end
at the artificial boundary and cut off cursor lookahead/smoothing
even though no source was removed and the rate stayed identical.
Keep the original cut objects and exact cut-frame ownership and
source-time mapping (0.5.94); only share the pointer interpolation,
smoothing and halo admission bounds among immediately touching
pieces with **exactly equal** source endpoint and rate. This is not
a tolerance or a timeline normalization. A positive gap of even 1 ns,
any rate change and every mask project keep the old boundary policy.
The existing sparse sample cutoff, visibility handling, 0.38 s
halo lifetime, ease/zoom and continuous camera avoidance are unchanged.
The existing source/audio sample and privacy clocks are not modified.
No newly shared event window crosses a genuine gap. The inherited event
lookup (including its existing epsilon and prior-position carry) is unchanged;
this is not a blanket claim that no pointer state can originate in a
discarded interval.
Do not infer equality of every possible encoded split from represented
floating-point times; the shared bounds are the intended correction.

Conceptual upstream: OpenTimelineIO [Time Ranges, v0.18.1](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/v0.18.1/docs/tutorials/time-ranges.md),
commit `44236713c1db295a6ffc66189ae98dbdfd0cb9c4`,
[Apache-2.0](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/v0.18.1/LICENSE.txt).
Separating the source range from its placement in a parent timeline
helps distinguish a retained span from an editorial boundary.
This is an editorial-model concept only; OTIO does not specify
Stillframe's pointer effects or this policy. No upstream code copied,
executed or dependency added.

Run `python3 -B Render/test_pointer_split.py`. Use actual output at
15/30/60 fps with a click already active at 1.6 s; an exact plain
split must match the unsplit rendered picture. Verify the existing
cut-owned clock, hide, sparse and multiple touching windows, a
1 ns removed gap and rate-switch controls. Actual packaged Web editor
Split, Draft30/Motion60, MP4/GIF and Undo on synthetic numbered
source/camera and diagnostic stereo; retain original media and old
manual outputs. Compare decoded IDs, frame PTS, PCM and mask
controls. Continuous camera routing stays separate from the sampled
pointer window. No native or whole-app performance claim.

### 0.5.148 — exact click-halo atlas symmetry, scoped CPU reduction

The P7 RGBA ring atlas in `Render/art.py:rings` is an offline raster
asset of 11 age tiles. Its previous scalar generation recomputed
the identical radial distance for every age and every symmetric
pixel. Compute each original half-pixel `hypot` once per independent
quadrant position, precompute the existing age radius/opacity and
RGB/alpha tuple, then mirror whole pixels **within** each tile and
whole completed rows. Preserve the exact arithmetic ordering of
distance minus radius, glow, fill, alpha rounding, tile layout and
header. No tolerance, global cache, new dependency, temporal
sampling, event admission, geometry, zoom, camera avoidance, mask,
audio, decoder or encoder change. The product domain is the 117
even sides from 24 through 256; the direct helper also retains its
odd-size center and nonpositive empty output behavior.

Conceptual upstream: Skia
[radial gradient coordinates](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/shaders/gradients/SkRadialGradient.cpp#L73-L79)
and [radial-distance stage](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/opts/SkRasterPipeline_opts.h#L3956-L3960),
commit `ae7832b3cf975e1d6a7bad2935d12c80cab235cc`,
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE).
Reuse of a radial distance field is a general graphics idea; Skia is
not the Stillframe renderer specification. No upstream source copied
or executed and no dependency added.

Run `python3 -B Render/test_ring_raster.py`. Compare the complete PAM
header and RGBA bytes with an independent scalar oracle over all
117 admitted sides plus eight odd/empty controls, all eleven ages.
Keep the exact distance-operation-count test and color/alpha cases.
For actual stage performance, two synthetic same-process runs used
alternating AB/BA with identical colors, plus same-code A/A:
six and then eight paired observations per side.
All 56 paired CPU and wall measurements were lower. Replicate:

| Side (px) | Median CPU ms old → new | CPU paired B/A median (range) | A/A CPU median (range) |
| ---: | ---: | ---: | ---: |
| 24 | 4.347 → 0.837 | 0.185 (0.129–0.213) | 1.015 (0.906–1.359) |
| 78 | 51.850 → 8.429 | 0.162 (0.134–0.311) | 0.992 (0.855–1.081) |
| 156 | 170.138 → 25.525 | 0.150 (0.128–0.159) | 0.968 (0.880–1.002) |
| 256 | 468.517 → 69.664 | 0.150 (0.140–0.182) | 0.999 (0.937–1.082) |

Repeat paired wall ratios ranged 0.129–0.310 with noisy A/A controls.
Preserve the observed spread and distinguish the paired median ratios
from ratios of independent medians. Separate tracemalloc Python
allocation peaks (not RSS) changed 58,613→69,385 B at side 24,
564,908→557,047 at 78, 2,274,835→2,169,441 at 156 and
5,964,122→5,803,597 at 256. The smallest case uses ~10.8 kB more.
Do not extrapolate this measurement to an entire render, preview
latency, playback FPS, total process memory or native capture.

Actual direct A/B encoder gates: seven pairs, 456 frame slots per
side, min/cap/custom colors, mixed .5/1×, clicks disabled, no event,
opaque lost-sensitive screen with active camera/click halo, and GIF.
Actual packaged NSH .9 Web at 1280×780 and 1024×660: equivalent
synthetic sources, click toggle, Motion Draft, MP4, Undo; an extra
masked wide case. Fourteen output pairs/1,260 frame slots per side
include the repeated compact viewport, with 18 deliberate POST
requests per side. Every tested pair retained exact encoded bytes,
and independent decoded picture ID, camera ID, rational PTS/GIF
clock and signed source-slice audio oracles passed. Opaque source
ROI remains black; an intentionally visible click halo/camera overlay
need not make the whole composite black. Source and preexisting
manual output pins unchanged. A separate long real encode was
cancelled on each build after actual FFmpeg progress and staging
bytes were observed; exit 130, old destination inode/mtime/hash
unchanged, temporary staging removed. This is not a measurement of
cancellation during atlas generation.

Native capture under rapid motion and the tracker remain separate
macOS verification debt.

### 0.5.149 — exact visible-cursor polygon raster, scoped CPU reduction

`Render/art.py:arrow` used to rebuild seven edge coefficients,
crossing conditions and row projection terms for every pixel of
its static P7 RGBA asset. Precompute fixed edge deltas/squared
length, exact half-pixel abscissae, each row's relative Y/product
and strictly crossed abscissae. A sorted crossing list and
`bisect_right` preserve the previous even-odd rule, where x exactly
at an intersection is excluded from the count to its right.
The remaining per-pixel clamped projection retains the same
dot addition/division, endpoint limits, hypot, signed distance,
fill, gray stroke and alpha rounding. No change to polygon, size,
layout, motion/visibility/halo/camera clocks, effects, mask,
audio or encoder. Per-call O(side) abscissae and O(edges) row
terms only; no retained global cache, external code or dependency.
The production domain is all 123 even sides from 12 through 256;
odd and empty direct helper behavior is unchanged.

Conceptual upstream: Skia
[edge builder](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/core/SkEdgeBuilder.cpp#L357-L381)
and [scanline even-odd walk](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/core/SkScan_Path.cpp#L116-L151),
commit `ae7832b3cf975e1d6a7bad2935d12c80cab235cc`,
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE).
Separating edge setup from scanline traversal is a general raster
concept; Skia's implementation is not the Stillframe polygon or
signed-distance specification. No upstream code copied or executed.

Run `python3 -B Render/test_arrow_raster.py`. Exhaustive external
old/new comparisons covered all 123 product even sides plus 15
odd/empty controls, entire P7 header, RGB and alpha. The two
included independent scalar tests cover representative and crossing/
vertex coordinates. The older implementation was correct visually;
this optimization is byte preservation, not a visual bug fix.

Two matched same-process runs, static P7 generation into a byte
sink (not file I/O or encoding), AB/BA and interleaved A/A:
four then eight pairs per side. Preliminary 20/20 CPU/wall lower;
repeat 39/40 lower. Repeat paired CPU ratios and absolute medians:

| Side (px) | Median CPU ms old → new | Paired CPU B/A median (range) | A/A CPU median (range) |
| ---: | ---: | ---: | ---: |
| 12 | 0.750 → 0.435 | 0.556 (0.240–4.246) | 2.096 (0.262–5.292) |
| 40 | 11.029 → 5.392 | 0.510 (0.264–0.829) | 1.208 (0.815–2.161) |
| 78 | 80.581 → 30.119 | 0.353 (0.237–0.745) | 0.723 (0.354–1.111) |
| 156 | 256.896 → 118.853 | 0.459 (0.234–0.593) | 1.297 (0.764–1.465) |
| 256 | 559.101 → 279.091 | 0.482 (0.340–0.803) | 1.060 (0.675–1.947) |

The tiny side-12 individual outlier was retained (wall B/A up to
4.248). With independent fresh assets and exact comparison inside
each larger timed batch, eight more AB/BA pairs per size (64
calls at 12, 16 at 40) all CPU/wall lower, paired CPU median
0.497 (0.445–0.721)/0.447 (0.413–0.687), A/A medians
0.979/0.933. No asset reuse across calls. Separate tracemalloc
peaks old/new 2,901→5,013 B (12),14,773→17,725 (40),
50,439→54,719 (78),199,382→206,174 (156),
553,488→563,448 (256). Temporary +2,112…9,960 B, not RSS.
Six balanced fresh-process peak-RSS pairs per 12 and256 all
measured equal (12,544 and13,056 KiB, respectively), including
interpreter/module/one generated asset. This resolution cannot
show small temporary differences. Do not claim full render,
app RAM, preview latency, FPS, or native capture benefit.

Actual direct encoder gates: seven A/B pairs/432 slots per side,
min/4K cap, cursor off, both effects, click-only and GIF.
Actual packaged NSH .9 editor wide1280×780 and compact1024×660,
physical Cursor size + (2→2.25), Motion Draft60/H.264 MP4 and
Undo. Twelve encoded pairs/1,080 slots per side include repeated
viewport; eight deliberate POST per viewport. Exact source and
older manual outputs pinned. Independent physical source/camera
ID, rational video and GIF clocks, signed source-slice PCM,
opaque source marker region and moving arrow/hidden interval
oracles (576 lost-source marker-band slots RGB0; broader ROI
maximum1, not fully black composite; 360 visible arrow bbox and
72 hide slots across Web per side); visible camera/arrow remain intentional outside source
mask semantics. Direct min/cap controls verify encoded media,
IDs/PTS/PCM and admitted sizes, not a separate direct spatial
cursor oracle. Whole encoded outputs compared, not a measured
render time. Native verification remains separate debt.


### 0.5.150 — exact one-second button on confirmed Web Motion60

The explicit ±1-second toolbar used the old floating seconds path,
unlike Shift+Arrow on a confirmed Motion Draft60. At an exact 5/60
anchor the actual .9 Web host normalized +1 s to 1.083 s, so the
paused picture was source ID109 rather than the retained scene's
ID110. Reverse normalized to .083 s and showed4 instead of5.
A further +1 across the cut into an opaque lost-track span showed
camera199 rather than200 (underlying source remained occluded).

`UI/editor.tsx:nudge` uses the existing exact
`motion60DisplaySeek(playhead(), position())` predicate as exact
in-range anchor admission [0, duration), including zero but excluding
logical EOF, only on Web with confirmed Motion60.
Call the existing one-second key-step logic with ±60 ticks, clearing
`arrowRun` before and after each independent button. Exact inverse
anchors use integer ticks and existing presentation-only whole-ms
seek; no tolerance is added. Off-grid/EOF anchors take the exact
previous seconds branch. Clamped target, Source, standard Draft30,
Go, scrub, native host, media selection/renderer/AV/mask and project
write rules are not changed. An already rounded-away tiny tail has
no new picture, and no claim about native display follows.

Conceptual upstream: Shotcut v25.05.11,
commit `69a88778a5d2cb908566dcaadb106a0fe21ee79d`,
[Player one-second actions](https://github.com/mltframework/shotcut/blob/69a88778a5d2cb908566dcaadb106a0fe21ee79d/src/player.cpp#L640-L648)
and [frame-index seek](https://github.com/mltframework/shotcut/blob/69a88778a5d2cb908566dcaadb106a0fe21ee79d/src/player.cpp#L867-L877),
[GPLv3](https://github.com/mltframework/shotcut/blob/69a88778a5d2cb908566dcaadb106a0fe21ee79d/COPYING).
Its integer-frame actions illustrate consistent frame-based transport,
not a seconds-to-frame rule or implementation to import into NSH.
No upstream code, assets, execution or dependency.

Run `python3 -B tests/check-motion-nudge-seeks.py` with NSH .9.
The same added test against .149 yields exactly two incorrect
presentation dispatches out of 26, and .150 gives 26 exact single
commands, including a grid-near but intentionally off-grid typed
anchor, clamping and EOF reverse, source/standard Draft30, and
native host dispatch (not real AVPlayer). Actual packaged Web
1280×780 and 1024×660, trusted pointer and physical Stage keys:
exact 5/60→65/60/5/60, round-up ticks1/61, a button→frame→button
chain, masked 125/60 crossing, off-grid .079↔1.079, both clamps,
Source .2↔1.2 and Draft30 .1↔1.1. The observed browser setter
for three corrected actions is 1.083→1.084, .083→.084,
2.083→2.084; visible screen/camera IDs109→110,4→5 and masked
camera199→200. Seventeen scoped actions per viewport each dispatch
one actual media-clock setter; no extra POST or playback. Existing
keyboard and noneligible action observations unchanged. Three
explicit render/export POST200 each viewport, no project save.
Source/project and earlier manual export inode, mtime and hash
unchanged across the actions. The final screenshots contain only
synthetic numbered frames.

Six complete paired media files across the two sizes (900 slots
per side, three unique encoded files), exact encoded bytes. Physical
source/camera each carry 300 distinct decoded IDs and n/60 PTS.
Motion60 and manually exported60 each have 180 exact independent
rational output slots with the intended visible screen and camera
IDs; all actual output PTS verified. Existing standard Draft30
bitstream is identical A/B; its separate ideal floor projection
has 44 camera slots one physical source tick advanced (25 visible
screen slots also one advanced, 19 masked), and a conservative
early opaque source slot52 with camera149. This is not a Draft30
cadence correction; preserve the observation rather than assert
perfect source sampling. Each standard Draft30 has 37 logically
masked slots plus that one early opaque slot; the source number
band and measured broad top/left separate from the camera remain
RGB0 in all 376 such slots across tested files per side. No mask
tracking change or general privacy claim. Independently concatenate
physical signed stereo PCM source sample slices [0,24000),
[60000,120000), [144000,204000), apply the existing limiter then
separate AAC encode/decode with actual priming removal. Exact
declared 144000, decoded 144384 samples/channel including codec
padding per file; every decoded signed word matches the reference.
No real capture, playback FPS, latency, whole-app resources or
native/macOS verification claimed.


### 0.5.151 — owned explicit Source-gap entry into confirmed Web Motion60

The existing Source-gap policy picks the next retained source start when
the user opens a draft. Actual Web .9 could seek a millisecond too early
at an exact 60 Hz seam after the load: 65/60 normalized to 1.083 s and
displayed the preceding valid picture105 instead of next picture144.
98/60 normalized to 1.633 s and displayed the preceding unmasked
valid scene176 rather than the selected next opaque scene with
camera210. This is wrong selected-picture behavior, not a claim of
protected source leakage from the encoded masked scene.

`UI/editor.tsx:mode` records a one-shot presentation target only for a
deliberate transition from loaded, nonfailed Source in a removed gap
to an available confirmed Web Motion60 draft, with no pending/failed
render or disconnected service, a real next retained start, and the
existing exact inverse-in-range `motion60DisplaySeek` predicate.
The model/source playhead still uses the untouched retained-start policy.
For a current instance's load, compare the current app URL, video-instance
token, model identity, source coordinate, paused state, profile and
rechecked exact presentation tick. NSH .9 onLoad does not expose a
resource ID: the guard checks current app state, not event-payload
resource provenance. The held-response tests establish the observed
resize, Source, Go and edit/Undo cases only, not immunity to arbitrary
delayed or duplicate callbacks. Other transport, mode, changed
project/URL, draft failure/disconnect, retry or media end/error clear the
hint. No additional seek: the existing callback's single seek uses the
owned presentation value or its previous path. A resize retaining the
same owned entry is not a different intent. No rounding tolerance or
promise of a new picture at logical EOF or an already rounded-away tail.

Only this gap-to-Draft action is changed. Source kept-point entry
(including exact kept 2.4→old 1.083/105 on the tested host), off-grid
points, tails, all other time controls, standard Draft30, native host,
capture, render/mask/audio and persistence are not broadened. The exact
kept-point negative is intentionally outside this repair, distinct
from the documented removed-gap policy.

Conceptual upstream MLT Framework v7.32.0
commit `066da68e735a6a75083d992844cbaa5932d7d74f`,
[playlist clip start and source in/out](https://github.com/mltframework/mlt/blob/066da68e735a6a75083d992844cbaa5932d7d74f/src/framework/mlt_playlist.c#L627-L645)
and [producer frame position/EOF](https://github.com/mltframework/mlt/blob/066da68e735a6a75083d992844cbaa5932d7d74f/src/framework/mlt_producer.c#L338-L374),
[LGPL-2.1](https://github.com/mltframework/mlt/blob/066da68e735a6a75083d992844cbaa5932d7d74f/COPYING)
or later (source headers). Concept: selected timeline clip start,
physical source frame and display/EOF handling are distinct. MLT's
integer clock is not NSH's normalized media time; do not import its
implementation. No upstream code/assets copied, run or added as a
dependency.

Run the real optional synthetic regression with the pinned NSH .9,
FFmpeg, Playwright and sandboxed Chromium on Linux:
`python3 -B tests/check-gap-draft-entry.py --chrome /path/to/chrome-headless-shell`.
It creates a disposable numbered recording/camera and signed diagnostic
PCM, real authenticated bridge and packaged Web. Optional `--work`
specifies a *fresh* private directory to retain the actual proof, rendered
files and screenshots. It does not call a recorder. Actual baseline
red at two down-rounded gap entries, corrected candidate green.

Per viewport (1280×780 and 1024×660), three physical scrub gestures
(each four observed media setters, gap held without new seek or mode
switch, release Source); seven explicit Draft entries each one
metadata-triggered seek; three held-authenticated-response races
(resize one, newer Source one, newer Go two legitimate setters).
The corrected three boundary actions per viewport (normal visible
65/60, masked 98/60, resize-held 65/60) show the intended source/camera
IDs, all other controls unchanged. Each held response matches the
actual prior preview bytes/Range on the local service; no fabricated
media or status. The deliberate Drop shadow edit+Undo control occurs
after the no-write transport phase and earlier manual MP4. Exactly
two intentional project writes, only the existing source seek on edit,
no seek from the old held draft and no seek on Undo, Source2.4/id144
retained and exact model restored. Three deliberate preview/export
POSTs plus the two deliberate project POSTs per viewport, all accepted;
no project writes or automatic playback from transport. Source and
prior export inode, mtime and bytes pinned; the project pin unchanged
through the no-write phase and exact model restored after deliberate
Undo, which has its own new project receipt.

Six complete A/B MP4 pairs across two sizes, 790 slots per side, all
encoded bytes identical. Physical camera/screen each 300 decoded
distinct IDs/n/60 PTS. Motion60 and manual60 each 158 output slots,
exact rational PTS, visible source and camera IDs from independent
retained source slices; 60 logically masked slots per 60fps file.
Standard Draft30 79 slots/file keeps the same prior bitstream and
PTS: versus ideal floor projection, 54 existing exceptions in each
file (32 visible +1,20 masked camera +1, early next-scene selections
slot15 source30→72 and slot32 source105→144). All 30 logical masked
slots per Draft30 file remain opaque, and all 300 masked slots across
the tested files per side have marker band RGB0 and top/left ROI max0;
this is not a general privacy assertion and the separate camera is
intentionally visible. No mask tracking or 30fps render optimization.
Separately concatenate physical signed source sample slices
[0,24800), [57600,84800), [115200,141600), [168000,216000), apply the
existing limiter and an independent AAC encode/decode with priming
removed. The logical 126400, container-declared 126384 and decoded
126976 samples/channel including codec padding per file unchanged;
all signed samples match reference. No measured native capture,
playback FPS, latency, whole-app CPU/RSS or physical playback claim.


### 0.5.152 — demand-limited click-only overlay tracks

The offline graph previously called the complete `cursor_tracks` function
even when Show cursor was disabled and Click highlights enabled. The ring
overlay did not consume the generated cursor index, interpolation/smoothing
work or per-frame cursor list. `click_tracks` builds only the halo position
and age for this exact state; `Graph.pointer` still validates cursor scale
and smoothing before admission. Keep original event parsing, order, source
window, cut-frame clock and zoom projection, hide and age semantics.
The original `cursor_tracks` body, default API and default/cursor-only
call remain unchanged; both-off stays the existing bypass. Do not skip raw
records when camera avoidance independently consumes clicks. No mask,
retained source, renderer sampling, encoders, camera, audio, native or UI
behavior changes.

Conceptual upstream: FFmpeg n8.0, commit
`140fd653aed8cad774f991ba083e2d01e86420c7`,
[split filter output demand](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/libavfilter/split.c#L70-L95),
[LGPL-2.1](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/COPYING.LGPLv2.1)
or later (source header). Its active-output forwarding avoids cloning a
frame for a finished output; here the independent selected effect omits a
Python track that the current graph never consumes. No upstream code/assets
copied, run or added as a dependency; not a new FFmpeg option or change to
the encoder.

Linux scoped benchmark only: immutable synthetic motion/event inputs
created outside timed calls (dense 300s, 120Hz events/60fps output; mixed
90s source, 120Hz events/30fps output, gaps, touching splits/rates/zoom;
sparse 10s/15fps, batched 64 calls with fresh results; smoothing .8
in the benchmark even though the click track is independent of it). Interleaved
8 alternating AB/BA pairs and 4 A/A pairs per mode and fixture, exact
selected array equality on every call outside the timed region. A broad
prototype attempting both single-effect optimizations was rejected:
the mixed shared-default control median CPU B/A was 1.140, above the
predeclared 1.10 cap. Retain that failure; do not ship the broad prototype.

The narrowed implementation preserves the original cursor function
source and executable Python bytecode/constants/defaults. The first
narrowed mixed shared-default median remained noisy at 1.169. One
predeclared identical-protocol confirmation (1.010) was run, retaining all
initial and repeat rows. Combined click-only and unchanged controls:

| Fixture | Click-only CPU ms median A→B | paired CPU median (range), lower pairs | A/A CPU median (range) | unchanged cursor-only / both paired CPU median |
|---|---:|---:|---:|---:|
| dense | 179.349 → 30.447 | .172 (.103–.230),16/16 | 1.044 (.520–1.630) | 1.031 / .972 |
| mixed | 28.143 → 5.749 | .215 (.113–1.871),15/16 | .972 (.710–1.090) | 1.072 / 1.096 |
| sparse, 64 calls | 41.559 → 9.229 | .230 (.137–.361),16/16 | 1.143 (.799–1.627) | .983 / .975 |

One mixed click-only CPU pair was slower and the unchanged mixed
both-enabled control was near the limit (paired CPU median 1.0962,
range .706–3.110, only 4/16 lower; wall median 1.101, absolute CPU
medians 28.354→28.468 ms); mixed cursor-only median 1.0718,
range .779–1.375, also 4/16 lower. Same-code A/A mixed both CPU
median .986, range .771–1.229. The cause of the observed variations
is not proven; code identity and numerical gate passage do not prove
no timing regression or guarantee latency.
Predeclared combined CPU gate required click-only long-fixture median
≤.65 and ≥14/16 lower plus unchanged controls ≤1.10. It passed. Click-only
wall medians .167/.215/.230 are contextual, not a full-render timing.

Three separately traced calls per mode/long fixture had identical
tracemalloc peaks run-to-run: dense click-only 4,127,328→1,792,256 B,
mixed 543,536→211,448 B; both-enabled and cursor-only unchanged. Four
balanced fresh-process peak-RSS pairs per mode/long fixture gave the
same 38,644 KiB high-water measurement including interpreter and input
setup (also present before the call), so no RSS reduction is established.
These are per-call Python track-building measurements; no encoder, UI,
whole-app memory, wall interaction latency, FPS, native/macOS capture or
mask tracking benefit is claimed.

`Render/test_click_tracks.py` checks exact halo/phase parity with the
existing full function at 15/24/30/60 fps, mixed speeds/touching and
separated cuts, overlapping zoom, equal-time click order, sparse
holds/hide, empty/no-click logs, continuous split admission, plus graph
dispatch/required smoothing validation. No new runtime dependency.

Actual synthetic encoder controls compare complete normalized filter
graphs, input options and generated assets; twelve old/new direct encoded
pairs (1,935 output slots/side), including unmasked touching splits,
masked lost-track source, 30/60fps and GIF15, zoom, no active clicks
(equal to disabled effect), camera-only avoidance despite both overlays
off, click-only avoidance, fixed camera and the unchanged cursor-only/both
paths. Camera avoidance selects 27 observed patch positions in both
moving-camera cases; no changed routing. The zoom control checks camera
IDs, PTS and file/PCM identity, not every cropped screen ID.

Packaged actual NSH .9 Web on sandboxed Chromium151, wide1280×780 and
compact1024×660: trusted Show cursor / Click highlights switches and
Undo to both-enabled initial state, plus actual Motion Draft60 and manual
60fps MP4. Nine rendered outputs and fifteen accepted POSTs per viewport
and side (nine render/export, six deliberate project changes/Undo).
No automatic extra writes; source/event and earlier export hashes,
inode/mtime stayed pinned; the deliberate Undo creates a new project
receipt for the original model. Selected click-only state displays
the actual cyan halo with cursor off; at paused .25s the numbered
screen and camera both decode15. Both/click-only observed 54/51 cyan
pixels in the sampled stage canvas, cursor-only and neither 0. Undo's
Motion60 file equals the original both-enabled draft.

All 18 Web pairs and 12 direct pairs encoded files byte-identical,
5,175 slots per side. Physical screen and tinted camera independently
decoded 300 source IDs and exact source PTS at n/60. On the 18 Web60
pairs, all 3,240 visible/masked source and camera IDs match the
independent retained clock; 1,080 masked source marker/top/left slots
RGB0. Direct60 matches camera IDs and visible unobscured screen markers;
where the deliberate camera move covers the screen band (77 slots per
moving-camera case), only unobscured marker bits are assessed. The
independent detector uses the known fixed 54px camera grid after measuring
the actual tinted patch; compression fringe is not its boundary.
Direct mask60 contributes 60 more observed opaque source band/top/left
slots RGB0. Visible click effects and camera are outside the source
mask guarantee. Existing lower-rate direct standard Draft30 selects
41 adjacent +1 source/camera ticks from the ideal floor clock; GIF15
selects +1 for23 and +2 for22 of45 slots. Exact A/B data unchanged;
rational MP4 PTS and centisecond GIF PTS match. Not a new lower-rate
cadence fix or broad privacy claim.

The physical signed stereo source was independently sliced into
[0,48000),[96000,144000),[168000,216000), separately encoded with
the existing limiter/AAC settings and decoded to signed PCM. Each
MP4 pair has 144,000 declared and 144,384 decoded samples/channel
including codec padding; 29 MP4 pairs total 4,176,000 declared and
4,187,136 decoded samples/channel/side, all signed words exact to
the separate reference. GIF is silent as before. No actual capture,
native device playback, native macOS packaging or whole-app performance
claim.

### 0.5.153 — canonical selected caption Update no-op

Concept reference only: [Kdenlive v25.04.3, commit
12a22024760d41ba233cdcb6f5b73aa20d859bed, subtitlemodel.cpp
lines 1583–1604](https://github.com/KDE/kdenlive/blob/12a22024760d41ba233cdcb6f5b73aa20d859bed/src/bin/model/subtitlemodel.cpp#L1583-L1604)
returns from editSubtitle on identical text before invalidation,
refresh and Undo. The file is SPDX GPL-3.0-only OR
LicenseRef-KDE-Accepted-GPL
([GPL-3.0-only license](https://github.com/KDE/kdenlive/blob/12a22024760d41ba233cdcb6f5b73aa20d859bed/LICENSES/GPL-3.0-only.txt)).
Stillframe's own implementation requires the complete selected
cue's source range and canonical text, three known own persisted
fields, and existing nondecreasing start order. No upstream code,
artifacts or dependencies are imported.

Selected Update previously committed even an identical cue, retiring
the editor's current Draft, pausing and seeking to cue start. The
autosave then issued an equal-project POST; the actual bridge did
not replace persisted project or preview. This was a UI transport/
availability problem, not deletion of the rendered preview. The
guard runs before commit/focusCaption and trims the local input;
real changes, including unsorted lists, legacy whitespace in stored
text or extra persisted fields, continue through the old replace/
sort path. Equal-start stable order and an intentional identical
Add are preserved. No change to renderer, Source/Draft dispatch,
mask fallback, caption timing math, ASR, history or API.

The new eight focused NSH .9 tests mock only the existing network
contract: the stable implementation fails three no-op preservation
tests while passing five intentional/legacy controls; the candidate
passes all eight. Real packaged NSH .9 Web/Linux on sandboxed
Chromium 151, synthetic numbered screen+camera and signed stereo
PCM, verifies trusted Update at 1280x780 and 1024x660. The baseline's
paused .350s Draft fell back to Source .200s; during a trimmed-text-
equivalent Update, the playing Draft fell back paused to Source
3.700s. The candidate retained .350s exactly and continued advancing
in the same ready Draft, without new media/seek/play commands from
Update. The subsequent deliberate QA pause is separate. Both sizes
go from 12 to 8 accepted POSTs for the same intended edits: two
duplicate project saves and two deliberate recovery previews on the
stable side disappear. Actual changed text+Out and Undo each use one
save on both versions. Original sources, existing output pins,
and same-project preview inode/mtime/rev remain intact through
no-ops. Real edit invalidates Draft as before.

Independent decoded oracle uses the physical source screen and
camera ids (300 each, 60 Hz PTS) and retained intervals
[0,1),[2,3),[3.5,5). Twelve matching Draft60/manual MP4 pairs
(2,520 frames/side, 4 unique encoded variants) are byte-identical,
with exact n/60 timing and expected source/camera ids. The four
additional baseline recovery previews match the original Draft.
All 1,080 lost-track masked marker/top/left slots per side have
sampled RGB0; the visible camera and caption are intentional
separate layers. Independently test the masked caption ROI for
bright text across source ticks [222,282) originally, [222,255)
after the edit, and the original interval after Undo (60→33→60).
The separately sliced physical 48 kHz s16le source (source WAV
equals MOV audio), single-stream limiter/AAC reference and decoded
signed s32le match every sample, including existing AAC padding:
2,016,000 declared and 2,027,520 decoded samples/channel/side.

No throughput, playback FPS, whole-app memory, perceptual
smoothness, actual recording, native packaging or macOS playback
claim. This scope concerns manual caption Update only.

### 0.5.154 — exact single-trim 30 Hz projected picture cadence

Concept only: FFmpeg n8.0 commit
`140fd653aed8cad774f991ba083e2d01e86420c7`,
[vf_fps.c lines 105–120 and 245–294](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/libavfilter/vf_fps.c#L245-L294).
The existing fps filter rounds timestamps into its output timebase
and chooses amongst available samples on that clock; default near
rounding makes exactly half-grid projected 60 Hz ticks sensitive to
integer-microsecond rounding. The file is LGPL-2.1-or-later
([license](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/COPYING.LGPLv2.1)).
Stillframe reuses its own existing 1/60 post-selection grid restoration.
No upstream code/resources executed or copied and no new dependency.

Previous admission used integer_cuts for effective multi-run edits.
The new single_grid admission is narrower than existing multi-run
behavior: Natural H.264 30fps only, previous plain-screen or paired
camera grid eligibility, nominal 60 Hz screen stream metadata
consistent with the existing projected_camera_clock guard, no
mask/zoom/subtitle/foreign asset or fast seek; if event metadata is
present both pointer controls must be explicitly off. Exactly one
original retained run, nonzero In, 1x, each source edge represented
exactly both as a Fraction(str(t))*30 integer and as AVTB integer
microseconds. No fuzzy alignment; no restoration for touching
Split objects merged to one effective run. Keep previous single
ingress selection, exclusive Out, output clock expression and
existing positive camera-origin visibility policy. Restore only
time base after that selection before fps=30. Do not change mask
coverage/selection or any previously admitted multi-run path.

Actual .153/.154 packaged Web/Linux NSH .9, sandboxed Chromium 151,
two physical numbered streams at 60 Hz and diagnostic signed
48 kHz stereo, trusted Source Go/In/Out/Trim, real Draft30/manual30,
Motion60/manual60 and Undo. Separate identical lost-track opaque
projects repeat the workflow, two viewports each. Every one of the
four projects per side has exactly 10 accepted POSTs (2 real
edit/Undo, 8 deliberate render/export) and source/old-export pins
intact. Initial/Undo exact same files within each side.
32 matching Web MP4 pairs: four intended positive 30fps trim files
change; 28 excluded/matching prior full/Undo/60 and opaque cases
byte-identical. 96 physical screen and camera IDs source PTS n/60,
1,488 output slots/side, exact rational output PTS. In each eligible
trim [0.2,1.2) CFR file, old 20/30 screen and camera IDs are one
source tick ahead, new all 30 exact [12,14,...,70]; moving-frame
step counts 6 x 1,17 x 2,6 x 3 become 29 x 2, not a measured
capture/player FPS or perceptual performance claim. In the
deliberate unchanged masked constraint, first masked-path Motion60/
manual60 frame is existing +1 (#13 instead of #12) and remaining
59 camera / 41 other visible source frames match the ideal clock.
Masked trim30 retains existing 15 visible source and20 camera
+1 IDs. Source marker and disjoint top/left opaque ROI are RGB0 in
all 180 measured Web slots/side; visible camera is intentional.
These existing picture differences are recorded explicitly, not
new regression, broad privacy guarantee or ideal masked cadence.

Actual direct differential 27 pairs /840 slots each side, ten
admitted 30fps pairs with new decoded IDs; 17 byte-identical
excluded controls. Six initial positive routes: screen CFR,
paired CFR (both old20/30 +1 each applicable track) and exact-
average VFR pair (old15/30 +1 per track), Draft/manual. Physical
VFR PTS verified, not metadata alone; the initial irregular phase
differs at 32/96 projected source ticks but even retained ticks
happen to coincide with CFR. A complementary adversarial phase
with actual even ticks affected differs from CFR in 20/30
retained projected IDs for each track, old10/30 wrong versus the
independent clock, new every intended ID exact in both routes.
Inactive-event screen-only two more corrected routes; active
pointer/click event controls stay byte-identical. Fractional
60000/1001 input, off-grid trim, 0.5x/2x, zero start, touching split,
disjoint prior grid, lost-mask, zoom, caption, Warm, camera off,
60, HEVC and GIF are unchanged controls. GIF silent. Nine direct
sampled opaque source markers/top/left slots RGB0. Four focused
regressions cover exact graph guard, physical CFR and both VFR
phases, inactive events, paired CFR and late VFR camera; retain
preexisting camera availability/nominal-rate guard.

Physical WAV equals screen MOV stereo PCM; independent raw source
slices [0,76800) and [9600,57600) encoded separately using existing
limiter/AAC and decoded signed words including AAC padding. Every
Web output exact to separate reference: 1,996,800 declared and
1,998,848 decoded samples/channel/side. Direct all A/B signed PCM
words exact, including independently reconstructed retained slices
for all eligible 1x outputs and relevant unchanged controls; other
excluded rates compare exact A/B current behavior, not a new
absolute resampling assertion. 1,272,000 declared and 1,276,928
decoded samples/channel/side across direct MP4. No latency, wall/
CPU, whole-app memory, native capture, device playback, macOS
signed packaging or mask tracker improvement claim.

## 0.5.155 — already-selected player mode while active

The explicit Source/Draft actions avoid calling the shared `mode()`
operation only in Web when the selected logical and effective modes
agree, the current video and URL exist, its load was confirmed, the app
is unpaused and no load error, busy/awaiting/pending preview, draft
failure or unavailable state applies. In particular the shell's draft-failure
epoch counter must be zero; after any nonzero epoch in the same shell app
instance, even after a successful retry, the old selector behavior remains.
Other selectors and internal
mode changes retain the old behavior. No renderer, source clock, capture
or mask changes. This does not promise that the browser is presenting a
frame at every instant of unpaused state.

Run the real synthetic mode-selection regression with the pinned NSH
0.9 Web renderer, Chromium sandbox, FFmpeg and Playwright:

```sh
python3 -B tests/check-mode-reselection.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/mode-qa
# Diagnostic comparison against an exact 0.5.154 checkout only:
python3 -B tests/check-mode-reselection.py --root /path/to/0.5.154 --expect-old-pause --chrome /path/to/chrome-headless-shell
```

The final fixture is 360 independently numbered 60Hz screen/camera
source frames, four retained runs with a deliberately long final opaque
lost-track span (238 edited 60Hz slots). Both 1280×780 and 1024×660 use
real trusted pointer/Enter actions; Enter's target is focused before the
trusted key. Six active reactivations per viewport assert clock advances
without pause, seek, reload, source/receipt/project mutation or extra
POST; no natural end is admitted. Real different-mode switches still
pause, paused selection is inert, a held actual media response tests
the unloaded case, and a held real preview POST tests Source selection
while returning from Motion60 to Draft30. Five deliberate preview/export
posts only per project; no implicit save. Keep source/old manual receipt
pins. The standalone retained-media gate compares actual decoded IDs,
rational PTS, signed independently sliced AAC/PCM, marker/top/left
opacity and exact encoded bytes. Draft30 retains its pre-existing
sampling phase rather than being changed by this UI correction. Do
not interpret these checks as native capture, perceptual smoothness,
steady FPS, or performance benchmarks.

Conceptual source: Kdenlive v25.08.3, commit
`0b26c25d690af2c2b1a4f520a8d8884b8754962d`,
[MonitorManager::activateMonitor](https://github.com/KDE/kdenlive/blob/0b26c25d690af2c2b1a4f520a8d8884b8754962d/src/monitor/monitormanager.cpp#L177-L181)
(file SPDX GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL). Its separate
monitor manager returns on a repeated active monitor before stopping
others. Stillframe has a single player with URL/profile transitions and
pending-render ownership, so the guard belongs only to its two UI
selectors with the conditions above. Concept only, no upstream code
copied or executed, no dependency added.

## 0.5.156 — valid RGB two-color backdrop preparation

The optimized path shares only the x/y fractions and three signed RGB
deltas in a valid three-channel gradient. It keeps the precise
`0.5 * (xFraction + yFraction)` interpolation, channel multiply/round
order, rounded-rectangle shadow factor, and full P6 bytes, with no
persistent cache. Positive canvas dimensions and RGB inputs admit the
new branch; the old generic helper (including non-gradient and malformed
legacy direct-helper behavior) remains intact.

Conceptual source: Skia commit
`ae7832b3cf975e1d6a7bad2935d12c80cab235cc`,
[gradient coordinate and colorizer stages](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/gpu/ganesh/gradients/README.md#L5-L17),
[linear gradient setup](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/shaders/gradients/SkLinearGradient.cpp#L30-L46),
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE).
Concept only: separating fixed interpolation terms from pixel evaluation.
No upstream code/resources copied, executed or dependencies changed;
Skia is not the Stillframe pixel/rounding specification.

Predeclared isolated Python CPU/time protocol: one warmed old/new PPM
generation and local write each call, six canvas geometry/gradient
cases (1920×1080,1080×1920,1440×1440, each no-shadow/shadow; content
round(width*.78)×round(height*.72), radius32, colors #19253D/#6357A9),
16 alternating AB/BA pairs and 8 interleaved AA same-old-code pairs
per case, compare entire PPM per pair outside timed intervals.
Controls: no-gradient 1920×1080, 1664×936 content, radius16, shadow
and 64-call flat batch. All selected cases required paired median CPU
ratio ≤.75, ≥14/16 lower, ≥15 ms median paired absolute CPU saving;
control ratio ≤1.10, AA CPU median in [.85,1.15]. The raw measurements
and outliers were retained. Report CPU per static asset, not full render:

| Canvas / shadow | paired CPU B/A | lower | paired saving ms | wall B/A | AA CPU B/A |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1920×1080 / off | .544 | 16/16 | 39.9 | .553 | .974 |
| 1920×1080 / on | .636 | 15/16 | 44.8 | .634 | .877 |
| 1080×1920 / off | .521 | 16/16 | 49.6 | .523 | .990 |
| 1080×1920 / on | .656 | 15/16 | 52.7 | .658 | 1.026 |
| 1440×1440 / off | .525 | 16/16 | 90.1 | .536 | 1.012 |
| 1440×1440 / on | .624 | 15/16 | 93.5 | .623 | 1.007 |
| solid-shadow control | 1.009 | 7/16 | −0.43 | 1.008 | .950 |
| flat64 control | 1.058 | 7/16 | −0.59 | .983 | 1.084 |

All six selected cases and controls meet the predeclared numeric gate;
three shadow pairs were slower, worst ratios 1.082/1.281/1.743. AA CPU
ratio range across selected fixtures .649–1.912; controls .782–1.028
and .566–1.480. The control CPU ranges were .833–1.580 and .513–1.420;
the cause of variation is not established. Control median absolute
savings are negative by the paired measure; no default-path speed or
no-regression guarantee. A PPM's longest side is capped at 384 pixels,
so this is not high-resolution per-frame rendering time. Separate
`tracemalloc` peaks increased 280397→291194 B (landscape no shadow)
and 512004→523809 B (square shadow), with 6 fresh Python process
RSS pairs each, 14464 KiB equal and 14592→14720 KiB, respectively.
Peak RSS includes interpreter, not system or app RAM.

Rerun `python3 -B Render/test_gradient_backdrop.py` for independent
scalar P6 header and exact RGB bytes. Existing
`python3 -B tests/check-backdrop-parity.py /path/to/0.5.155` compares
byte parity (its timing is not the above CPU/AA protocol). The real
synthetic editor tests gradient, shadow, custom color, aspect and undo:

```sh
python3 -B tests/check-gradient-backdrop-web.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/gradient-qa
```

Run the same script on the exact old source with `--root`, using
a different fresh work directory, and compare complete coded and
decoded frame/PTS/sample evidence and source/old exports. The fixture
uses synthetic numbered 60Hz screen/camera frames, audio signs, lost
Sensitive tracking, frame padding and six states per viewport, with
12 explicit edit/undo and 12 explicit render/export POSTs, no extra
implicit saves. Motion60 and H.264 60 fps exact media parity checked
in landscape, portrait and square canvas with gradient/shadow controls.
GIF direct controls are silent and retain the original 15fps centisecond
clock, 28 slots and 187cs per GIF. Sampled obscured interior source
ROIs have preexisting palette residual max RGB 2/5 (portrait/square),
zero screen marker IDs and one early covered GIF slot, exact old/new.
This does not imply exact RGB0 after GIF palette quantization.
Mask coverage is checked in two interior source regions; backdrop and
camera remain intentionally visible outside them. No native macOS,
capture, perceptual smoothness, whole-encode speed or whole-app memory
claim; keep tracker/capture debt separate.

## 0.5.157 — one Space action on the focused Web canvas

The generic focusable canvas has a press activation callback and is nested
under Stage, whose hardware keydown shortcut already toggles playback.
On pinned NSH .9 Web the same unmodified Space triggered both transitions
(physical Tab to canvas, Space down/up, play then pause in the exact old
Source and Motion60). Mount the framework's exact Space capture policy only
on that Web canvas when it is not a Zoom focus editor. Stage still handles
its existing keydown (including the existing no-repeat guard). This consumes
the redundant native-default activation rather than inferring keyboard
identity from a synthetic click, changing global keymap, or caching focus.
See NSH .9 commit `24aaed6cad66d4456cbaae5145694dd9c1aafae0`
[KeyCapture focus and modifiers](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/keyboard.rs#L125-L143)
and [exact capture tests](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/keyboard.rs#L225-L249),
[Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE).
Conceptually mpv v0.40.0 commit
`e48ac7ce08462f5e33af6ef9deeac6fa87eef01e`
[one Play/Pause shortcut](https://github.com/mpv-player/mpv/blob/e48ac7ce08462f5e33af6ef9deeac6fa87eef01e/etc/input.conf#L91-L94),
[GPLv2+ by default](https://github.com/mpv-player/mpv/blob/e48ac7ce08462f5e33af6ef9deeac6fa87eef01e/Copyright),
illustrates a single transport action; no upstream code/assets/deps imported.

Run the actual packaged Web regression against the exact same synthetic
source old/new (not a simulator of the DOM's default activation):

```sh
python3 -B tests/check-canvas-keyboard.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/canvas-qa
```

Use `--root /path/to/exact/0.5.156 --expect-old-duplicate` for the old
reference in a fresh working directory. Compare complete media/clock/audio
and pinned source/old receipts, and the unchanged modified-key controls plus plain Space
held across focus transfer (no second activation), not exact wall-clock times or number of rendered
browser display frames. The real test covers both widths, active and paused
transport, trusted Tab, key and pointer input, nonfocusable Zoom editor,
explicit zoom/pointer edits and Undo, Draft/MP4. It does not claim a broader
shortcut redesign, changing native activation, measured FPS, physical Mac
playback or any mask tracker improvement.

## 0.5.158 — Source motion-report picture inspection on Web

The existing source diagnostic reports packet times rounded to six decimal
places in seconds and interval lengths rounded to six decimal places in ms.
Only the current project with absent/empty mask list, including no Highlight,
is eligible on the loaded, current, healthy Web Source. An explicit fresh longest-interval
Go to passes the reported interval length alongside the original logical
coordinate. Only a finite, exact fractional-millisecond report start and
a finite measured interval of at least 2 ms admit a separate display hint.
Choose the following whole millisecond (1–999 microseconds after the
rounded start, more than the half-microsecond start-rounding error) only
strictly inside source duration. It also precedes the other end of that
measured interval allowing both reporting roundings. The existing seek
still owns the original logical value, pause and mode; only its Source
display dispatch can take that hint. Stale summary/key, invalid/short/aligned
reports, not-ready/errored/unavailable/native routes and ordinary transport
keep their previous dispatch. All project masks are excluded conservatively,
not merely overlapping masks: Source guides use logical time and must not
be moved onto a different physical packet by this hint. Raw Source guides
are not privacy redactions. No diagnostic arithmetic, generic seek-clock,
render, audio or mask policy change.

Conceptual upstream: GStreamer 1.26.0 commit
d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202
[seek flags separating accurate and key-unit seeking](https://github.com/GStreamer/gstreamer/blob/d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202/subprojects/gstreamer/gst/gstsegment.h#L54-L69),
[LGPL](https://github.com/GStreamer/gstreamer/blob/d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202/subprojects/gstreamer/COPYING)
(Library GPL license text). This motivates distinguishing timeline and
picture-selection policy, not importing that backend, code, assets or deps.

Run the real paired regression with official NSH .9, Chromium sandbox,
FFmpeg/ffprobe and Playwright, new synthetic data only:

    python3 -B tests/check-motion-source-jump.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/motion-jump

Use the same harness with --root /path/to/exact/0.5.157
--expect-old-predecessor for the old reference. Separate physical decoding
of numbered input pictures and exact rational timestamps should establish
the hold and longest interval. On the synthetic 60 Hz VFR fixture, the real
old result is 357 samples, 356 intervals, one long interval of 66.666667 ms
at 1.983333 s. The old paused/playing/fresh-Source clicks show ID118 at
1.983 s; the regression requires ID119 at 1.984 s, no additional seek, an
unchanged report and logical Split at 1.983333 s, followed by Undo. Ordinary
typed Go 1.983333 vs 1.984 and +1 s remain old controls. Four independently
source-clock fixtures at each viewport include an aligned start, existing
round-up and short (<2 ms) interval controls. Separately exclude the compound
masked project (lost mask far away), exact physical packet onset, onset +0.3 ms,
transition into lost tracking at packet start, already lost and Highlight;
compare actual seek, physical picture and Source guide/lost state. The
boundary/clock control projects are not edited. For both compound projects,
compare all real Motion60, Draft30 and
manual MP4 receipts byte-for-byte and verify the independently decoded
pictures/clock/signed PCM, sampled opaque fallback region and source/old
export pins. The actual assertions/logs and acceptance receipt specify the
observed scope and any existing media projection differences; do not infer
actual displayed FPS, native capture, universal seeking or masking privacy.

## 0.5.159 — one-color shadow backdrop row span

Only a true shadow, absent (None) gradient, exact three-channel RGB and
ordinary builtin positive geometry (content within canvas <=4096, finite
nonnegative radius <=4096, strictly positive computed blur) can admit a single contiguous dx<=0 run covering
at least half the raster columns and at least eight. The capped small raster
is unchanged. The existing horizontal dx expression and row dy expression
are unchanged. For any column dx<=0 in that run, if dy<=0 and r>=0,
max(dx,dy)-r<=0, so bounded shadow factor is exactly 1-.36. Otherwise
dy>0 and max(dx,dy)=dy, with no hypot branch. Evaluate that original factor
and RGB rounding once for the center, write the corresponding byte run;
the side pixels still evaluate the original hypot/max and color branches.
There is no persistent cache. Reject a computed zero blur, including positive
subnormal geometry whose multiplication underflows; the exact original
ZeroDivisionError and its partially written P6 header must be preserved.
Non-admitted geometry, legacy direct helpers,
gradient and no-shadow paths retain the old raster. The PGM/mask track,
FFmpeg graph, frame/audio/camera clocks and all other behavior remain intact.

Conceptual source: Skia commit
ae7832b3cf975e1d6a7bad2935d12c80cab235cc
[horizontal runs and constant-alpha spans](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/core/SkBlitter.h#L50-L55),
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE).
Horizontal equality is a concept only; use Stillframe's own RGB shadow
function rather than importing Skia code, alpha model, execution or deps.

Reproducible predeclared protocol tests/solid-shadow-protocol.json
(SHA256 0b43da365b800a871a5fd959a669d9b4ee2b14fa8709124e4f69dfb7f388930b):

    python3 -B tests/benchmark-solid-shadow.py --baseline /exact/0.5.158 --output /fresh/solid-shadow-bench.json

Six matched selected cases, one capped PPM generation including local write,
in the same warmed process; 16 alternating A/B and B/A and eight A/A
pairs per case. Exact complete asset hashes on every measured pair.
Predeclared CPU ratio <=.75, >=14/16 lower, paired median saving >=5 ms;
unchanged controls <=1.10; A/A median .8–1.25 and >=6/8 within .67–1.5.
All passed on the final corrected art source (not the superseded pilot).
CPU pair ratios and per-case paired median saving (ms):

| Selected | Median ratio | Lower | Paired CPU saving | A/A median |
|---|---:|---:|---:|---:|
| 1920x1080 default | .2487 | 16/16 | 25.718 | 1.0011 |
| 3840x2160 | .2529 | 16/16 | 26.118 | 1.0137 |
| portrait, landscape content | .2639 | 16/16 | 22.358 | 1.0258 |
| portrait, portrait content | .3341 | 16/16 | 22.024 | .9882 |
| square | .2579 | 16/16 | 44.625 | .9626 |
| 960x540 draft | .2307 | 16/16 | 26.484 | 1.0089 |

Selected paired CPU range overall .205–.370; wall medians of this
same small asset .2494/.2529/.2638/.3341/.2571/.2307. Control medians
1.0343/1.0072/.9634/1.0246/.9723 (no-shadow batched, gradient shadow,
gradient flat, narrow content, large radius); lower counts 7/7/9/6/11
of 16. Raw variations retained: no-shadow batch A/B .893–1.225,
A/A .675–2.004 (7/8 within predeclared AA band), narrow fallback
.912–1.145, large-radius fallback .729–1.130; no unchanged-route speed
or causal noise claim. The separate memory trace on landscape/portrait/square was
292976→282144, 287267→277393, 512794→490806 temporary bytes; fresh-Python
peak RSS 17448 KiB old/new in all 18 observed pairs (six each).
This is scoped interpreter-inclusive RSS and temporary allocation only.

The corrected direct A/B fixture set compared 210 cases, 199 full
byte-equal results and eleven same exception type/message and partial-file
bytes, including zero and positive subnormal blur. The initial pilot
was rejected: width=sw=20, height=sh=5e-324 and radius=0 underflows
blur to zero; old code raises ZeroDivisionError with a 12-byte P6 header
and the rejected prototype returned 132 bytes. The final positive-blur
guard preserves the old exception/header. Exact final benchmark retimed
with the same preregistration; prior pilot measurements remain superseded. The separate
scalar reference checks exact original math, admitted and fallback paths
including odd/fractional boundaries. Actual synthetic editor test:

    python3 -B tests/check-solid-shadow-web.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/solid-qa

Run the same test with --root pointing to exact .158 in a separate
directory. Compare the actual packaged sandbox Web sessions at both
viewport sizes, selected solid-shadow default/color/geometry and explicit
legacy narrow/gradient/no-shadow controls, Undo, real Motion60 and MP4.
Decode screen/camera numbered input/output pictures, rational timestamps
and signed audio against the physical source, compare complete encoded
media, source/project/previous manual receipts and sampled interior opaque
fallback. The actual acceptance record states observations, not native
Mac behavior, whole-render/preview latency, FPS, total application memory
or visual smoothness. No mask tracking change.


### Coordinate-only timeline lanes (0.5.160)

The generic Lane is a source-coordinate hit surface, not a keyboard
button. Stock NSH .9 Web inferred a focusable button from onPress;
the old real keyboard activation of each background used x=0 and
therefore sought the first frame, selecting the first retained range
for Video or leaving Draft for Source for Zoom/Mask. The four Web
track backgrounds are now named groups, not Tab stops, and ignore
zero-click-count presses. Their children are passive paints/text;
Go, Source playhead, In/Out, Prev/Next cut and the named inspector
First/Next/Previous actions remain the keyboard routes. Real mouse
and touchscreen hit-testing, overlap ordering, cut inclusion, raw
Source guide semantics and native props/routes are preserved.

```sh
python3 -B tests/check-lane-keyboard.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/lane
# Diagnostic baseline only:
python3 -B tests/check-lane-keyboard.py --root /path/to/0.5.159 --expect-old --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/lane-old
```

The actual fixture includes mouse, trusted keyboard and touchscreen
controls at 1280×780 and 1024×660, two zoom and caption entries entirely in
discarded gaps, and an opaque lost-source interval with a webcam. It
observes the actual DOM/AX roles, complete forward/reverse Tab traversal,
retained and empty lane hit positions, named keyboard navigation, and
a deliberate keyboard Split/Undo. The old trusted Enter/Space
actions and the new group's untrusted DOM click() negative diagnostic
are reported separately; the latter is not an assertion that assistive
technology activated the guard. The genuine keyboard test of the fix is
Tab/Shift+Tab skipping the coordinate backgrounds and preserving the
named controls. Physical paused frame IDs and independent output PCM,
PTS, source/receipt pins and mask coverage are checked separately.
The native test is a headless fixture only. No playback smoothness,
native/VoiceOver, renderer performance or actual capture claim.

Concept: NSH .9 v0.9.0 commit
24aaed6cad66d4456cbaae5145694dd9c1aafae0,
[PressEvent naming contract](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/docs/dev/api-naming.md#L356)
and [Apache-2.0 license](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE).
It distinguishes pointer location from positionless activation;
Stillframe changes only its coordinate surface semantics, not the
upstream host. No upstream code copied/executed for research, no new
dependency or contact.


### 0.5.161 — masked multiple exact 1× projected 60 Hz cut edges

The existing source selector first samples picture PTS on a 60 Hz grid
then uses AVTB. In a masked edit the old comparison used `t` and
`T`: e.g. AVTB PTS 800000 is represented as
0.79999999999999993 s, not the user's 0.8, and PTS 1600000 as
1.5999999999999999. For [0,.8),[1.6,2.4),[3,5.5), actual
FFmpeg selection admitted excluded PTS800000 and omitted retained
PTS1600000; source-only integer reference selected exactly 246 ticks.

Admission requires masks, 60 fps output, >1 original retained cut,
all rates exactly 1, no input-side seek, and every original start/end
as Fraction(str(edge)) ×60 **and** ×1,000,000 integral. Aligned
edges use their actual start, then the existing integer AVTB
selection and matching clip-clock comparisons. Keep original mask
source clock and its source/output opaque fallback; after composing
a tracked source normalize the branch's timebase explicitly to AVTB
before comparing PTS. No mask placement, tracking, loss inference,
audio/spans or encoder changes. Existing unmasked, singleton,
other-fps, fractional/non-microsecond cuts and rate-change paths
retain their old graphs, including fractional In covering-picture policy.
The projection is after the existing fps=60 step, not a claim of physical
CFR or that VFR/late holds begin at every retained tick. No new universal
privacy guarantee; Cut is not redaction and original video is unchanged.

Run:
```sh
python3 -B Render/test_masked_cut_grid.py
python3 -B Render/test_draft_grid.py
python3 -B tests/check-masked-cut-web.py --chrome /path/to/chrome-headless-shell
# For the exact old 0.5.160 only, diagnostic:
python3 -B tests/check-masked-cut-web.py --root /path/to/0.5.160 --expect-old-cut --chrome /path/to/chrome-headless-shell
```
The previous structural first-static-mask test deliberately uses an off-grid
Out 1.250001 to verify the preserved old path; the existing physical
exact-cuts case is unchanged, and new tests assert integer branch
admission/negative guards and actual retained screen & camera IDs on
CFR, odd/short source ranges, moving/lost masks and irregular/late camera.
Real packaged Web/Linux: same numbered six-second sources with masks;
both widths, muted/unmuted Draft60 and manual60 show 47→96→97
instead of 47→48→97. Draft30 byte-identical (55 inherited ideal-grid
differences on this fixture, retained camera IDs); do not interpret that
as universal 30 Hz cadence correctness. All rational output PTS and signed
physical-source PCM oracle, source/project and prior manual receipts match.
Actual encoded H.264 may change neighboring pixels through inter-frame
prediction; a separate lossless diagnostic at 320×180 using the same
composed filters verifies exactly 13 changed slots of 1,797 admitted-case
slots in 9 direct paired cases, with all unaffected YUV frames identical.
All 9 excluded direct pairs have exactly equal encoded bytes. Four additional
paired 320×180 direct Motion60/manual60 controls place a full-screen solid
or lost-Sensitive mask exactly at the newly admitted In 1.6 s. All 192
protected slots per side have top/left marker strip RGB max0; the webcam
ID at the seam is corrected 48→96. Lossless composed screen outside the
webcam with a guard is exactly opaque (RGB0). Old H.264 Draft broader
region max2, new measured max0 in these four cases; do not confuse codec
residue, sampled coverage and a general privacy guarantee. No native
capture, tracker, broad cut confidentiality, FPS or latency claim.

Concept only: installed FFmpeg 7.1.6; the official
[n7.1.6 select source](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/f_select.c)
distinguishes PTS and seconds, and
[setpts](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/setpts.c)
evaluates the frame's clock. Source licensing
[LGPL-2.1](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Stillframe applies its own existing integer-cut logic to this narrowly
admitted class; no upstream code copied/run for research or dependencies added.

## Exact Auto from clicks no-op Draft ownership (0.5.162)

The explicit Auto action is still a POST and still intentionally pauses and
clears selectedZoom. The bridge's existing deep equality already avoids an
unchanged persist, but the UI previously used forced replacement and
cleared a valid preview URL. Preserve only a currently confirmed **profiled
Web Draft** on an identical authoritative response and identical current
saved project after persist: exact editor/model/state references, epoch,
owner/slot/source/draft URLs, profile/attempt and revision, online/clean/no
render. Compare full JSON (including unknown fields; order differences fail
closed), not just zooms. Never retain based on an unmatched response. Other
paths, including ordinary unprofiled Draft30 and native, use the old
replacement. The existing operation status clears the prior UI receipt
message; the earlier manual export file remains untouched. This is not a
claim of immunity to arbitrary external changes after the returned
snapshot. No server/render/audio/mask tracker policy change.

```sh
# Real paired synthetic .161 and current, official NSH .9
python3 -B tests/check-autozoom-noop-web.py --root /path/to/0.5.161 --expect-old-auto --chrome /path/to/chrome-headless-shell --work /fresh/auto-old
python3 -B tests/check-autozoom-noop-web.py --chrome /path/to/chrome-headless-shell --work /fresh/auto-new
```

The actual 1280×780 and 1024×660 fixture uses a click in a removed
interval; Auto recomputes an unchanged empty zoom list. At .805 s output,
old switches from Motion60 #96 screen/camera to Source #96 with no camera
composite; candidate retains Motion60. The proof also tests a masked range,
playing then intentional Pause, actual missing-event failure, a held
authenticated unchanged response while explicitly choosing Source,
profiled Draft30 after Motion60, ordinary legacy Draft30 unchanged old
behavior, legitimate manual zoom → Auto removes it → Undo restores it.
Check actual signed PCM, exact rational PTS, source/old saved file pins,
sampled opaque source ROI, and equal encoded output for the same intended
render. Do not infer native, arbitrary external-writer freshness, or
performance from these controls.

Concept only: [NSH v0.9 pinned Video contract](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/website/docs/web-view-and-video.md#L569-L590)
([Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE)).
Separate the `src` from the paused/seek transport; keep existing SDK
implementation and application renderer; no copied or run upstream
research code, new dependency, or upstream contact.


## Exact mixed 1×/4× projected 60 fps clock (0.5.163)

When a 60 Hz projected screen sample is mapped through a 4× run,
its exact edit timestamp is on a 240 Hz lattice. Microsecond
rounding can turn a sample at the half-output-tick threshold into
the preceding side of that threshold, changing which source
picture is picked by the final FPS filter. Restore a 1/240 s
time base **after** the existing source projection, integer
selection and edit clock, before final fps=60. Do not alter those
selection/clock expressions, final rational PTS, duration, audio
graph, source files or render settings. The previous 1/120
restoration and its eligibility stay unchanged.

The new guard uses the existing sequential Natural H.264 60 fps
screen guard and a strictly screen-only asset set (no event
metadata even when inactive). Exact rates are the set {1,4}
with both present. Every original source boundary must be
integer both on the 60 Hz projected grid and on the integer
microsecond clock; exact Fraction reconstruction must match
each accumulated offset and every output run must contain whole
60 Hz output ticks. The 24-hour retained source-end limit bounds
microsecond and floating arithmetic far below half of a 240 Hz
tick. Do not approximate fractional boundaries. Do not admit
single/all-4×, mixed fractional rates, other codecs/fps, active
or inactive events, camera, masks, zoom, captions, other assets,
or input seeks. Existing metadata admission is nominal 60 Hz
upright H.264 zero-origin MOV/MP4, not evidence of CFR. The 60 Hz
projection occurs on actual input PTS as before, including VFR
holds/skips; this restores projected sample timing only.

Run `python3 -B Render/test_speed_grid.py` for exact guard and
actual CFR/irregular-source projected ID checks. Use the synthetic
actual Web/Linux comparison with real Range In/Out 1.2–2.4 then
4×, Motion60, manual MP4 and Undo, independent source-PTS and
signed retained PCM+tempo/AAC oracles; no audio DSP change.
Compare exact same-setting renders/Undo, actual disjoint runs,
VFR with real average60 and irregular intervals, every exclusion
and source/output pins. Preserve opacity controls on excluded
mask paths; this feature is not a mask or tracker repair.

Conceptual source: FFmpeg n7.1.6
[fps PTS rescale and output selection](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_fps.c#L225-L291)
([LGPL-2.1 or later](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1)).
No source snippets, assets, upstream execution, or new dependencies
were imported. No general CFR, physical VFR alignment, native
capture, render latency or app-performance claim.


### 0.5.164: Bounded short retained 1.5× audio context

A real 20 ms retained diagnostic event (960 input samples at
48 kHz) edited to 1.5× returned zero samples from atempo on
the tested FFmpeg 7.1.6 host; the existing output pad then
made all 640 edited samples silent. Preserve the selected
source samples and never read discarded neighbors. Admit only
rate 1.5, positive rounded retained count ≤960 and positive
rounded edited count ≤640, up to eight genuinely short
effective runs after existing touching equal-rate coalescing.
Append 3,200 zero samples after the original atrim and clock
reset, before the existing atempo; keep the final apad,
sample-count trim and timestamp reset. The old 4× and .5×
contexts/eligibility remain unchanged. The 961–1000 sample
boundary, longer runs, other rates and >8 short runs retain the
old path; no claim to correct every short fragment. All existing
downstream mic cleanup, mixing, normalize and limiter behavior,
source paths, video PTS, mask policy and encoder stay unchanged.

Run Render/test_short_mid_audio.py with the existing short
fast/slow controls. Independent signed PCM source-slice
references verify a retained event and true silence,
both channels/track labels, discarded-neighbor exclusion,
exact pre/post source samples and the 960/640 bounds, touching
cuts and cap8. Actual Web test selects 1.20–1.22 s, applies
1.5×, renders Motion Draft60 and manual60, Undo; compare signed
PCM and unchanged decoded video IDs/PTS against the baseline.
Keep longer and true-silent/excluded-neighbor controls. This is
not a waveform quality, perceptual sync, native, capture or
performance guarantee.

Conceptual upstream: FFmpeg n7.1.6 [af_atempo.c fragment window](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/af_atempo.c#L267-L277)
and [output flush](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/af_atempo.c#L898-L971),
[LGPL-2.1 or later](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Only the application-owned post-trim zero context changes.
No upstream code/resources copied or run separately, no new
product dependency and no upstream contact.

### Split continuity: separate exact graph output from lossy delivery (29/12)

The original `tests/check-split-audio-continuity.py` compared decoded H.264
picture checksums bit-for-bit. The exact historical failing .165 output
(`6ee6d2af084582e350f787092c334718fb07e564036c785530ea94fd056947c9`)
was subsequently reproduced on unchanged .164 with the same synthetic input,
graph, and normalized encoder arguments: 11 decoded frames, 69 YUV values
differing by 1, with unchanged packet timing and signed decoded PCM. Separate
fixed raw-input encodes also varied at four threads. This does not establish
an internal x264 race or a guarantee for one thread. Production encoding is
unchanged. The original strict check remains available using
`--legacy-exact-lossy` (and the original `--diagnose` behavior remains);
the new gate prints every legacy hash match/difference instead of hiding
the historical red. `--baseline PATH` still selects the comparison source.

The default test runs both the original unmarked fixture and a redundant
physical picture-ID fixture through all inherited split, rate, gap, small-gap
and normalized cases. It keeps actual uninstrumented H.264/AAC output; a
separate observed graph replay catches exact raw YUV/PTS/float PCM equality.
It checks actual/instrumented and cross-pair packet clocks and durations,
exact decoded AAC PCM/count and priming/end metadata, source-file pins before
and after every actual/replay, independent source marker IDs and fixture frame/sample
counts, and separate signed-source constant-rate reconstruction. The bounded
synthetic lossy output criteria are minimum full and luma PSNR 36 dB, frame
MAE <= 2.5, code delta <= 64 and each plane's 16x16 block MAE <= 10, compared
with the corresponding raw picture. They were fixed before validation from
prior same-input diagnostic evidence. Eight negative controls exercise
wrong cut, mic gain, one picture ID, a single raw word, localized picture
corruption (extreme local contrast injection only; thresholds unchanged), a
single raw PCM word, and video/audio timestamp-only remuxes. The one raw
pixel mutation must still pass lossy quality and marker checks but fail exact raw equality.
These are not a universal quality or privacy contract, nor mathematically
stricter than final decoded exactness for every possible post-encoder bit.
The fixture's legacy 2x projected cadence and AAC duration rounding are
explicitly preserved, not fixed. No production or Mac capture change.

Conceptual source: FFmpeg n7.1.6
[framehash and framemd5 formats](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/doc/muxers.texi),
[license notes](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/LICENSE.md)
(LGPL-2.1+ default, optional GPL-2+ build). No upstream code copied/run,
dependencies added or upstream contact.

On the deliberately wrong-cut negative alone, compare sorted rational
presentation (PTS, duration), stream start/end and picture count, and
require the wrong physical IDs and raw picture bytes to fail. The old
negative precondition was reproduced with 67 differently ordered coded
packet clock triples yet all 112 presentation slots/durations exactly
equal. The full ordered packet clock and side-data equality remain
mandatory for all positive pairs, actual/instrumented comparisons, audio,
and the timestamp-only remux negatives. Default synthetic QA retains its
temporary evidence and probe metadata on failure/cancellation, removing it
only on success. Conceptual distinction: FFmpeg n7.1.6
[AVPacket PTS/DTS fields](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavcodec/packet.h)
(LGPL-2.1+); no upstream code import or execution.


### 0.5.165: Exact emitted-offset exception for mixed 1×/2×

The existing strict 1/120 s guard rejects any accumulated offset whose
raw decimal representation differs from the rational elapsed edit.
For real cuts [0,1.2) 1×, [1.8,3) 2×, [3.6,4.8) 1×, the third
Cut.offset is 1.7999999999999998 but the unchanged fmt emits 1.8.
On the exact stable renderer a private replay of its original graph and
encoder is byte-identical. Inserting only the existing 1/120 time base
after its original selection and setpts, before final fps=60, corrects
26/180 projected CFR pictures and 14/180 projected pictures on the
tested irregular exact-average-60 VFR source. PTS and signed stereo
PCM are identical. The VFR oracle rounds decoded physical PTS to the
existing 60 Hz projection, not a source-CFR claim.

Keep exact_speed_cuts and the existing 1/240 s guard unchanged. A
separate screen-only flag uses the existing Natural H.264 nominal-60,
zero-origin, sequential Draft/manual admission and strictly excludes
even inactive event assets. Apply the exception only to the rate set
{1,2} within 24 hours of source time, with exact 60 Hz/integer-AVTB
source edges and whole 60 Hz edited lengths. Require the original
Cut.stop recurrence and exact rational equality of every unchanged
formatted start, end, accumulated offset and stop. No epsilon,
rounding correction to a project value, new timestamp expression or
source scan. The prior strict guard continues to apply as before.
Caption, mask, camera, separate mic, zoom, foreign codec/rate/seek and
other excluded paths keep the exact prior behavior. In particular the
observed captioned decimal edit remains outside this fix.

Run Render/test_emitted_speed_grid.py and the previous test_speed_grid.
Keep forged offsets (including ones which stringify to the same value
but differ from the actual recurrence), fractional edges, short
non-whole output slices, and other-rate controls. Compare baseline and
candidate actual independent rational source ID/PTS/PCM and byte-exact
unaffected controls, including a binary-friendly already admitted edit,
nonaligned edges and caption/event/camera/mask controls. Real Web
Editor selection [1.8,3) → 2×, Motion60 and manual60 output, seam Go
1.205, and Undo preserve source/old durable outputs. No native,
perceptual FPS/quality, capture, privacy or performance claim.

Conceptual upstream: FFmpeg n7.1.6
[fps timestamp rescaling and selection](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_fps.c#L249-L291)
([LGPL-2.1 or later](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1)).
Retain installed nearest-rounding semantics, restore only an exactly
demonstrated emitted clock. No upstream code/resources copied or
executed separately, no new product dependency or upstream contact.

The original candidate was held when the unchanged historical exact-lossy
split gate differed on an excluded route. The later separate .164 test-only
change (PR #138) preserved the legacy diagnostic and added strict raw,
clock, physical marker and audio comparisons with independent negative
controls. This .165 rebase retains that test architecture and all three
split test/helper files byte-for-byte; neither production encoder settings
nor the accepted test predicates change. The historical failure remains
recorded above. Fresh matched .164/#138 and original held-source actual
controls on synthetic media reproduced 26→0 projected CFR and 14→0
projected VFR mismatches per 180-picture preview/manual output, with exact
signed stereo PCM and presentation timestamps. Fifteen excluded or previously
admitted direct controls retained exact graphs, media bytes and audio.
Actual Web/Linux at both viewport sizes reproduced 104→0 mismatches across
four edited Draft60/manual60 files, 4,896 decoded pictures across 24 files;
the eight initial/Undo matched pairs retained complete encoded bytes.
These observations do not fix the excluded captioned cadence case or
establish native capture, perceptual smoothness, privacy or performance.


### 0.5.166: Plain captioned exact 1×/2× projected picture lattice

Keep all historical 0.5.165 guards intact. A separate captioned flag admits
only validated nonempty captions with the old sequential Natural H.264
60 fps manual/Draft metadata conditions and strictly screen-only assets
(no inactive event asset, masks, zooms, camera, separate or omitted mic/
camera, foreign clock or codec). In Graph.compose also require the already
validated padding/radius/border to be zero, source/output aspect exact
in integer cross-products, and the computed source layer to fill the
output width/height. No framed canvas, outline or rounded composition.
Only this new flag uses the geometry check. In Graph.video require no
input seek, the original integer cut selection and existing
exact_emitted_speed_cuts (original recurrence, exact 60 Hz and integer
AVTB source edges, whole edited ticks, exact emitted rational strings,
rate set {1,2}, at most 24 hours). Insert only existing settb=1/120 after
the unchanged select/setpts and before final fps=60. The old strict/
emitted/1/240 and all other branches are unchanged.

Captions are applied downstream of the zero-origin CFR picture grid.
Actual .165 packed Web/Linux at both widths on the same marked CFR
and irregular nominal-60 VFR source gave 160 projected ID mismatches
only in eight edited caption-on files (26 or 14 per 180); the caption-off
and initial/Undo controls have none. All half-open cue visibility, PTS
and signed physical-source-slice PCM were correct. Private actual 320×180
graph replays kept original graph/encoder whole bytes, then corrected
26→0 or 14→0 with a single lattice insertion. A separate binary-friendly
strict-aligned 195-frame case corrected 30→0. Its GAP ONLY cue is
legitimately in a different retained interval; do not generalize omission.
Actual ASS text/fragment order and complete pre-encoder bottom Y/U/V
caption ROI are exact (5,011,200 values each decimal case and 5,428,800
strict); actual encoded glyph visibility and width, PTS and signed PCM
are exact. Lossy H.264 bottom ROI pixels may differ (observed maxima
up to 32 code values on this synthetic Draft): do not claim encoded
pixel identity or change codec settings to force it. Source admission
and audio, standalone SRT and caption clock remain unchanged.

Run Render/test_captioned_speed_grid.py, previous exact speed grids,
Render/test_caption_clock.py, the restored #140 seven-argument
tests/check-caption-index.py against a current baseline, and actual
dense caption render parity. Compare same-source CFR/VFR with
captions on/off, both widths actual 1.8–3s→2×, Motion60/manual60,
Undo/source/prior export pins, independent physical PTS/ID/cue and
signed PCM, and excluded graphs/media including pad, radius, border,
mismatched aspect, event/mask/camera/mic/zoom, other speed/output rates,
nonaligned source edges, foreign codec. No native or physical VFR
cadence, perception, privacy or performance claim.

Conceptual upstream FFmpeg n7.1.6 annotated tag
[commit bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee](https://github.com/FFmpeg/FFmpeg/commit/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee),
[vf_subtitles.c input PTS/time base for libass](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_subtitles.c#L200-L202),
[LGPL-2.1+](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Only compare clock semantics, no upstream code/resources copied/run,
new dependency or upstream contact.


## 0.5.167 — exact Shift+Space on the already focused ordinary Web canvas

The .157 fix consumed plain Space only. Existing Stage handling also
accepts Shift with Space, ignores a repeat, and rejects Alt, control or
platform modifiers. On the exact .166 NSH .9 Web app, a trusted
Shift+Space down/up with focus on the ordinary canvas produced
play→pause or pause→play instead of one transition. Both widths gave
the same result in Source, Motion60, Draft30 (24 short/held targets),
plus six targeted held Shift+Space strokes whose focus moved
to Stage. Only extend the already conditional canvas capture list by
the exact `shift+space` stroke. Do not change global/Stage key handlers,
other modifier combinations, toolbar or native input behavior. Zoom's
editing canvas remains nonfocusable. Focus-transfer evidence is limited
to the tested trusted gesture, not general stale-event immunity.

NSH official v0.9.0 commit `24aaed6cad66d4456cbaae5145694dd9c1aafae0`
[KeyCapture focus/exact modifiers](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/keyboard.rs#L125-L143),
[canonical modifier/key syntax](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/keymap.rs#L416-L425),
[Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE).
Reuse the framework's existing application capture rule concept, no
upstream code/assets/dependencies imported or executed.

```sh
python3 -B tests/check-canvas-shift-keyboard.py --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/shift
python3 -B tests/check-canvas-shift-keyboard.py --root /path/to/0.5.166 --expect-old-shift-duplicate --chrome /path/to/chrome-headless-shell --work /fresh/synthetic/shift-old
```

The old command intentionally diagnoses the duplicate, not successful
production transport. New separate regression leaves the .157
`check-canvas-keyboard.py` and its old plain-space diagnostic untouched.
Keep separate actual keyboard targets (Stage, ordinary canvas, toolbar,
Ctrl/Alt, Enter, pointer, input text and Zoom canvas) and trusted modifier
key state, repeat flags, focus traversal, real media transitions, same
current node/revision and no stray seek, reload, write or render. Explicit
Zoom + Undo restores the exact semantic project; actual manual exports
and original source stay pinned. Compare 10 actual MP4 across both
widths (1620 retained picture slots, 30/60 fps rational clocks and exact
signed PCM against independently retained source samples) and the
unchanged .157 compound camera/mask gate. No native/capture/FPS,
latency/performance, all keyboard combinations or privacy claim.


## Label the active typed Go clock (0.5.168)

The field-local context is Source time while the raw player is selected,
and Edited time for either actual Draft profile. Use the existing
`rendered()` predicate, as `jump()` does; do not infer it from pending
render/profile metadata. Keep the text visible when the field contains
a pending value, and do not duplicate it in the accessibility tree; the
input name itself is Go to source time / Go to edited time. Do not
remount the Input, change the format placeholder, change to
a different clock, modify warnings/status, or create another focus
target. Retain the current 104 px field footprint and 47 px toolbar,
including the existing warning's compact layout. The raw timeline Seek
and Range are still source time.

Use `python3 -B tests/check-timecode-context.py --chrome /path/to/chrome-headless-shell`
on real official NSH .9 Web/Linux (1280×780 and 1024×660). The old
`--expect-old-context` mode documents the prior generic name, not a
seek defect. The exact 4 s CFR60 synthetic edit keeps [0,1) and [2,4):
Source 1.5 → physical marker 90, Draft 30/60 1.5 → marker 150;
Source 3.5 → marker 210, Draft 3.5 rejected. Ten valid seeks and eight
invalid submissions across the two viewports, input instance, trusted
typing/click/Enter, prior manual file/receipt, renderer outputs, status,
clock and actual AX name/description retained; valid input causes one
completed seek, invalid zero. NSH .9 Web Input defaults to blurAndSubmit
on Enter (the first private baseline's contrary focus assertion was
retained as a setup error; the one corrected baseline captured the
actual default). Compare exact old/new full media and independently
decoded rational IDs/PTS and signed audio for the same settings. No
AT/native/capture or measured latency/performance claim.


## Protect unapplied cue text on user navigation (0.5.169)

This is a new navigation safeguard, not a regression of the original
0.5.45 behavior. Before changing selected cue via the caption lane,
Previous, Next, First or New, ask only if the existing focus operation
would replace an unapplied trim-different draft (including a selected
cue deliberately cleared). Use Stay / Discard and switch; do not pause,
seek, move Range, change selection, save, import, or replace text before
consent. Same cue and New to empty lane still seek and preserve input;
clean or whitespace-equivalent text navigates without asking. Keep
internal post-Add/Update/Delete focus behavior separate. Do not include
range-only changes in this new dirty test.

Use the existing editor modal ownership so a second navigation or
history operation cannot consume the answer. A real Web Control+O in
the first private candidate invoked the Projects GET and created a
second leave dialog while the cue dialog remained open; this raw
initial candidate is retained. Acquire a shell token only for this
cue-navigation prompt, before showing it, so the existing Projects
action does not start work while it is active. Release only that token
on completion or unmount. After dismissal the ordinary Projects
shortcut/leave confirmation still works. Its normal work() may clear
the visible path receipt, but Stay preserves the pending text/range
and the earlier durable output itself. No change to other shortcuts,
New recording, Quit or the old history modal. A dirty navigation during
an unresolved SRT import or picker invalidates that exact competing
ticket rather than opening another prompt or clearing text; preserve
the existing after-dispatch reconciliation. Invalidate a navigation
answer across project/target identity, selected cue/text/range/tab,
SRT buffer, media instance/URL/profile/error/readiness or job changes and unmount, even if state
later returns to the same value; natural playing-clock progress is
not itself a change of owner. Do not modify the renderer, clock, mask,
save, history, project-switch or intentional delete contract. The delayed
headless fixture exercises changed and restored mode/profile on the same
URL; its Video host has no injectable same-URL error/reload event. Keep
the instance/error/readiness checks in code and the existing real Web
Reload regression separate; do not claim an actual reload inside the modal.

Run `python3 -B tests/check-caption-navigation-web.py --chrome /path/to/chromium`
with official NSH .9 Web/Linux. The old `--expect-old-loss` diagnostic
records the previous explicit different-cue behavior. The two exact
synthetic viewports cover eight dirty navigation targets and five
clean/preserved controls each, explicit Update/Delete and Undo,
source / Motion60, prior file and model pins. Independently compare
eight actual MP4 files per side, 1,440 original physical IDs/rational
PTS, 75 visible caption frames per file and signed PCM. The first
private baseline's disappearing New DOM-click assertion remains raw;
the verified NSH onPress pointerup activates even when the button
unmounts before a DOM click. No native, latency or generalized
subtitle rendering claim.


### 0.5.170 — Selected source-range Speed context

The existing buildRangeSelection result still owns the button states
and the effect of the speed action. The new descriptive group only
uses hasMedia and the exact rate (no media before null/mixed, then
preset or valid custom). A zero-width range can have a numeric rate
without retained media. The group occupies the original Speed-row flex
spacer, is not a tab stop or live region, and its visible child is hidden
from accessibility to avoid duplicate names. For a valid long custom
decimal, “Custom speed” is intentionally bounded visually and the full
original numeric value, not a rounded preset, remains in the accessible
group name. Busy is not evidence of a gap. No new custom rate entry,
timeline math, export, media ownership, or history behavior.

Use tests/check-range-speed-context.py --chrome <pinned-chromium> with
the packaged NSH 0.9 Web runtime on actual 1280×780 and 1000×660.
--root <exact-0.5.169> --expect-old-ambiguity is a distinct historical
diagnostic: existing actions are correct but there is no contextual
range label. The synthetic preset project uses half-open intervals
[0,.5), [.75,1), [2,3) at 2×, [3,4) at 1×; same-rate selection across
a cut, exact gap boundaries, interior gaps, touching mixed rates,
Source/Motion60 selection, keyboard same-rate and actual apply/Undo
are tested. A second validated project checks 1.25, .125 and a long
finite decimal in Source only; it does not validate custom-rate output.
Paired deliberate Motion60 and manual 60 fps MP4 before/apply/Undo,
geometry and existing selected/disabled/focus behavior are compared;
the independent fixture oracle checks physical IDs/rational PTS and
signed WAV source-sample references. Keep the existing range update
and keyboard/timeline checks. No hosted-CI, macOS AT/native capture,
generic motion-quality, privacy or performance claim.


### 0.5.171 — Persistent editor GIF action context

The existing idle footer says GIF: 15 fps · silent, but the saved-file
receipt, busy state or error replaces that hint. Keep that footer and
label the existing action GIF · 15 fps · silent, with the explicit
accessible name Export GIF at 15 fps without audio. Keep its action ID,
disabled expression, handler, keyboard/focus and the adjacent primary
MP4 usable. This does not change outputSize: the editor selects GIF15,
omits MP4 codec/quality, uses the existing aspect/resolution behavior
and non-source cap. The bridge/CLI support other explicit GIF rates.

Run tests/check-gif-action-context.py --chrome <pinned-chromium> on
packaged NSH 0.9 Web/Linux at 1280×780 and 1000×660; the historical
--root <exact-0.5.170> --expect-old-generic diagnostic intentionally
shows the old generic action and the disappearing idle hint after a
receipt. The actual synthetic source-aspect project has retained
[0,1), [2,4) and 60 Hz numbered pictures and signed stereo PCM. Compare
before/after receipt and MP4 preferences (60 H.264 Balanced/30 HEVC
High), actual two GIF requests at 15 fps without MP4 codec/quality,
both primary MP4 outputs, physical IDs, timestamps and PCM. Retain
the exact existing lower-rate sampling residual: prior ideal-floor
comparison RED for GIF15, separate read-only saved-file diagnostic
shows each GIF 24 +1 / 21 +2, each HEVC30 52 exact / 38 +1 relative to
the ideal floor; all strictly monotone inside the corresponding
retained run/window, no discarded-run frame. Keep full actual and ideal
arrays, require old/new encoded bytes, physical arrays and differences
equal; do not turn the ideal mismatch into a renderer correction or a
generic cadence guarantee. GIF packet centisecond PTS and exact
single-cycle 3s holds/no audio, 60 fps physical IDs exact, signed MP4
PCM from independently checked source sample slices. See prior
0.5.145 loop clock and 0.5.152 sampling observations. Official FFmpeg
n7.1.6 commit bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee vf_fps.c
(https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L104-L113 and
https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L245-L305,
LGPL-2.1-or-later) is conceptual reference for nearest timestamp
rounding and rescaled frame selection; the cause here is not
independently established. No renderer code/dependency added, no
native/AT/physical smoothness, repeat flag or performance claim.


### 0.5.172 — Exact projected 60 Hz edit lattice for narrow manual HEVC30

The previously separate .171 label release preserved the old physical
sampling residual. For a recreated exact historical source and all ten
historical encoded output hashes, a per-slot floating AVTB model explains
the observed 38/90 adjacent projected picture choices on each 30 fps
HEVC output. Source pictures have already been projected onto 60 Hz;
the integer source admission and emitted edit expression are unchanged.
The new separate manual-only screen HEVC30 Balanced/High flag (not Draft) restores 1/60 after
that expression and before the unchanged final fps=30 filter. This
does not broaden the prior H.264 preview/manual, single trim, camera,
caption or speed lattice. Original runs must be genuinely gapped and
1×, every source edge exactly on 30 Hz and AVTB, with the original
accumulated float recurrence and exact rational existing formatted
boundaries, source time no more than 24 hours. Require upright
zero-origin nominal-60 H.264 MOV/MP4, no seek, exactly screen asset
(including no events or omitted optional files), Natural, no masks,
zooms, captions or pointer controls, and validated zero padding,
border/radius and full aspect-matched source geometry. Nominal rate is
not physical CFR: the existing projection of actual input PTS stays.

Run Render/test_hevc_unity_grid.py for deterministic guarded graph
admission and independently decoded actual CFR/VFR source and output
pictures. Existing tests/check-gif-action-context.py with the genuine
pinned NSH .9 Web/Linux app checks the two-width synthetic [0,1),[2,4)
source, paired intentional HEVC30 and H.264 60/GIF requests, previous
receipts and source/project pins. The old actual floating model has
38/90 mismatches per HEVC output; direct CFR three-run, early/late
irregular nominal60 VFR and original gap controls show 124/336
differences from independently calculated exact projected physical
pictures. Compare all corresponding source/output IDs and rational
packet/decoded PTS, signed source slices and AAC PCM. Keep the explicit
historical GIF15 ideal-floor RED; no GIF phase or global rounding
change. Compare excluded paths (including mask opaque sample and
physical camera, different clocks/geometry and other rates/codecs)
with the exact old graph and media. The upstream FFmpeg n7.1.6
vf_fps.c (bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee,
https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/vf_fps.c#L245-L305)
and setpts.c (https://github.com/FFmpeg/FFmpeg/blob/bfc1195a2bc9b3d88cd4d1fddfb23193a6ef08ee/libavfilter/setpts.c#L195-L225),
LGPL-2.1-or-later, provide the conceptual nearest timestamp
rescaling/selection and expression result conversion. No code copied,
encoder or dependency change. This is bounded projected-picture
selection, not a generalized VFR physical-clock, privacy, native
capture, measured latency or perceptual smoothness claim.


### 0.5.173 — Source/Edited SRT context at the Replace commitment

Keep the same existing Replace captions? alert, including the original
destructive message and the conditional unapplied current caption edit
warning. Append only “Import reads SRT timestamps as Source time. An
Edited time export belongs with its matching rendered video.” Do not
change the import ticket, identity/persist/adopt or Undo, Cancel/Escape,
actions/role, existing first-import no-alert path, parser, source-time
import rules, edited SRT export, renderer, source/old files, or add a
second modal/automatic remapping. Intentionally stored cues in omitted
source intervals are still valid.

Run tests/check-srt-replace-context.py --chrome <pinned-chromium>
with genuine NSH 0.9 packaged Web at 1280×780 and 1000×660. Use
--root <exact-0.5.172> --expect-old-context only as the explicit old
UX diagnostic. The 6s numbered-picture PCM fixture keeps [2,6) at 2×;
the source cue [4.5,5.5) exports an edited [1.25,1.75) SRT. A deliberate
literal import on the original recording remains outside the retained
run (existing 409 No captions on the edited timeline on SRT export,
no file). A mixed omitted/retained source import exports only the
retained subset; the same edited SRT belongs on its matching actual
2s rendered video when used as an identity source. Dirty Cancel
and Tab/Escape preserve the exact cue/SRT, Draft, model and prior
receipts with no extra POST/seek; explicit Tab/Enter Replace and the
clean cases retain their single intentional import and existing Undo.
Compare full text/AX description, warning condition, modal/focus and
child text extents in both widths, deliberate API payloads, eight SRT,
ten actual MP4 and their physical IDs/rational packet/frame PTS and
signed PCM. Existing single-2× picture sampling is not changed: the
synthetic source/output comparison has 97 of 120 adjacent +1 physical
IDs relative to ideal floor, retained unchanged within the same run.
For the matching rendered AAC source, use full decoded float precision
before the independent re-encode reference, not a 16-bit intermediate;
the separate old private quantization reference failure remains raw.
No native/capture, generalized cadence/privacy, perceived smoothness,
actual user loss or performance/AT claim.


## Protect unimported SRT text on New recording (0.5.174)

Reuse the same protectSrt=true argument as Projects in the existing
New recording confirmLeave call, after persist, not a new dialog owner
or an import/save path. Preserve the existing cue-first message and
combined SRT sentence, one Stay/Discard and continue dialog, Escape,
and exact recheck of the existing SRT draft identity and cue notice.
A real save of unrelated project changes can finish before the prompt.
There is no implicit applying/importing of local text or new capture
start. A save failure retains the editor and local drafts before any
leave prompt. Existing Projects, Quit and other navigation remain
unchanged; Web beforeunload/native shutdown are outside this scope.

Run tests/check-new-recording-srt.py --chrome <pinned-chromium> with
genuine NSH 0.9 packaged Web, 1280×780 and 1000×660. Only use
--root <exact-0.5.173> --expect-old-no-srt-guard for the historical
baseline. The real old visible button silently leaves on SRT-only
and late SRT after a held actual title save in each width; its combined
cue warning omits the SRT. Verify Stay, Escape and explicit Discard,
blank selected cue, trim-equivalent text, new typing while pending,
held/forwarded actual title save and a separate intentionally injected
507 title-save service response (not an actual storage fault). Observe
trusted button/keyboard, current media clock/instance and no seek,
single modal and AX description/geometry, model and earlier durable
exports. Fail closed on unplanned POST or any capture/device query.
Explicit reopen is deliberate and clears only abandoned local text.
No automatic source inventory or capture. The independent synthetic
240-frame source with retained [0,1),[2,4) at 1x, saved cue [2.2,2.8),
and signed stereo reference checks the prior Motion60 and H.26460
manual output (180 pictures each) with decoded IDs/packet/frame PTS
and signed PCM; exact A/B bytes, no renderer change. Existing work()
can clear the visible receipt on navigation; earlier saved files stay.
No user loss, native/AT/capture/performance or general privacy claim.
