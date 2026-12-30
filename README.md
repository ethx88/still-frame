# Stillframe 0.5.171 source preview for macOS

The editor GIF action now always says **GIF · 15 fps · silent** (accessible action name “Export GIF at 15 fps without audio”). The existing idle footer explains this already, but the saved-file receipt replaces that hint during repeated exports. This is action-local context for the editor’s existing choice of 15 fps and no audio; it does not change accepted explicit GIF rates at the bridge/CLI, aspect/resolution handling, MP4 settings, media, saves, or renderer. The actual Web/Linux NSH 0.9 two-width test pairs H.264 60 fps, HEVC 30 fps, and two GIFs under different MP4 settings. The lower-rate physical source sampling has its existing residual: in this aligned synthetic edit the GIF 45 pictures are +1/+2 source ticks and HEVC30 38 of 90 are +1 relative to the ideal floor selection. They remain inside the retained runs; the original ideal comparison is recorded as non-exact. This label change does not fix that sampling, and the exact files, physical arrays, output clocks, GIF single-cycle holds/silence and signed MP4 PCM are compared separately. No native/macOS AT, physical smoothness, custom GIF-rate, performance or general timing claim.

The timeline Speed row now identifies the selected **source range** as a uniform preset, mixed speeds, a range containing no retained video, or a valid non-preset rate. The previous buttons already applied speeds correctly, but mixed and custom rates had no selected preset and a gap merely disabled the controls. The label reads the existing range selection result (no media first, mixed second). A long custom decimal is displayed as “Custom speed” with the full original value in the nonfocusable group’s accessible name; this is not a new custom-rate input or a rounded speed selection. The same spacer, buttons, focus order, source/editor transport, saves and output pipeline remain. The label describes the range even when controls are temporarily busy. Actual two-width Web/Linux NSH 0.9 checks include half-open gaps, equal speeds across a cut, mixed selection, valid custom Source-only controls, unchanged-speed keyboard activation, explicit preset apply and Undo, plus independent physical frame/PTS and signed PCM checks on the preset project. No native/macOS AT, capture performance or custom-render claim.

In 0.5.169, choosing a different caption cue, New, or leaving a selected cue by clicking an empty part of the caption lane asks **Stay** or **Discard and switch** if it would replace unapplied text. The existing same-cue and New/empty-lane seeks still retain the draft, and whitespace-equivalent or clean text does not ask. No navigation-caused pause or seek, range, selected cue, saved caption or project change before explicit Discard; ordinary active playback may continue. No automatic save. Explicit Add/Update/Delete, SRT replacement and Undo remain their own actions. Web/Linux synthetic UI evidence only; no native or measured performance claim.

In 0.5.168, the Go timestamp field now shows **Source time** or **Edited time** next to its existing mm:ss.sss entry, with a matching accessibility name. The label follows the actual selected player clock; Draft 30/60 uses edited time, while the underlying timeline Seek and range stay in original source time. For a source with retained [0,1) and [2,4), entering 1.5 means original picture 1.5 s in Source and original picture 2.5 s in Draft. The previous generic name and format hint did not make this distinction at the field. Parsing, validation, warning, selection, seek, transport, media and export behavior are unchanged. Web/Linux synthetic evidence only, not a native accessibility or performance claim.

In 0.5.167, on Web only, the ordinary focused play/pause canvas began capturing the exact Shift+Space stroke as well as plain Space. The existing Stage handler already toggles on Shift+Space; the uncaptured canvas used to run its default press activation as well, so a single gesture could play then pause (or pause then resume). In the synthetic .166 packaged app, both viewport sizes reproduced the duplicate on Source, Motion60 and Draft30, including held/repeated keys. The conditional capture remains on the same non-Zoom Web canvas, with no new global shortcut or modifier policy; Stage, other modifiers, toolbar, Enter, pointer, native hosts and the nonfocusable Zoom-editing canvas keep their original handlers. The actual regression checks one transport transition, current media ownership and no seek/write, the named controls and exact independently decoded retained pictures/PTS/signed PCM. This is a bounded keyboard transport correction, not a native, capture FPS, latency or mask claim.

For a **plain, unframed captioned** Natural H.264 60 fps Draft/manual screen render, reuse the existing 1/120 s edited-picture lattice only when the exact emitted mixed {1,2} guard already holds: original offset recurrence, exact source 60 Hz and integer-microsecond edges, whole 60 Hz output lengths, all existing formatted clock boundaries exactly rational, source time at most 24 hours, zero-origin nominal-60 upright H.264, no source seek, event asset (even inactive), mask, zoom, camera, separate microphone or omitted asset. After validated geometry, require zero padding/radius/border, exact integer source/output aspect agreement and full source layer width/height. This separate caption flag does not expand any earlier grid or decorated branch. Captions still consume the same zero-origin CFR output timestamps, with the same half-open cue fragments/ASS/SRT, text order and escaping; source admission, audio, durations and final timestamps are unchanged. Actual 0.5.165 Web/Linux caption-on/off pairs exposed 26 CFR or 14 projected irregular-VFR wrong picture IDs per edited 180-frame file only when captions were present. Private exact old-graph/encoder replays correct these and a separate strictly aligned 195-frame 30→0 case by adding only the existing lattice. Complete bottom pre-encoder Y/U/V caption regions were exact, as were actual cue visibility/width, PTS and signed PCM; lossy encoded caption pixels need not be identical. No general VFR physical-cadence, capture, native, perceived smoothness/quality, privacy or speed claim.

In 0.5.165, for the narrow screen-only Natural H.264 60 fps Draft/manual path, an exactly aligned mixed 1×/2× project could use the existing 1/120 s edited-picture lattice when its real accumulated float offsets differ in representation but every actual formatted clock boundary is exactly the rational edit. The strict earlier guard remains unchanged. The new exception requires only rates {1,2}, source time at most 24 hours, original offset recurrence, exact 60 Hz and integer-microsecond source edges, whole 60 Hz output slice lengths, and exact rational equality of the unchanged emitted start/end/offset/stop strings. It adds no tolerance, source scan or new timing expression. In the tested decimal [0,1.2) 1×, [1.8,3) 2×, [3.6,4.8) 1× edit, the previous graph omitted the lattice because its third offset was 1.7999999999999998, although the actual graph emitted 1.8. The actual 60 fps source projection and selected ranges remain unchanged. Private matched diagnostic graph replays correct 26/180 selected CFR pictures and 14/180 projected pictures on one irregular exact-average-60 VFR fixture; these are projected results, not physical VFR cadence. Existing exact guards, 1/240 s, inactive event metadata, captions, mask, camera, mic, other rates/codec/foreign timing, source/audio/PTS and other excluded paths remain unchanged. Captions with this decimal edit were excluded from that release; only the separately bounded plain caption path above is now admitted. No general cadence, capture, perceptual smoothness, privacy, native or speed claim.

A retained 1.5× audio slice of 960 source samples (20 ms at 48 kHz) and 640 edited output samples lost its entire diagnostic event when the existing atempo filter flushed no samples. For at most eight effective 1.5× runs with positive rounded retained counts ≤960 and rounded edited counts ≤640, append only 3,200 zero samples **after** the retained trim, then retain the existing tempo, padding and exact output sample count. The old 4×/0.5× gates, longer or more numerous 1.5× fragments, video/mask timing and source files are unchanged. This is a bounded retained-audio correction demonstrated on synthetic signed PCM, not pitch-perfect restoration, perceived quality or native capture/device playback.

For an exact aligned mixed 1×/4× edit of a screen-only H.264 source, the 60 fps Natural Draft/manual MP4 restores the already projected screen sample's 1/240 s edit lattice before final frame-rate conversion. The old microsecond time base could select one later projected picture at quarter-speed-grid half-tick ties. In the tested synthetic 4× run, output ticks 72–89 previously advanced 12 of 18 selected pictures by one source tick; the corrected path selects the independently derived rational pictures. Admission is deliberately limited to multiple runs containing exactly 1× and 4×, whole 60 Hz and microsecond source edges, whole 60 Hz output slice lengths and exact accumulated offsets, at most 24 hours of source time, with the existing sequential Natural screen-only nominal-60 guard and **no** event asset (even inactive), masks, camera, other assets, zoom, captions or input seek. Nominal metadata is not CFR proof: actual VFR input PTS are projected by the existing decoder path, including holds/skips. The old 1/120 lattice for other admitted speeds, all excluded paths, original source, audio processing, encoded duration and PTS remain unchanged. This is projected-picture selection in offline rendered output, not a general motion, capture, native fps, performance, A/V-device or privacy claim.

On the NSH 0.9 Web editor, an explicit Auto from clicks action no longer clears an already confirmed, currently owned profiled Draft when the authenticated response is exactly identical to the previous authoritative status and the saved/current project is exactly identical. The old UI unconditionally replaced the model and disabled the available Draft, even though the bridge had not changed the project, export slot or preview receipt. The guarded route requires the same editor, owner, profile/attempt, revision, source and Draft URLs, saved project and status, including unknown fields (order-sensitive JSON equality); changed, unmatched, unprofiled/legacy, uncertain and native routes keep the previous model replacement. Auto still sends its deliberate request, pauses playback and deselects the zoom. A genuine new zoom list invalidates the draft and Undo still restores the earlier edit. This is a specific Web editor continuity correction, not a server or renderer change, prevention of every external-writer race, measured speed/FPS, native capture, or mask privacy claim.

For a project with masks, multiple retained 1× intervals at a 60 fps output now use integer timestamp comparisons for source-picture selection and clip-clock dispatch only when every original cut edge is exactly representable both on the projected 60 Hz source grid and in integer microseconds, with no input-side seek. A floating-point seconds comparison could admit the exclusive Out picture while omitting the next retained In picture. In the synthetic Web/Linux Motion Draft60 and manual H.264 MP4, output frame 48 at 0.8 s showed screen and webcam source ID 48 from the discarded gap instead of ID 96; the corrected output shows 96, with the preceding and following pictures 47 and 97. The source mask stages and existing output guard stay in place; audio, project cuts, output duration and rational frame timestamps, Draft30, fractional edit boundaries, other speeds and previous unmasked paths retain their behavior. This operates on the already projected source pictures, including VFR holds, not a claim that every projected picture starts at its displayed timestamp. Cut is not a privacy redaction guarantee; the original file remains unchanged. No native capture, Mac smoothness, tracker or encoding-speed claim.

On the NSH 0.9 Web editor, the four coordinate-only timeline backgrounds now expose named track groups instead of acting as keyboard buttons. A positionless activation must not be interpreted as the left edge of a track: in the previous packaged Web app, trusted Enter/Space at a focused lane moved a confirmed Motion Draft from the selected picture to zero, changed the range for Video, and could switch Zoom/Mask to the original Source. These backgrounds have no separately focusable clip children. Tab proceeds to the named Seek, Range, cut navigation and inspector controls; pointer and touch hit positions keep the existing selection behavior. The Web-only press guard rejects zero-click-count events; native focus/press and all model, media, render and mask algorithms are unchanged. This is a timeline input correction, not a native screen-reader or capture-performance claim.

The ordinary one-color backdrop with Drop shadow now writes a row-constant central span at once when at least half the small raster's columns have exact nonpositive horizontal distance and the validated geometry/RGB/positive-blur guard admits it. The existing rounded-rectangle distance, alpha/color arithmetic, outer pixels and full PPM bytes stay unchanged. The two-color gradient, no-shadow and excluded/legacy geometry paths keep their old raster. In six predeclared matched Linux tests of **one static PPM asset generation plus its local write**, capped at 384 pixels on the longest side, paired median CPU ratios were 0.231–0.334 (approximately 67–77% less CPU) and all 96 selected pairs were lower. Paired median savings were 22–45 ms; unchanged-path controls and A/A noise are recorded separately with no speed claim for them. Separate traced Python temporary peaks fell about 10–22 kB; fresh-process peak RSS was the same in all 18 observed pairs in three sampled cases. The paired real editor/Draft/MP4 regression verifies identical media, physical clocks, signed audio, source/old receipt pins and sampled opaque fallback. No whole-render/preview latency, FPS, whole-app RAM or native Mac claim.

For a project with no masks, on a loaded Web Source, Motion check’s explicit “Go to” for a measured packet interval of at least 2 ms now uses a bounded presentation-only seek when the report start is a fractional millisecond. It seeks to the first whole millisecond after the reported start, strictly within that measured interval and the source duration, rather than rounding back to the preceding picture. The report and logical source coordinate are unchanged. In the synthetic 60 Hz recording with a three-picture timestamp gap, Go to 00:01.983 previously showed physical ID 118 at 1.983 s and now targets ID 119 at 1.984 s. The report’s 66.666667 ms gap and reported logical split at 1.983333 s are preserved; ordinary typed Go and one-second nudge retain their old behavior. Any project mask, including a distant mask or Highlight, deliberately excludes this hint because Source guides evaluate logical time. Already-up-rounded seeks have the same dispatched value; aligned starts, intervals under 2 ms, other transport, renderer, masks and native dispatch retain their previous behavior. Raw Source guides are not a privacy redaction. This is inspection of a measured saved-source timestamp on the tested Web host, not a dropped-frame count, actual capture smoothness, universal seek accuracy or speed claim.

In 0.5.157, on Web only, the focused play/pause canvas began consuming plain Space through the existing NSH keyboard capture policy. The Stage's existing keydown shortcut handles one transport action instead of both that shortcut and the pressable canvas's default keyboard activation. The previous real Web behavior emitted play then pause when starting from paused Source or Motion60; the corrected route advances after one Space and pauses after one more. That earlier change retained the Stage, toolbar, Enter and pointer paths, modifier policy, Zoom editing canvas and native hosts; Shift+Space was not corrected until the separate 0.5.167 change above. The actual synthetic NSH .9 Web/Linux check exercises ordinary, held/repeated and focus-transfer Space, controls, source/preview/export pins, independently decoded pictures/PTS/signed audio and sampled opaque fallback regions. No native, capture FPS, general preview speed or mask tracking claim.

The static two-color backdrop PPM preparation now shares exact coordinate fractions and three integer RGB deltas for valid RGB gradients. The original per-pixel interpolation, shadow distance, multiplication/rounding order, complete PPM bytes and render settings stay unchanged; non-gradient and legacy direct-helper routes keep the former loop. In predeclared matched Linux tests of **one small backdrop asset including its local write**, paired median CPU ratios were 0.521–0.656 (about 34–48% lower) on six landscape/portrait/square gradient cases, with/without shadow. The PPM is at most 384 pixels on its longest side, not a full 4K frame. Three shadow pairs were slower; A/A and non-gradient controls were noisy, with no claimed default-path improvement. Measured transient Python allocations rose approximately 11 kB and fresh-process max RSS was equal in one case and 128 KiB higher in another. Actual synthetic editor/Draft/manual export and Undo retain exact matching media bytes and source/mask/audio checks. No new dependencies, general render-speed, playback/capture FPS, whole-app RAM, or native macOS claim.

Reactivating the already-selected Source or Draft mode during ordinary, loaded, unpaused Web playback now leaves playback alone. It is a guard only on the two explicit selector actions, not the shared mode change used by editing. A different selector still pauses and switches media; paused, loading, pending/busy, unavailable and native paths keep their previous behavior. The guard also requires a zero draft-failure epoch: after any nonzero failure counter in this shell app instance, including after a successful retry, the previous selector behavior remains. The actual synthetic NSH .9 Web/Linux route reproduced an unintended pause on the same video at both viewport sizes and retained an advancing picture after the correction. It also checks genuine held media/preview responses, deliberate mode switches, independently decoded retained screen/camera pictures, PTS, signed PCM, opaque lost-tracking sample regions and identical matching media bytes. This is playback continuity for a specific user action, not measured FPS, native macOS, overall performance or mask tracking improvement.

The Natural H.264 30fps draft/manual export path now restores the existing projected 60 Hz clock after an exactly aligned, nonzero, single retained 1× trim, when the source's nominal clock and all previous screen-only or paired-camera grid eligibility checks hold. The selected boundaries must be exactly on both the 30 Hz and integer-microsecond lattices; an events asset must have both pointer overlays explicitly off. Existing selection, effects, source seeking, off-grid/speed/split, masked, foreign-codec and other excluded paths remain unchanged. On the synthetic 60 Hz CFR trim [0.2,1.2), the former output started with source and webcam picture 13 instead of 12, and mixed one-, two- and three-source-tick motion steps across 30fps pictures. The corrected rendered samples are 12,14,…,70, all exact rational output PTS, in the actual 30fps draft and manual export at both tested Web viewport sizes. Tests include actual irregular source clocks with exact-average 60 Hz metadata and projected pictures that differ on retained even ticks. This corrects rendered picture selection under the narrow contract, not actual native capture FPS, perceived smoothness or a general resampler improvement.

Reapplying an already-selected, canonical manual caption with exactly the same source start/end and trimmed text now leaves the current preview, play position and play/pause state intact instead of retiring Draft and sending a duplicate project save. Local leading/trailing input whitespace is normalized. This no-op is limited to a selected cue with exactly its three persisted fields in an already ordered list; real edits, Add, Delete, import and the existing replacement/sort behavior for legacy data are unchanged. In the actual Web/Linux synthetic comparison, the previous version left the confirmed Draft after each of two no-op Updates per viewport even though the bridge had retained its preview and project. The corrected path keeps the paused and advancing Draft without those saves or subsequent rebuilds. Intentional text/range updates and Undo still save; matching Draft and MP4 media are byte-identical across versions for each intended edit. This is an editor interaction correction, not measured capture, rendering-speed, audio recognition or native macOS improvement.

When only Click highlights are enabled and Show cursor is off, the offline renderer now builds just the click position and age tracks, skipping unused per-frame cursor interpolation and smoothing. The original cursor-track function remains unchanged for cursor-only and both-enabled rendering; both-off, event parsing, camera avoidance, mask and source/output clocks keep their prior paths. Two matched synthetic Linux comparisons of track construction alone, not media encoding, found median paired CPU ratios of 0.172 (dense 300s/60fps), 0.215 (mixed 90s input/30fps) and 0.230 (small 64-call batch, 15fps). One mixed click-only pair was slower; a same-code mixed default control exceeded the first test threshold and the predeclared identical-protocol repeat gave a combined median 1.0962 (range .706–3.110, 4/16 lower; wall 1.101). Mixed cursor-only unchanged-code median 1.0718, also 4/16 lower. The variation's cause is not established. Separate traced temporary allocations fell about 2.34 MB and 0.33 MB for the two longer click-only fixtures; observed fresh-process peak RSS stayed equal. No claim about complete render speed, playback FPS, whole-app memory, native capture or Mac performance.

After a trusted scrub releases inside a removed Source gap, explicitly reopening an already confirmed Web Motion Draft 60 still chooses the next retained source start. When that exact start maps to an in-range 60 Hz frame tick, the matching video-load seek now uses the existing presentation-only first-whole-millisecond rule: the tested 65/60 boundary showed the previous retained source picture105 at 1.083 s and now shows the intended next picture144 at 1.084 s. The tested lost-track boundary at 98/60 similarly shows the intended opaque source and camera210 instead of the preceding valid scene176. A one-shot entry is owned by the current app URL, video instance, project, source coordinate and exact mapped tick and is discarded on other transport, mode, model, failure or media transitions. NSH .9's onLoad does not expose a resource ID; these are current-state checks, tested with the held-response cases, not proof against arbitrary delayed or duplicate callbacks. Kept-source entry (including an existing exact kept-point round-down), removed tails, off-grid points, ordinary Draft30, typed Go, scrub dispatch itself, renderer, mask policy, audio and native paths retain their previous behavior. This is paused-picture selection on the tested Web host, not a general privacy, FPS, latency or macOS capture improvement.

On an already confirmed Web Motion Draft 60, the explicit −1 s/+1 s buttons now use the existing exact frame-clock step when starting at an exact inverse-mapped 60 Hz tick in [0, duration), including the head but excluding EOF. From 5/60, +1 s previously dispatched 1.083 s to the browser and showed the preceding source picture; it now matches Shift+Right at 1.084 s and the picture at 65/60. The displayed millisecond seek is separate from the exact logical source coordinate. Reverse and cut-crossing steps use the same rule, independently rebasing each button so a preceding keyboard run is never carried across it. Off-grid/EOF anchors, clamped endpoints, Source, standard Draft30, typed Go, scrub, native dispatch, renderer and mask/audio policy retain their previous path. This is paused picture selection on the tested Web host, not a native capture, playback FPS or latency improvement.

The offline visible-cursor polygon asset now reuses fixed edge coefficients and per-scanline crossing/projection terms, keeping the original per-pixel signed-distance, alpha, stroke and P7 RGBA bytes. All 138 complete old/new cursor assets matched. In repeated matched Linux measurements, paired median CPU for this static asset-generation step fell about 44–65% across tested sizes 12–256 px. One side-12 single-call pair was slower (0.746→3.167 ms CPU); additional batched 12/40 px controls confirmed the median benefit. A separate fresh-Python-process sample had equal peak RSS in six pairs at each of 12 and 256 px, while traced temporary allocations increased by roughly 2–10 kB. This is not a whole-render, editor, native capture or full-app RAM claim. Tested Draft/MP4/GIF outputs remain byte-identical.

The offline click-highlight renderer now builds its static 11-age radial PAM atlas using a shared distance field and exact pixel symmetry. The age/alpha math, RGBA bytes, halo positions and frame timing remain the same. In two matched synthetic Linux CPU measurements of this asset-generation step alone, all 56 old/new pairs were faster, with paired median CPU reductions of about 81–85% at tested sides 24, 78, 156 and 256 px. This is not a measured whole-render, editor, native capture or RSS improvement. At the minimum side, separately traced Python peak allocations increased by about 10.8 kB; the larger tested sides decreased. Actual paired Draft/MP4/GIF outputs in the gate were byte-identical.

For an unmasked project, an exact touching Split at the same speed no longer cuts short an already-visible click highlight or truncates the cursor interpolation/smoothing window. The original cut list, source-time mapping and zoom/camera-avoidance clocks stay intact. A real removed gap, any rate change and masked projects retain their previous behavior. This is a rendered pointer-continuity correction, not a native playback or capture-speed claim.

Frame-sampled cursor and click highlights now choose the same zoom window as the existing zoompan output-frame gate. At a precisely retained mixed-speed seam, a floating-point offset could put a click on the wrong side of the already-zoomed image for one frame. The zoom filter, smoothing, continuous click geometry for camera avoidance, source/audio selection and mask policy remain unchanged. This is a rendered-overlay timing correction, not a Mac capture or playback-speed claim.

At the editor’s default 15 fps GIF export, the last picture’s hold now follows the same centisecond rounding as the earlier GIF packet starts. A GIF of N rendered pictures ends at the closest representable N/15-second loop boundary, with a 6- or 7-centisecond final hold instead of always 7. In the tested 2-, 5-, 8- and 17-picture loops, this removes an extra 10 ms of final hold per repeat. Other explicit GIF frame rates, the chosen pictures, previous delays, palette, transparency, loop setting, MP4/Draft and audio/masks remain unchanged. This is a file-format clock correction, not a guarantee about browser presentation, visual smoothness, encoding speed or native recording.

A very short retained 0.5× audio run can otherwise flush no samples from FFmpeg’s existing single tempo filter, even when its selected source contains a signed signal. For runs of at most 800 declared rounded source samples at 48 kHz and 1,600 output samples, at most eight eligible runs per audio track, Stillframe now supplies 3,200 zero samples **after** the existing retained-source trim and before tempo. The existing exact output sample trim remains. The added context consists only of zeros, never extra discarded neighboring samples; the lossless silent control remains silent. Earlier decoding/resampling and downstream audio filters, limiter and AAC retain their existing behavior, including possible codec tails around a boundary. Normal-length 0.5× runs and other rates (including the existing 4× guard) stay on their prior paths. This is a narrow offline-render correction, not a guarantee of sound quality, pitch or native capture timing.

For a narrow Natural screen-only H.264 edit at 60 fps with multiple effective retained runs, at least one 2× run and rates drawn only from 0.5×, 1× and 2× (including separated all-2× runs), exact retained source edges and whole 60 Hz output ranges now preserve the projected 120 Hz edited clock before the final fps filter. The 2× region samples its intended alternating source ticks instead of irregular one/three-tick jumps; 0.5× holds remain. The existing initial fps=60 projection still uses real input timestamps, including VFR. Exact-average 60 metadata is not a claim that the source is physically CFR. Only eligible sequential Motion Draft 60 and H.264 60 fps manual output change; active pointer overlays, other speeds, masks, webcam, separate mic, zoom/captions, other fps/codecs, fractional edges and input-side seeking retain their existing behavior. Inactive pointer metadata is allowed only with both controls explicitly off. Audio and output timing do not change; this is a Linux render-cadence correction, not native capture or measured encoding-speed evidence.

Reapplying a selected Zoom’s exact existing range or focus values is not a new edit. It keeps the current Source or confirmed Draft playback and avoids an unnecessary project-save request. Actual changes still follow the existing save, Draft invalidation and Undo rules; there is no tolerance that discards a distinct coordinate. This avoids duplicate work, not a measured latency or native-capture claim.

In a confirmed Web Motion Draft 60, Prev cut and Next cut now use the existing exact inverse-mapped 60 Hz presentation seek when a retained start coincides with a frame tick. This avoids showing the preceding picture at a fractional-millisecond seam such as 65/60 s. When the intended tick was rounded away by the renderer (a very short final retained run), no new picture exists: the tested Web player clamps to its last available picture while the logical cut target remains exact. The edit clock still uses the exact retained source start. Distinct off-grid cuts, Source, regular Draft 30, typed Go, scrubbing, one-second nudges, native playback dispatch, renderer and masks remain unchanged.

When FFmpeg reports an ordinary encoder failure, Stillframe replaces only the exact generated staging output filename in that diagnostic with `[temporary output]`. This deleted temporary file is not the user’s destination. The actual error cause and unrelated input/encoder diagnostics remain, as do the existing storage classification, operation labels, retry policy, transport and output/mask behavior. This is not blanket path redaction or a performance change.

On Web, if the selected Source reports no positive picture dimensions at metadata load (even if its clock can advance), a small informational note below the stage says so and points to the existing manual Render preview or available Draft action if the picture is blank. The note is about the load event, not a codec verdict or continuous picture-availability test. It does not start a render, switch media, change playback, or replace real errors and Reload video. Native playback, mask fail-safe and rendered output are unchanged.

An upright, unmasked HEVC MP4/MOV Draft may now use four screen decoder threads only for exact 3840 × 2160 visible and coded dimensions, an exact average of 60 fps and Main/yuv420p (8-bit) metadata. Main 10 remains on auto: prototype measurements found a possible material latency cost despite its RAM benefit. In repeated Linux synthetic Main measurements, peak RSS of the rendering FFmpeg process fell with identical encoded preview bytes; detailed VFR end-to-end paired median time changed +1.8%/+0.7% (Draft30/Motion60), with individual outliers and noisy same-code controls. No general speed, physical CFR, raw browser HEVC playback or native RAM guarantee. Manual exports, other HEVC sizes/rates/profiles, masks, and camera/audio decoder policy stay unchanged.

For the narrow Natural H.264 30 fps camera edit with multiple effective 1× retained runs, all original edges must be exactly on the 30 Hz grid and effective run boundaries must pass the existing integer-microsecond AVTB cut gate. For those edits (not every 30 Hz-aligned fractional edge), nominally exact-60 screen and webcam source clocks now restore the projected 60 Hz lattice together before sampling the even 30 fps output ticks. This removes 1/3-tick alternation without changing entered cut boundaries, visibility gates or audio. A nominal average is not a physical CFR guarantee; the existing 60 Hz projection can hold or skip actual VFR pictures. Masks, mixed rates, active pointer/camera avoidance, separate mic, non-aligned or unsupported source clocks, input seeks and other excluded paths stay unchanged.

On an unmasked single retained video run (after the existing merge of touching same-rate splits), the webcam ingress uses the same integer projected source-tick comparison as screen ingress, preventing an early one-frame camera advance at a boundary such as 0.45 s. The existing late-camera visibility gate, masked and genuinely multiple-run paths, audio, encoder and native capture remain unchanged.

When returning from a confirmed Motion Draft 60 to Draft 30, an explicit valid Source Go after the request keeps the latest source position. On Web, a confirmed advancing Source Play keeps playing instead of being interrupted when the new Draft is ready. The new Draft remains available to open manually. Without these actions, the existing automatic-open behavior remains; ordinary Draft30 and the existing reverse lane/nudge/scrub behavior are unchanged.

Upright, unmasked 4K-or-larger H.264 MP4/MOV drafts now also use the existing four-thread screen decoder budget for recordings with an exact average of 30 fps or 30000/1001 fps (approximately 29.97). Exact average does not establish CFR; nearby H.264 rates are excluded. The distinct narrow HEVC class is described above. The prior H.264 high-rate gate remains. Repeated Linux synthetic tests reduced peak memory of the rendering FFmpeg process at identical output bytes; this is not a native whole-app RAM or capture-speed claim. Manual export, masks, other source rates, webcam and audio decoder policy stay unchanged.

If the displayed Draft becomes unavailable, Stillframe pauses when returning to Source at the last reported source position. A failed refresh is not permission to play the original. Source playback you explicitly started stays running, as does an available Draft retained after a failed profile switch. Source remains a guide; use a rendered Draft or export to verify the actual masks/effects.

For rapid-motion inspection, focus the player while Motion Draft 60 is selected: Left/Right now steps 1/60 s; Shift + arrow still steps one second. Source and regular Draft 30 keep their 1/30 s steps regardless of MP4 FPS. On Web, an exact inverse-mapped 60 Hz source point uses the first whole-millisecond seek in that picture (at most 2/3 ms later); the editable source time remains exact. Distinct off-grid, typed, other-player and native seek dispatch are not adjusted. Verify native stepping separately.

With Natural appearance and an otherwise eligible 30 fps H.264 edit, the existing exact edited screen grid also applies while cursor or click overlays are explicitly enabled. The overlay position, click phase and audio clocks remain as before; screen pictures can now meet their intended pointer sample. Other grades with active pointer, other inputs/effects, mask and off-grid paths remain unchanged.

Capture always records pointer metadata. When Show cursor and Click highlights are explicitly off and the recording has no other visual inputs or excluded effects, that unused events file no longer prevents the existing 30 fps edited-grid correction. Existing asset verification, active pointer effects, masks, non-aligned cuts and other export profiles are unchanged.

A very short retained 4× audio run can otherwise produce no samples in two tempo stages. The renderer now gives eligible runs of up to one 30 Hz source step (at most 1600 rounded 48 kHz source samples and 400 output samples) bounded zero-only trailing context after trimming. This recovers the tested short tone without reading removed neighboring audio; existing output sample counts and the actual audio filters remain in place. For more than eight qualifying runs, use the existing path. This is not a guarantee that every transient survives time stretching.

On eligible screen-only projects with exactly aligned 1× cuts and the Natural color filter, manual H.264 MP4 at 30 fps now samples the same 60 Hz edited-clock ticks as the ordinary Draft. MP4 quality settings, audio, output timestamps and excluded effects/masks retain their existing behavior. This is an export-cadence fix, not a native capture or encoding-speed claim.

Original-aspect Drafts use the same automatic 960-pixel long edge even for older projects without recorded dimensions. The full-size MP4 export, explicit dimensions and source framing are unchanged.

If an incomplete project copy is missing only its recorded microphone file, set Microphone to 0% in Mix and explicitly retry Draft or export without that track. System audio is unchanged. Restore the original mic file before raising its level.

In the Web editor, clicking the Video or Text lane to seek in Source keeps that position when Motion Draft 60 becomes ready. Open Draft explicitly to switch players.

In the Web editor, the manual zoom canvas no longer takes keyboard focus while it is placing a zoom point. Enter or Space cannot save a fabricated top-left point. Use the Horizontal focus and Vertical focus sliders with a keyboard; mouse and touch still place a point on the canvas.

An imported SRT timestamp now converts once from its exact millisecond value. At an unchanged time boundary, this avoids a false sub-millisecond cue when exporting a file again. Real timing conflicts still reject the export. SRT exports use the edited timeline; imports use the source timeline.

In Source, stepping from an exact 1/30-second keyboard grid position reaches the exact next grid position. This prevents Split from saving an unintended near-zero segment at some cut edges. The Source step is independent of source or export FPS; typed/off-grid source times keep their original precision. Checked on the packaged Web preview, not native macOS.

In the Web preview, the Padding, Corners, Border, Camera size and Camera border sliders keep their keyboard focus during their own autosave. They still block edits until saving ends. Moving to another control never moves focus back. This does not change native controls or rendering.

In 0.5.92, standalone SRT export removes blank spacer lines inside each cue so they cannot be mistaken for cue boundaries. This only affects the sidecar: saved captions and video burn-in keep their authored spacing. SRT import still uses original source times and flattens whitespace; import into a matching edited video to reuse exported times.
In 0.5.91, interrupted magnification and focus drags cannot change the wrong Zoom clip after switching clips or tabs, removing a clip, or waiting through an edit lock.

The Frame color filters now show when editing is temporarily locked. After the current save, preview or export ends, choose the filter again; the app does not replay a blocked choice.

When a draft refresh reply is lost and you edit while disconnected, a pre-edit draft no longer reappears as current. Your edits stay in the editor. Save and render again when ready.

In 0.5.87 and 0.5.88, on eligible screen-only projects with aligned 1× cuts, **Natural**, **Mono** and **Warm** 30 fps drafts all sample the same source frames as the corresponding even ticks of the 60 fps edit. The color grades are unchanged. That preview-only fix left manual exports, capture and masks unchanged at the time. See [the exact scope](docs/MAINTENANCE.md#draft-sampling-after-aligned-cuts-0587).

The global **Review** control now visits every counted tracking gap, even when gaps overlap or share a start. After seeking or changing the view, Review starts from the current playhead again. This changes navigation only; how masks are applied is unchanged.

The Web Source guide now uses the same diagonal direction as the rendered two-color background as you change the canvas aspect. This changes only the guide. Drafts, exports and native rendering are unchanged.

If an incomplete project copy is missing its recorded camera file, turn **Show camera** off in **Mix**, then retry the draft or export without the inset. With the camera on, restore its original file first. This does not change the project’s media references or allow files outside its folder.


In 0.5.82, Projects warns before discarding typed or selected SRT text that has not been imported. Stay keeps the draft; leaving never imports it or changes saved captions.

A local-first screen recorder and video editor built with [Native Shell 0.9.0](https://github.com/longbridge/nsh/releases/tag/v0.9.0) and Apple's ScreenCaptureKit. It is an independent project inspired by Screen Studio's workflow, not a copy of its code or branding.

In 0.5.112, the toolbar frame-rate picker visibly says **MP4**, so its 24/30/60 fps setting is not confused with the recording rate or the Motion check target. Draft rates and all existing FPS defaults are unchanged.

In 0.5.111 on Web, a playing Source or a completed Source seek stays in place when the first Motion Draft 60 is ready. The ready Draft is still available; when there is no new Source intent, it opens automatically as before. Recording, Draft 30, and export are unchanged.

In 0.5.110, a valid Go to time in Source while Motion Draft 60 is rendering keeps you at the newest Source position. The finished Draft is available without taking over. With no new Source intent, the first Motion Draft still opens automatically. Recording and export are unchanged.

In 0.5.109, a single trimmed screen segment without masks retains its first 60 Hz sample when floating-point comparison would otherwise replace it with a repeat of the next picture. Output timestamps, audio, the trim end, and the mask and camera rules are unchanged.

Xem [tiến độ theo từng phase và việc cần làm tiếp](docs/PHASES.md).

In 0.5.76, a failed Draft render says “Preview failed” rather than “Export failed”. The reason is still shown, and a failed export still says “Export failed”. No change to timing, saved edits, or retry behavior.

In the 0.5.80 Web preview, Text → Choose SRT stages one local UTF-8 file up to 256 KiB for review. It does not import until you choose Import from text and confirm replacement if prompted. Paste SRT also remains available.

Since 0.5.79, the Web audio level sliders keep their keyboard focus during their own autosave. They still block changes until the save finishes. The native path is unchanged.

Since 0.5.78, a failed project save remains visible instead of being silently retried by an older autosave timer. After checking the error, save again explicitly or make a new edit.

Since 0.5.77, if an export reply is lost, Stillframe checks that same task instead of starting another export. If the result cannot be confirmed, check the project output before retrying.

In 0.5.75, SRT export no longer writes a zero-length caption at a fractional-millisecond cut. It preserves a 1 ms span only when it fits within the retained cut and respects neighboring captions. Otherwise it explains the conflict before it writes a file. The video renderer and SRT import are unchanged.

In 0.5.74, canceling caption replacement or an unsuccessful SRT import keeps the selected cue and unapplied text. The confirmation explains when replacement would discard the current draft.

In 0.5.73, appearance controls that apply immediately respect the existing edit lock. While a color input stays open, its text is still editable and a blocked Apply or Enter does not erase it. Releasing a slider after a lock does not replay its old position.

In 0.5.72, camera, cursor and appearance switches show when edits are temporarily unavailable. They do not accept a change that the existing edit lock would reject.

In 0.5.71, the two Mix level controls show when audio editing is temporarily unavailable. A drag value that existed before the lock is not applied merely by releasing the pointer afterward.

In 0.5.70, Draft and export keep the webcam and its border hidden before the first camera frame when the supported camera track reports a consistent positive start. Earlier screen content remains visible, and actual encoded black frames are not removed.

In 0.5.69, the Mix switches for microphone noise reduction and audio normalization reflect when editing is temporarily unavailable. They remain interactive before an autosave starts and become available again when the current job finishes.

In 0.5.68, five timeline buttons only send a disabled-state update when their availability changes during playback or scrubbing. Seek positions, cut and range rules are unchanged.

In 0.5.67, all three Frame filter buttons are temporarily disabled while rendering a draft preview, when filter edits cannot be applied. They are available again when that preview finishes or fails.

In 0.5.66, after a recording attempt reports a missing display or window, or a crop outside the display, the recorder can show how to refresh sources and select again. Stillframe never retries or changes the recording source automatically.

In 0.5.65, changing the selected Zoom entry avoids applying styles to other entries whose highlight did not change. Zoom animation and exports are unchanged.

In 0.5.64, timecode entry warnings appear next to Go and disappear on correction without hiding save, export, preview, or connection status.

In 0.5.63, Draft accepts its exact typed endpoint despite last-bit floating-point rounding in the combined cut duration. Real out-of-range times are still rejected.

In 0.5.62, selecting the active Region tab no longer replaces a custom or invalid crop. Use Reset to reset it explicitly. Changing capture modes still works as before.

In 0.5.61, the editor can reopen a project with saved masks. Initialize the preview state before evaluating overlays. Mask behavior and rendering are unchanged.

In 0.5.60, keyboard activation of Prev cut, Next cut or Go returns focus to the timeline only when that control disables itself. Arrow-key seeking can continue without another Tab.

In 0.5.59, the recording countdown only claims Escape while it is running. In NSH Web checks, Escape can again dismiss the subtitle confirmation without discarding the draft.

In 0.5.58, if Undo or Redo would change the saved subtitle list and discard the current draft, Stillframe asks first. Staying preserves the draft; confirming runs only the requested history step.

In 0.5.57, undoing or redoing an unrelated change no longer clears an unapplied subtitle edit when the subtitle data and its source range are still valid. The subtitle is not saved automatically.

In 0.5.56, changing the selected subtitle no longer reapplies the appearance of unchanged subtitle cells. Caption text, timing, and rendering are unchanged.

In 0.5.55, a paused seek drag catches up to the latest position after the pointer stops moving, even if it is still held down. Continuous drag dispatch and release timing are preserved.

In 0.5.54, keyboard activation of Render preview or Refresh draft sends focus back to the timeline so arrow-key seeking remains available. Mouse use and the time of the preview request are unchanged.

In 0.5.53, selecting an appearance value already in use does not pause playback, retire the draft, or save unchanged project data. Applying a real change still saves as usual.

In 0.5.52, activating Show more with the keyboard focuses and reveals the first newly added project. Pointer use, search, ordering, and request counts are unchanged.

In 0.5.51, project Open buttons have distinct accessibility labels based on the visible title and short project ID. The visual labels, search, and open behavior are unchanged.

In 0.5.50, moving a range handle does not reapply the selection style to every clip when the selected clip has not changed. Selection, timing, and project writes are unchanged.

In 0.5.49, Projects and New recording ask before discarding unapplied subtitle text. Staying or dismissing the dialog preserves the draft. It never applies text automatically.

In 0.5.48, releasing the scrubber skips the duplicate seek only if that same gesture already sent the exact destination to the same paused player. Release still seeks when the last move was coalesced or the mode, source, or destination changes.

In 0.5.47, the editor status indicates when a subtitle draft has not been applied, with the relevant action. This does not turn subtitle drafts into project edits or change when they are saved.

In 0.5.46, video segments narrower than three layout points omit their outline so the fill remains visible without altering timing, width, or gaps.

In 0.5.45, seeking within the selected subtitle or between empty parts of the subtitle lane preserves the unsaved text. Switching to another subtitle still loads that subtitle. Update or Add must be used to save.

In 0.5.44, consecutive keyboard seeks add fixed intervals from the same starting point. This avoids selecting a point just before a cut because of repeated timestamp conversions. Precise input and the existing seek step durations are unchanged.

In 0.5.43, choosing the current range speed, trimming a range that already contains all retained media, or pressing S at an unsplittable edit edge no longer invalidates the draft or writes the project. Real edits still save normally.

In 0.5.42, eligible many-cut draft previews can group the existing audio cuts before splitting them. This does not change manual export or mask processing. Set STILLFRAME_DRAFT_AUDIO_GROUPS=0 to keep the original draft path. See the phase notes for eligibility and Linux measurements.

In 0.5.41, keyboard activation of **Split**, **Cut**, **Undo**, or **Redo** returns focus to the timeline player if that control becomes disabled. Undo and Redo shortcuts handle available timeline history only while that player is focused; text input retains its own editing shortcuts.

In 0.5.40, the **System audio** switch moves its thumb and changes its color together. It remains off by default. During **Refresh draft**, the Draft button waits for the new preview instead of opening a retired one. Source remains usable.

In 0.5.39, **New recording** clears the previous device list before opening the recorder. Load sources to choose from the new list. Refresh within one session still keeps an explicit selection and blocks recording if it disappears. Microphone, camera and system audio stay off by default.

In 0.5.38, **Prev cut** and **Next cut** jump to starts of retained clips without changing selection or leaving the current player mode. They are disabled for a single-clip timeline.

In 0.5.37, find a project by title or its displayed short ID. Search is local and accepts unaccented Vietnamese. The library shows 24 results at a time; use **Show more** to add the next group without changing the sort order.

In 0.5.36, the Projects library reads up to two project files at a time. It still validates each project, keeps the existing order for matching timestamps, and does not cache the list. The renderer and project data are unchanged.

In 0.5.35, dragging the playhead over a removed range keeps Draft selected and retains its last playable position. Releasing inside the removed range still opens Source at that point. Checked through the editor and FFmpeg on Linux; macOS playback and capture are not yet verified.

In 0.5.10, the editor indexes source and edited timestamps for timelines with at least 64 segments. Eligible multi-cut preview and export projects without masks use the same integer timestamp boundaries for frame selection and retiming, fixing incorrect frames at some cuts. Mask handling is unchanged.

In 0.5.9, the default Swift tracker accepts a mask that reaches the end of a video stream starting after time zero. It still rejects verified out-of-range intervals and retains existing fallback behavior during uncertain motion. In 0.5.8, eligible late draft previews skip the unused video prefix after checking the decoder entry. The system audio and microphone are still read sequentially, and audio duration is checked before publication. A failed check or invalid fast result returns to sequential reading. The webcam stays on its original sequential timeline. This applies to single-segment previews of upright, zero-start H.264 screen video without masks, not to manual export. Set `STILLFRAME_FAST_DRAFT=0` in the launch environment to disable it, or `STILLFRAME_FAST_DRAFT_AUDIO=0` to disable it only for projects with audio. Set `STILLFRAME_FAST_DRAFT_CAMERA=0` to disable it only for projects with a webcam track. This is a source preview verified on Linux, not a prebuilt or notarized Mac app.

## Run on a Mac

**Target:** macOS 15 or newer, with an Xcode toolchain that includes the macOS 15 SDK or later. Install **Native Shell 0.9.x (the Longbridge CLI; 0.9.0 tested)**, **Node.js 22+**, **Python 3.9+**, and **FFmpeg 7+ with ffprobe, libx264 and libass**. Make sure all of them are on your PATH. The [Native Shell installation guide](https://nsh.dev/docs/installation/) and [setup notes](docs/SETUP.md) explain the tooling.

Unzip Stillframe, open Terminal in its directory, then run:

```sh
bash scripts/setup.command
bash scripts/run.command
```

On the first recording, macOS may ask for Screen & System Audio Recording, Microphone, or Camera access. Grant only the access for the sources you want. Start with a non-sensitive window and a short recording. The recorder has a visible Stop control; it does not capture keystrokes. Recordings and exports stay under `~/Movies/Stillframe` unless you choose another root via `STILLFRAME_DATA`.

## Workflow

1. Choose **Open demo** to try the editor with synthetic media without granting recording permissions, or choose a live source. Select a display, a window, or a rectangle on a display; optionally select a microphone and camera and enable system audio.
2. Record and stop. Stillframe keeps the screen video, optional audio/camera tracks and pointer events separately for editing.
3. Edit ranges, speed and framing. Customize zoom, webcam shape, border, background, pointer effects and audio. Choose **Highlight** or **Sensitive** and add a timed mask. For moving pixels in an existing recording, follow the local visual-tracking setup in `docs/MASKS.md`. Inspect the original or render an edited draft before export.
4. Export H.264/AAC or HEVC/AAC MP4 with a quality preset, or a silent GIF. Edits and exports stay local. Masks do not alter the source recording. Blur and highlight are not redaction; inspect any sensitive export frame by frame before sharing.

### Optional: inspect timing in an original recording

In the editor, choose **Source → Motion**, set In/Out around up to 30 seconds of motion, select the recording’s target of 30 or 60 fps, and press **Check motion**. Read the average and longest observed interval and jump to the longest interval without rendering a Draft. This does not change the original recording or diagnose OS drops; a static screen can legitimately have long intervals. If the recording’s original time starts late or frames are reordered, the panel does not guess a Source time.

The read-only source preview includes a [recording cadence diagnostic](Capture/README.md#read-only-recording-cadence-check) for 30/60 fps captures. It checks the saved screen stream rather than the speed of playback or Draft. It is not run during recording and does not change the capture settings, audio, or project.

### Optional: generate local captions

Install [whisper.cpp's `whisper-cli`](https://github.com/ggml-org/whisper.cpp/tree/master/examples/cli) and provide a **local multilingual** model file. The launcher does not download models or send audio to a service:

```sh
STILLFRAME_WHISPER_MODEL="$HOME/models/ggml-base.bin" bash scripts/run.command
```

Use the Captions controls after recording microphone audio. Review the text before export. If the binary is not on PATH, set `STILLFRAME_WHISPER` to its full path. The bridge also exposes local SRT import/export endpoints; see `docs/BRIDGE.md`.

## How it fits together

| Piece | Role |
| --- | --- |
| `UI/` | Native Shell TSX capture and editing interface |
| `Capture/` | Swift ScreenCaptureKit / AVFoundation helper |
| `Core/` | Pure JavaScript timeline, project validation and automatic zoom |
| `Render/` | FFmpeg composition, preview and export |
| `bridge.mjs` | Private, session-authenticated loopback process and local project management |
| `scripts/` | Toolchain checks, app build/launch and tests |

The bridge accepts requests only from loopback with a per-session token; it is not a public API. Recording content is never uploaded by the app.

## Verification and limits

Run `bash scripts/check.sh --require-nsh` for the bundle build and portable checks. Run `python3 -B tests/check-live-ui.py` for the headless Native Shell editor → authenticated loopback → FFmpeg path using only synthetic media. Run `python3 -B tests/benchmark-preview.py` for synthetic preview timings and timestamp cadence checks. See the checklist in `docs/` for the native recording and permission tests. Linux can validate the timeline, local bridge and real media rendering against generated sources. It **cannot** establish that ScreenCaptureKit, camera/microphone permissions, AppKit playback or the launch flow work on a physical Mac. This source bundle includes a local build script; it does not include a prebuilt or notarized Mac binary.

Not full Screen Studio parity: this build does not include hosted sharing, USB iPhone/iPad capture, keystroke display, advanced transcript-based editing, or a notarized installer. See `docs/` for detailed coverage and known limits.

## Current preview and export notes

The edited draft prioritizes responsiveness at 30 fps and uses a smaller
H.264 output; the original and the full export stay separate. MP4 export can
produce 60 fps, but cannot reconstruct motion samples that were never
captured. The mask preview uses source coordinates and is only a guide; use
the rendered draft and verified final file to assess the actual effect.

## Swift mask tracker

The Swift tracker can run on Linux and is the default tracking helper in
the macOS build scripts. It matches image features without OpenCV/NumPy.
FFmpeg still decodes frames and the existing renderer handles exports.
The optional Apple Vision experiment remains available; it has not been
compiled or run here. See docs/SWIFT-TRACKER.md and docs/NATIVE-VISION.md.
Linux UI tests do not verify physical macOS capture or AppKit.
