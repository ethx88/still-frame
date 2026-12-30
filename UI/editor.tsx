import { batch, cleanup, computed, effect, Picker, platform, Scroll, signal, Text, untracked, Video, View, type VideoRef, type ViewRef } from "nsh";
import { AlertDialog, Slider, Input } from "nsh/base";
import { buildCaptionPreview } from "./caption-preview.mjs";
import { buildRangeSelection, canSplitAt, keepsMediaOutside } from "./range-selection.mjs";
import { decodeSelectedSrt, SRT_PICK_OPTIONS, SrtFileError } from "./srt-picker";
import { FRAME_GUIDE_ANGLE, webFrameGuideAngle } from "./frame-guide";
import { SourceMotion, sourceMotionDisplaySeek } from "./source-motion";
import {
  buildPlaybackIndex, createHistory, cut, DEFAULT_STYLE, outputDuration, outputToSource,
  PLAYBACK_INDEX_MIN_SEGMENTS, setSpeed, sourceToOutput,
  addMask, MASK_DEFAULTS, MAX_MASKS, MAX_TRACK_SECONDS, MAX_TRACKED_MASKS, maskPositionAt, trackingWarnings,
  removeMask, split, trim, updateMask, validateProject,
  type Caption, type Mask, type MaskKind, type Project, type ProjectStyle, type Zoom,
} from "../Core/timeline.mjs";
import { Action, Adjust, type SliderSaveKey, C, clamp, clock, ColorField, field, Hint, Lane, MaskOverlay, mono,
  pct, ring, row, Rule, Section, Toggle, track, type Area } from "./editor-controls";

const swatches = ["#19253D", "#57488D", "#256463", "#9D4E44", "#E1D7C9", "#101115"];
const aspects = ["16:9", "9:16", "1:1", "4:5", "4:3", "source"];
const tabs = ["Frame", "Zoom", "Mask", "Mix", "Text"];
const motionTabs = [...tabs, "Motion"];
type TrackingStatus = { state: string; index?: number; message?: string; lostCount?: number };
const maskFields = (m: Area) => [m.x, m.y, m.width, m.height].map(v => String(Math.round(v * 10000) / 100));
const inSpan = (m: Mask, t: number) => t >= m.start && t < m.end;
const coordinates = ["Left %", "Top %", "Width %", "Height %"];
const filters = ["none", "mono", "warm"] as const;
const shapes = ["circle", "rounded", "square"] as const;
const corners = ["top-left", "top-right", "bottom-left", "bottom-right"];
const speeds = [0.5, 1, 1.5, 2, 4];
// Descriptive selection state only: the existing range index owns speed and
// availability. A collapsed range can still have a numeric rate internally.
export function rangeSpeedContext(state: { hasMedia: boolean; rate: number | null }) {
  if (!state.hasMedia) return { text: "No video in range", label: "No video in selected range" };
  if (state.rate === null) return { text: "Mixed speeds", label: "Mixed speeds in selected range" };
  const rate = String(state.rate);
  if (speeds.includes(state.rate)) return { text: "Selected " + rate + "×", label: "Selected video speed " + rate + "×" };
  return {
    text: rate.length <= 6 ? rate + "× (custom)" : "Custom speed",
    label: "Selected video speed " + rate + "× (not a preset)",
  };
}
const markers = [0, 0.25, 0.5, 0.75, 1];

function fit(w: number, h: number, ratio: number) {
  const width = Math.max(1, Math.min(w, h * ratio));
  return { width, height: Math.max(1, width / ratio) };
}
function describe(a: number, b: number) { return clock(a) + " – " + clock(b); }
function rounded(v: number) { return Math.round(v * 10000) / 10000; }

export function Editor(props: any) {
  // The shell remounts an Editor for each project. A rendered preview uses
  // output seconds; everything else, including annotations, uses source time.
  const first: Project = props.project();
  const project = (): Project => props.project() ?? first;
  const length = first.duration;
  const job = (): TrackingStatus | undefined => props.tracking?.();
  const tracking = () => job()?.state === "running";
  const busy = () => !!props.busy?.() || tracking();
  const exportDisabled = () => busy() || staged() || !!props.exportUnavailable?.();
  const style = computed(() => ({ ...DEFAULT_STYLE, ...project().style }));
  const segments = computed(() => project().segments);
  const playback = computed(() => {
    const cuts = segments();
    return cuts.length >= PLAYBACK_INDEX_MIN_SEGMENTS ? buildPlaybackIndex(cuts) : null;
  });
  const toSource = (t: number) => {
    const index = playback();
    return index ? index.toSource(t) : outputToSource(project(), t);
  };
  const toOutput = (t: number) => {
    const index = playback();
    return index ? index.toOutput(t) : sourceToOutput(project(), t);
  };
  const duration = computed(() => playback()?.duration ?? outputDuration(project()));
  const zooms = () => project().zooms || [];
  const captions = () => project().captions || [];
  const paused = signal(true), playhead = signal(0), muted = signal(false);
  const tab = signal("Frame");
  const timeInput = signal("");
  const start = signal(0), end = signal(length);
  const selectedMask = signal(-1), maskValues = signal(["25", "25", "50", "20"]);
  const kind = signal<MaskKind>("solid"), strength = signal<number>(MASK_DEFAULTS.strength);
  const typedBox = signal(false);
  const maskColor = signal<string>(MASK_DEFAULTS.solid);
  const masks = () => project().masks || [];
  const maskTrack = () => tab() === "Mask" || masks().length > 0;
  const atLimit = () => selectedMask() < 0 && masks().length >= MAX_MASKS;
  const mask = (): Mask | undefined => masks()[selectedMask()];
  const sensitive = () => kind() !== "highlight";
  const tracked = () => !!mask()?.tracking;
  const forSelection = () => job()?.index == null || job()?.index === selectedMask();
  const failed = () => job()?.state === "error" && forSelection();
  const gaps = computed(() => trackingWarnings(project(), true));
  type Gap = ReturnType<typeof gaps>[number];
  // A mask ordinal belongs only to this mask list and cut partition.
  let reviewedGap: { item: Gap; masks: Project["masks"]; segments: Project["segments"] } | undefined;
  const forgetGap = () => { reviewedGap = undefined; };
  const maskGaps = computed(() => gaps().filter(g => g.index === selectedMask()));
  const nTracks = computed(() => masks().filter(m => !!m.tracking).length);
  // NSH evaluates activeMasks immediately when reopening a project with masks.
  const previewMode = signal(false);
  const previewURL = () => props.previewURL?.() || "";
  const sourceURL = () => props.videoURL?.() || "";
  const rendered = () => previewMode() && !!previewURL();
  // A rejected time belongs to this entry and clock, never the job status.
  const rejectedClock = signal<"source" | number | null>(null);
  const timeWarning = computed(() => rejectedClock() !== null && rejectedClock() === (rendered() ? duration() : "source")
    ? "Enter seconds or hh:mm:ss.sss within the current video." : "");
  // Resolve only active masks at the current source time. A gap is not a
  // frozen last position: protect the whole screen layer, or hide a highlight.
  const activeMasks = computed(() => {
    if (!masks().length || rendered()) return [];
    const t = playhead();
    const guides: Array<Area & {kind:string; color?:string; selected:boolean; lost?:boolean}> = [];
    for (const m of masks()) {
      if (!inSpan(m, t)) continue;
      const rect = maskPositionAt(m, t);
      if (rect) {
        guides.push({ ...rect, kind:m.kind, color:m.color, selected:tab() === "Mask" && m === mask() });
      } else if (m.kind !== "highlight") {
        return [{ x:0, y:0, width:1, height:1, kind:"solid", color:"#000000", selected:false, lost:true }];
      }
    }
    return guides;
  });
  const frame = signal({ width: 540, height: 310 });
  const rawRatio = signal(16 / 9);
  const src = () => rendered() ? previewURL() : sourceURL();
  const mediaError = signal(false), loaded = signal(false);
  const webMedia = platform.name==="web";
  const sourceSizeUnreported = signal(false);
  // The Web host reports dimensions at metadata load, not on every later
  // resize or presented frame. State the load-time fact, not a codec verdict.
  const sourcePictureNote = computed(() => webMedia && !rendered() && loaded() &&
    !mediaError() && !props.exportUnavailable?.() && sourceSizeUnreported()
      ? "Source picture size not reported at load. If blank, " +
        (previewURL() && !props.previewPending?.()
          ? "choose " + (props.draftProfile?.()==="motion60" ? "Draft 60." : "Draft.")
          : "use Render preview.")
      : "");
  const firstVideo = {}, reloadVideo = signal<object|undefined>();
  const videoInstance = () => reloadVideo() ?? firstVideo;
  const restartingVideo = () => !!reloadVideo() && !loaded() && !mediaError();
  const canReloadVideo = () => webMedia && !!src() && !props.exportUnavailable?.() && !busy();
  function retryVideo() {
    if(!mediaError() || !canReloadVideo()) return;
    gapEntrySeek = undefined;
    if (readyGrace) { awaitingRender = false; clearTransportAttempt(); }
    forgetGap();
    clearScrub();
    batch(()=>{
      paused.set(true);
      loaded.set(false);
      mediaError.set(false);
      sourceSizeUnreported.set(false);
      reloadVideo.set({});
    });
  }
  const selectedZoom = signal(-1), selectedCaption = signal(-1);
  const zoom = (): Zoom | undefined => zooms()[selectedZoom()];
  const caption = (): Caption | undefined => captions()[selectedCaption()];
  const captionInput = signal(""), hexInput = signal(""), srt = signal("");
  const editingSrt = signal(false);
  // This token changes with the local buffer; the shell never receives its text.
  const srtDraft = computed<object|undefined>(() => srt().trim() ? {} : undefined);
  if (props.srtDraft) {
    effect(() => props.srtDraft(srtDraft()));
    cleanup(() => props.srtDraft(undefined));
  }
  const position = computed(() => toOutput(playhead()));
  // Playback and scrubbing change the clock on every step. Notify these
  // controls only when their availability actually changes.
  const prevCutDisabled = computed(() => segments().length < 2 || playhead() <= segments()[0].start);
  const nextCutDisabled = computed(() => segments().length < 2 || playhead() >= segments()[segments().length - 1].start);
  const markInDisabled = computed(() => playhead() >= length);
  const markOutDisabled = computed(() => playhead() <= 0);
  const splitDisabled = computed(() => busy() || !canSplitAt(segments(), playhead()));
  const selection = () => ({ start: start(), end: end() });
  const hasRange = () => end() > start();
  const rangeIndex = computed(() => buildRangeSelection(segments()));
  const rangeState = computed(() => rangeIndex()(start(), end()));
  const hasSelectedMedia = () => rangeState().hasMedia;
  // This is local input, not a project revision. Only send the shell
  // a short hint, never the text or a request to save it.
  if (props.captionNotice) {
    effect(() => {
      const current = caption(), text = captionInput().trim();
      const action = current ? "Update cue" : "Add cue";
      props.captionNotice(text === (current?.text.trim() ?? "") ? "" :
        !text ? "Clearing text doesn’t remove the cue. Use Text → Delete." :
        "Caption not applied. " + (hasSelectedMedia() ? "Use" : "Select a video range, then use") + " Text → " + action + ".");
    });
    cleanup(() => props.captionNotice(""));
  }
  // Dragging a range usually leaves the same clip selected (often none).
  const picked = computed(() => rangeState().picked);
  const actualRate = () => rangeState().rate;
  const speedContext = computed(() => rangeSpeedContext(rangeState()));
  const history = createHistory(first, 60);
  const undoable = signal(false), redoable = signal(false);
  const refresh = () => { undoable.set(history.canUndo); redoable.set(history.canRedo); };
  let video: VideoRef | undefined;
  let stage: ViewRef | undefined;
  const focusStage = () => stage?.focus();
  // Only handle available history on the player. Native text inputs and
  // controls outside it keep their own editing shortcuts.
  const historyKeys = computed(() => busy() ? [] : [
    ...(undoable() ? ["ctrl+z", "meta+z"] : []),
    ...(redoable() ? ["ctrl+shift+z", "meta+shift+z"] : []),
  ]);
  let arrowRun: { origin: number; source: number; ticks: number; hz: number } | undefined;
  // One explicit Source-gap entry owns a presentation-only seek at the
  // matching confirmed Motion60 load, never a later transport or model.
  let gapEntrySeek: { url: string; instance: object; model: Project; source: number; display: number } | undefined;
  let scrubSent: { player: VideoRef; url: string; draft: boolean; time: number } | undefined;
  const scrubInterval = 65;
  const progressInterval = 50;
  const playConfirmationGrace = 3 * progressInterval;
  let queued: { timer: number; source: number; moved: number } | undefined;
  function clearScrub() {
    scrubSent = undefined;
    if (queued) { clearTimeout(queued.timer); queued = undefined; }
  }
  cleanup(clearScrub);
  let previousURL = previewURL();
  let awaitingRender = false;
  let wantedProfile: "draft30" | "motion60" = "draft30";
  let returningFromMotion = false;
  let refreshingDraft = false;
  let chosePlayerDuringRender = false;
  let transportAttempt: object | undefined;
  type SourceIntent = { attempt: object; player: VideoRef; url: string; instance: object };
  let playIntent: { owner: SourceIntent; last?: number } | undefined;
  let readyGrace: { url: string; owner: SourceIntent; timer: number } | undefined;
  type ScrubPointer = { owner?: SourceIntent; from: number; ended?: boolean };
  let scrubPointer: ScrubPointer | undefined;
  let scrubIntent: { owner?: SourceIntent; from: number } | undefined;
  function pendingSourceIntent(forPlay = false): SourceIntent | undefined {
    // Keep the existing Motion60 seek-intent scope. The explicit return
    // profile also accepts an advancing Play, but is not an ordinary Draft30.
    if (wantedProfile !== "motion60" && !forPlay) return;
    if (!transportAttempt || !awaitingRender || !video || rendered() || !loaded() || mediaError() || !src()) return;
    return { attempt: transportAttempt, player: video, url: src(), instance: videoInstance() };
  }
  function ownsSourceIntent(owner?: SourceIntent) {
    return !!owner && awaitingRender && owner.attempt === transportAttempt && owner.player === video &&
      owner.url === src() && owner.instance === videoInstance() && !rendered() && loaded() && !mediaError();
  }
  function clearTransportAttempt() {
    if (readyGrace) clearTimeout(readyGrace.timer);
    readyGrace = undefined;
    transportAttempt = undefined;
    playIntent = undefined;
  }
  function finishDraftReadiness() {
    awaitingRender = false;
    clearTransportAttempt();
    const keepCurrentMode = refreshingDraft || chosePlayerDuringRender;
    refreshingDraft = false;
    chosePlayerDuringRender = false;
    // The file is ready, but don't interrupt someone using Source.
    if (keepCurrentMode && !previewMode()) return;
    paused.set(true);
    if (!keepCurrentMode || position() === null) playhead.set(toSource(0));
    previewMode.set(true);
  }
  function choseSourceTransport() {
    chosePlayerDuringRender = true;
    if (readyGrace) finishDraftReadiness();
  }
  cleanup(clearTransportAttempt);
  effect(()=>{
    if(props.draftFailure?.()) { gapEntrySeek=undefined; awaitingRender=false; clearTransportAttempt(); }
  });
  if(webMedia) effect(()=>{
    if(props.exportUnavailable?.()) {
      gapEntrySeek = undefined;
      // A reconnect confirms availability, never permission to switch players.
      awaitingRender=false;
      clearTransportAttempt();
    }
  });

  // New, server-generated zooms and imported / transcribed captions belong
  // to the same undo history as direct edits.
  effect(() => {
    const current = project();
    if (gapEntrySeek && gapEntrySeek.model !== current) gapEntrySeek = undefined;
    if (reviewedGap && (current.masks !== reviewedGap.masks || current.segments !== reviewedGap.segments))
      forgetGap();
    clearScrub();
    arrowRun = undefined;
    if (current !== history.current) history.commit(current);
    refresh();
  });
  effect(() => {
    const url = previewURL();
    if (readyGrace && url !== readyGrace.url) { awaitingRender = false; clearTransportAttempt(); }
    if (queued) clearScrub();
    arrowRun = undefined;
    if (url && url !== previousURL && awaitingRender && (props.draftProfile?.() || "draft30")===wantedProfile) {
      untracked(() => {
        const request = playIntent;
        if (!refreshingDraft && !chosePlayerDuringRender && !paused() && request && ownsSourceIntent(request.owner)) {
          // The Web bridge reports playback on its progress clock, not a
          // play() acknowledgement. Only this race needs an acceptance window.
          const grace = { url, owner: request.owner, timer: 0 };
          readyGrace = grace;
          grace.timer = setTimeout(() => {
            if (readyGrace !== grace) return;
            if (awaitingRender && transportAttempt === grace.owner.attempt && previewURL() === grace.url &&
                grace.owner.player === video && grace.owner.instance === videoInstance() && grace.owner.url === src())
              finishDraftReadiness();
            else clearTransportAttempt();
          }, playConfirmationGrace);
          return;
        }
        finishDraftReadiness();
      });
    } else if (!url) {
      // Losing a displayed draft is not permission to play the raw Source.
      // Keep the last confirmed source-coordinate playhead and let the new
      // player load there while paused. Explicit Source playback is different.
      if (previousURL && untracked(previewMode)) paused.set(true);
      previewMode.set(false);
    }
    previousURL = url;
  });
  effect(() => {
    const url = src();
    if (gapEntrySeek && gapEntrySeek.url !== url) gapEntrySeek = undefined;
    if (playIntent && playIntent.owner.url !== url) playIntent = undefined;
    if (readyGrace && readyGrace.owner.url !== url) clearTransportAttempt();
    reloadVideo.set(undefined);
    clearScrub();
    loaded.set(false);
    mediaError.set(false);
    sourceSizeUnreported.set(false);
  });

  function seek(sourceSeconds: number, scrubPhase?: "move" | "release", draftKeySeek?: number, sourceDisplaySeek?: number) {
    gapEntrySeek = undefined;
    playIntent = undefined;
    forgetGap();
    arrowRun = undefined;
    const sent = scrubSent;
    clearScrub();
    const t = clamp(sourceSeconds, 0, length);
    const draft = rendered(), target = draft ? toOutput(t) : t;
    // Only the last move of this gesture may satisfy release. A matching
    // thumb alone says nothing about whether a seek reached this player.
    if (scrubPhase === "release" && sent && paused() && !mediaError() &&
        sent.player === video && sent.url === src() && sent.draft === draft &&
        playhead() === t && sent.time === target) return;
    const remember = scrubPhase === "move" && paused() && !mediaError();
    paused.set(true);
    // A deleted frame has no output timestamp. Switch to the original so
    // users can still inspect a cut or restore content there.
    if (target === null) previewMode.set(false);
    playhead.set(t);
    if (video) {
      video.seek(draft && target !== null && draftKeySeek !== undefined ? draftKeySeek :
        !draft && sourceDisplaySeek !== undefined ? sourceDisplaySeek : target ?? t);
      if (remember && target !== null) scrubSent = { player:video, url:src(), draft, time:target };
    }
  }

  // If the pointer stops while held, catch up to its newest playable target.
  // Wait for a quiet interval so continuous movement keeps the original rate.
  function queueScrub(t: number, now: number) {
    if (queued) { queued.source = t; queued.moved = now; return; }
    const sent = scrubSent;
    scrubSent = undefined;
    const player = video, url = src(), draft = rendered(), model = project();
    if (!player || !url || mediaError()) return;
    const task = { timer: 0, source: t, moved: now };
    queued = task;
    const flush = () => {
      if (queued !== task) return;
      const time = Date.now(), age = time - task.moved;
      if (age >= 0 && age < scrubInterval) {
        task.timer = setTimeout(flush, scrubInterval - age);
        return;
      }
      queued = undefined;
      if (age < 0 || !paused() || mediaError() || project() !== model || playhead() !== task.source ||
          video !== player || src() !== url || rendered() !== draft) return;
      const target = draft ? toOutput(task.source) : task.source;
      if (target === null) return;
      if (sent?.player === player && sent.time === target && sent.draft === draft && sent.url === url) {
        scrubSent = sent; // The pointer returned to the last dispatched frame.
        return;
      }
      lastSeek = time;
      seek(task.source, "move");
    };
    task.timer = setTimeout(flush, scrubInterval);
  }

  // The thumb tracks every movement; coalesce decoder seeks while dragging.
  // A skipped move must always get its precise seek at release.
  let lastSeek = -Infinity;
  function scrub(t: number) {
    gapEntrySeek = undefined;
    forgetGap();
    arrowRun = undefined;
    // A gap has no draft time. Keep the last playable position until the
    // thumb leaves the gap; only releasing there should switch to Source.
    if (rendered() && toOutput(t) === null) {
      clearScrub();
      paused.set(true);
      return;
    }
    const now = Date.now();
    if (now - lastSeek >= scrubInterval || now < lastSeek) {
      lastSeek = now;
      seek(t, "move");
    } else {
      paused.set(true);
      playhead.set(clamp(t, 0, length));
      queueScrub(playhead(), now);
    }
  }

  function scrubGestureStart() {
    // The Slider release callback alone also runs on canceled Web gestures.
    scrubPointer = { owner: pendingSourceIntent(), from: playhead() };
    scrubIntent = undefined;
  }
  function moveSourceScrub(t: number) {
    if (webMedia && !scrubIntent) scrubIntent = scrubPointer ?
      { owner: scrubPointer.owner, from: scrubPointer.from } : { owner: pendingSourceIntent(), from: playhead() };
    scrub(t);
  }
  function finishSourceScrub(t: number) {
    const gesture = scrubPointer, intent = scrubIntent;
    scrubPointer = undefined;
    scrubIntent = undefined;
    if (intent && (!gesture || gesture.ended) &&
        Number.isFinite(t) && t >= 0 && t <= length && t !== intent.from && ownsSourceIntent(intent.owner))
      choseSourceTransport();
    seek(t, "release");
  }

  function seekFromTransportControl(seconds: number, draftKeySeek?: number) {
    const target = clamp(seconds, 0, length);
    // A toolbar move or a Stage arrow is as explicit as a completed Source scrub.
    // Do not claim an unchanged boundary or another player/render attempt.
    if (Number.isFinite(target) && target !== playhead() && pendingSourceIntent())
      choseSourceTransport();
    seek(target, undefined, draftKeySeek);
  }

  function jumpMotionSource(at:number,worstMs:number|null) {
    // Only the explicit reported Source packet inspection uses this hint.
    // Retain the logical source playhead and normal seek/mode behavior.
    // Mask guides use the logical source time, so do not move the
    // displayed picture across even a sub-millisecond mask boundary.
    const current: Project | undefined = props.project();
    const maskFree = current && (current.masks===undefined ||
      (Array.isArray(current.masks) && current.masks.length===0));
    const display = maskFree && webMedia && !rendered() && loaded() && !mediaError() &&
      !!sourceURL() && !props.exportUnavailable?.()
      ? sourceMotionDisplaySeek(at,worstMs,length) : undefined;
    seek(at,undefined,undefined,display);
  }

  // Numeric timecodes are in the currently visible player's clock.
  function nudge(delta: number) {
    const output = rendered() ? position() : null;
    if (webMedia && output !== null && props.draftProfile?.() === "motion60" &&
        motion60DisplaySeek(playhead(), output) !== undefined) {
      // An exact inverse-mapped Motion60 tick in [0, duration) admits an
      // independent frame-clock step, like Shift+Arrow on this Web draft.
      // Rebase, never carry a keyboard run across the button. Off-grid and
      // logical EOF anchors retain their existing seconds path.
      arrowRun = undefined;
      stepKeys(delta * 60, 60);
      arrowRun = undefined;
      return;
    }
    seekFromTransportControl(rendered() ? toSource((position() ?? 0) + delta) : playhead() + delta);
  }

  // Presentation-only dispatch for explicit Web Motion60 frame/cut controls.
  // Exact inverse source equality recognizes round-trip ULPs at a kept seam;
  // no time tolerance, logical position adjustment, or general seek snapping.
  function motion60DisplaySeek(sourceSeconds: number, outputSeconds: number) {
    const tick = Math.round(outputSeconds * 60);
    const at = tick / 60;
    return Number.isSafeInteger(tick * 1000) && outputSeconds >= 0 &&
      outputSeconds < duration() && at < duration() && toSource(at) === sourceSeconds
      ? Math.ceil(tick * 1000 / 60) / 1000 : undefined;
  }

  // Only an explicitly selected Motion Draft has a known 60 Hz rendered
  // clock. Source, standard Draft and the export preference keep 30 Hz steps.
  const keyStepHz = () => rendered() && props.draftProfile?.() === "motion60" ? 60 : 30;
  // Repeated source ↔ draft conversions can put a key step just before
  // a cut and turn the previous clip's rounding residue into a real edit.
  // Count steps from one unrounded anchor, resetting if the profile changes.
  function stepKeys(ticks: number, hz: number) {
    const draft = rendered();
    const run = arrowRun?.hz === hz ? arrowRun :
      { origin: draft ? position() ?? 0 : playhead(), source: playhead(), ticks: 0, hz };
    run.ticks += ticks;
    // Source and Motion Draft: combine integer ticks before dividing if
    // the origin was already exactly on that grid. No tolerance or snapping
    // of deliberately off-grid times. Standard Draft keeps its old path.
    const anchorTick = draft && hz !== 60 ? NaN : Math.round(run.origin * hz);
    const anchorAt = anchorTick / hz;
    // An exact Draft tick can round-trip through the source clock a few
    // ULPs away. Recognize it by exact equality of the stored source point
    // to that tick's inverse mapping; never use a time tolerance to snap.
    const exactAnchor = anchorAt === run.origin ||
      (draft && hz === 60 && anchorAt >= 0 && anchorAt <= duration() && toSource(anchorAt) === run.source);
    const targetTick = anchorTick + run.ticks;
    const t = exactAnchor && Number.isSafeInteger(targetTick)
      ? targetTick / hz : run.origin + run.ticks / hz;
    const next = run.ticks === 0 ? run.source : draft ? toSource(t) : t;
    // Web playback can represent a fractional-millisecond seek just before
    // the intended picture. For a source point exactly equal to an inverse-
    // mapped Motion Draft tick, ask for the first whole millisecond in that
    // picture (at most 2/3 ms later). This also handles roundoff when reversing
    // from an aligned end, without snapping the logical source/edit clock.
    // Keep distinct off-grid, native, clamped end and other media seeks on
    // their previous path, except the explicit Motion60 cut controls below.
    const draftKeySeek = webMedia && draft && hz === 60
      ? motion60DisplaySeek(next, t) : undefined;
    seekFromTransportControl(next, draftKeySeek);
    // seek clears the sequence. Never carry overshoot into the reverse step.
    if (t > 0 && t < (draft ? duration() : length) && rendered() === draft) arrowRun = run;
  }

  // Navigate strictly between retained starts, not discarded ends. Keep
  // that exact source coordinate for the edit clock. On confirmed Web
  // Motion60 only, use the same presentation rule as a frame key so the
  // fractional-ms cut seam cannot show the preceding retained picture.
  function jumpCut(forward: boolean) {
    const clips = segments(), time = playhead();
    let lo = 0, hi = clips.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (forward ? clips[mid].start <= time : clips[mid].start < time) lo = mid + 1;
      else hi = mid;
    }
    const target = clips[forward ? lo : lo - 1];
    if (target) {
      const t = webMedia && rendered() && props.draftProfile?.() === "motion60"
        ? toOutput(target.start) : null;
      seekFromTransportControl(target.start, t === null ? undefined : motion60DisplaySeek(target.start, t));
    }
  }

  function jump() {
    const value = timeInput().trim().replace(",", ".");
    const parts = value.split(":").map(Number);
    const time = parts.reduce((acc, part) => acc * 60 + part, 0);
    const draft = rendered(), limit = draft ? duration() : length;
    // A summed Draft duration may be a few ULPs short of the typed endpoint.
    // Bound only the excess, never round an in-range seek or relax Source.
    const slack = draft ? Math.min(4 * Number.EPSILON * limit, 5e-10) : 0;
    if (!/^(?:[0-9]+:){0,2}[0-9]+(?:[.][0-9]+)?$/.test(value) ||
        parts.slice(1).some(n => n >= 60) || time - limit > slack) {
      rejectedClock.set(draft ? limit : "source");
      return;
    }
    // A valid Source Go during an explicit Motion60 or return-to-Draft30
    // request chooses the original, like pressing Source. Preserve the
    // ordinary first/refresh Draft30 policy when no Motion Draft preceded it.
    if (!draft && awaitingRender && (wantedProfile === "motion60" || returningFromMotion)) choseSourceTransport();
    seek(draft ? toSource(Math.min(time, limit)) : time);
    rejectedClock.set(null);
    timeInput.set("");
  }

  function selectPlayerMode(toDraft: boolean) {
    // This guard belongs to the explicit selector, not mode() itself:
    // edits and intentional player changes still pause and clear transport.
    if (webMedia && video && src() && loaded() && !paused() &&
        !mediaError() && !busy() && !awaitingRender && !props.previewPending?.() &&
        !props.draftFailure?.() && !props.exportUnavailable?.() &&
        toDraft === previewMode() && toDraft === rendered()) return;
    mode(toDraft);
  }

  function mode(toDraft: boolean) {
    gapEntrySeek = undefined;
    const fromSource = toDraft && webMedia && !rendered() && loaded() && !mediaError() &&
      !!sourceURL() && !!previewURL() && props.draftProfile?.() === "motion60" &&
      !awaitingRender && !props.previewPending?.() && !props.draftFailure?.() && !props.exportUnavailable?.();
    forgetGap();
    clearScrub();
    arrowRun = undefined;
    playIntent = undefined;
    if (awaitingRender) chosePlayerDuringRender = true;
    paused.set(true);
    previewMode.set(toDraft);
    if (toDraft && position() === null) {
      // Match forward seeking at a cut: take the next kept scene, or the
      // draft endpoint for a removed tail. Do not rewind unrelated edits.
      const next = segments().find(s => s.start > playhead());
      playhead.set(next ? next.start : toSource(duration()));
      if (fromSource && next && rendered()) {
        const output = position();
        const display = output === null ? undefined : motion60DisplaySeek(next.start, output);
        // No promise of a new picture at a rounded-away tail. The logical
        // source playhead stays the exact retained start as before.
        if (display !== undefined)
          gapEntrySeek = { url: src(), instance: videoInstance(), model: project(), source: next.start, display };
      }
    }
    if (readyGrace) finishDraftReadiness();
  }

  const player = (current:()=>boolean=()=>true) => (
    <Video testID="player" ref={video} src={src()} paused={paused()} muted={muted()}
      progressUpdateInterval={progressInterval} style={{ flex: 1, objectFit: "contain" }}
      onLoad={(e) => {
        if(!current()) return;
        const entry = gapEntrySeek;
        gapEntrySeek = undefined;
        clearScrub();
        const sizeKnown = e.size.width > 0 && e.size.height > 0;
        if (webMedia) sourceSizeUnreported.set(!rendered() && !sizeKnown);
        loaded.set(true);
        mediaError.set(false);
        if (!rendered() && sizeKnown) rawRatio.set(e.size.width / e.size.height);
        const owned = entry && webMedia && rendered() && paused() &&
          props.draftProfile?.() === "motion60" && !props.previewPending?.() && !props.draftFailure?.() &&
          !props.exportUnavailable?.() && entry.url === src() && entry.instance === videoInstance() &&
          entry.model === project() && entry.source === playhead() &&
          motion60DisplaySeek(entry.source, position() ?? NaN) === entry.display;
        video?.seek(owned ? entry.display : rendered() ? position() ?? 0 : playhead());
      }}
      onProgress={(e) => {
        if (!current() || paused() || !Number.isFinite(e.currentTime)) return;
        playhead.set(rendered() ? toSource(e.currentTime) : clamp(e.currentTime, 0, length));
        const intent = playIntent;
        if (intent && ownsSourceIntent(intent.owner)) {
          // A pause can emit one last progress sample. Require actual advance
          // between two samples, not an accepted handler or a lone timestamp.
          if (intent.last !== undefined && e.currentTime > intent.last) {
            playIntent = undefined;
            choseSourceTransport();
          } else intent.last = e.currentTime;
        }
      }}
      onEnd={() => {
        if(!current()) return;
        gapEntrySeek = undefined;
        clearScrub();
        playIntent = undefined;
        paused.set(true);
        playhead.set(rendered() ? toSource(duration()) : length);
      }}
      onError={() => {
        if(!current()) return;
        gapEntrySeek = undefined;
        clearScrub();
        playIntent = undefined;
        if(webMedia) {
          loaded.set(false);
          sourceSizeUnreported.set(false);
        }
        mediaError.set(true);
        paused.set(true);
      }} />
  );

  function renderDraft(motion60=false) {
    gapEntrySeek = undefined;
    forgetGap();
    if (queued) clearScrub();
    clearTransportAttempt();
    returningFromMotion = !motion60 && !!previewURL() && props.draftProfile?.() === "motion60";
    if (webMedia && (motion60 || returningFromMotion)) transportAttempt = {};
    paused.set(true);
    refreshingDraft = rendered();
    chosePlayerDuringRender = false;
    awaitingRender = true;
    wantedProfile=motion60 ? "motion60" : "draft30";
    props.previewMedia?.(motion60 ? "motion60" : undefined);
  }

  function togglePlay() {
    gapEntrySeek = undefined;
    clearScrub();
    arrowRun = undefined;
    if (!src() || (webMedia && (mediaError() || restartingVideo()))) return;
    forgetGap();
    playIntent = undefined;
    if (paused()) {
      const owner = pendingSourceIntent(true);
      if (owner) playIntent = { owner };
      const at = rendered() ? position() ?? 0 : playhead();
      if (at >= (rendered() ? duration() : length) - 0.01) {
        playhead.set(rendered() ? toSource(0) : 0);
        video?.seek(0);
      }
    }
    const nextPaused = !paused();
    paused.set(nextPaused);
    if (nextPaused && readyGrace) finishDraftReadiness();
  }

  function commit(next: Project, saveKey?: SliderSaveKey) {
    if (busy()) { props.report("Wait until the current job finishes before editing."); return; }
    try {
      const valid = validateProject(next);
      mode(false);
      props.update(valid,saveKey);
    } catch (error) { props.report(String(error)); }
  }

  const historyPrompt = signal<{ stale: boolean; navigation?: true }>();
  cleanup(() => {
    const ticket = historyPrompt();
    if (ticket?.navigation) {
      ticket.stale = true;
      props.releaseCaptionNavigation?.(ticket);
    }
  });
  const zoomAdjustLocked = () => busy() || !!props.previewPending?.() || !!historyPrompt();
  const zoomGestureOwner = computed(() => {
    const edit = project(), index = selectedZoom(), target = edit.zooms?.[index];
    // Fresh on any project version, target, tab or lock transition. A zoom
    // index alone can point at a different clip after insertion or removal.
    return tab() === "Zoom" && !zoomAdjustLocked() && target ? { edit, index, target } : undefined;
  });
  effect(() => {
    const ticket = historyPrompt();
    if (!ticket) return;
    // Only watch while asking. Even a completed job or an edit that was
    // subsequently reverted invalidates this answer, as does unmounting.
    busy(); project(); tab(); selectedCaption(); captionInput(); start(); end();
    // A cue-navigation answer also belongs to this player and SRT draft.
    // Natural playback progress alone does not change modal ownership.
    if (ticket.navigation) {
      srt(); editingSrt(); importing(); pickingSrt(); rendered(); src(); props.previewPending?.();
      videoInstance(); props.draftProfile?.(); mediaError(); loaded();
    }
    return () => { ticket.stale = true; };
  });

  async function historyStep(back: boolean) {
    if (busy() || historyPrompt()) return;
    const current = history.current;
    const target = () => back ? history.undoTarget : history.redoTarget;
    const next = target();
    if (!next) return;
    const pending = captionInput().trim() !== (caption()?.text.trim() ?? "");
    // Large identical cue lists share frozen history snapshots.
    const conflict = pending && current.captions !== next.captions &&
      JSON.stringify(current.captions) !== JSON.stringify(next.captions);
    if (conflict) {
      const ticket = { stale: false };
      historyPrompt.set(ticket);
      try {
        const choice = await AlertDialog.show({
          title: "Discard unapplied caption changes?",
          description: (back ? "Undo" : "Redo") + " changes the saved captions. Stay to finish editing in Text.",
          closeOnEscape: true, closeOnBackdropPress: true,
          actions: [{ id: "stay", label: "Stay", role: "cancel" },
            { id: "discard", label: back ? "Discard and undo" : "Discard and redo", role: "destructive" }],
        });
        if (choice.action !== "discard" || ticket.stale || busy() ||
            history.current !== current || target() !== next) return;
      } catch {
        if (!ticket.stale) props.report("Couldn't confirm the caption change. Nothing was discarded.");
        return;
      } finally {
        historyPrompt.set(undefined);
      }
    }
    // A cut can disable Add/Update without changing a valid source range.
    const keepDraft = pending && !conflict &&
      current.screen === next.screen && current.duration === next.duration &&
      start() >= 0 && hasRange() && end() <= next.duration &&
      (selectedCaption() === -1 || !!next.captions?.[selectedCaption()]);
    if (back) history.undo(); else history.redo();
    batch(() => {
      selectedZoom.set(-1); selectedMask.set(-1); typedBox.set(false);
      hexInput.set("");
      if (!keepDraft) { selectedCaption.set(-1); captionInput.set(""); }
      commit(next);
      refresh();
    });
  }

  const ownsKeySave = (key: symbol) => props.sliderKeySave?.() === key;
  const appearanceKey = (key?: true | symbol) => typeof key === "symbol" ? key : undefined;
  function appearance(values: ProjectStyle, saveKey?: SliderSaveKey) {
    // Reapplying an effective value must not pause playback or retire the draft.
    const current = style();
    const keys = Object.keys(values) as (keyof ProjectStyle)[];
    if (keys.every(key => values[key] === current[key])) return;
    commit({ ...project(), style: { ...current, ...values } },saveKey);
  }
  const setRange = (a: number, b: number) => {
    if (queued) clearScrub();
    batch(() => { start.set(clamp(a, 0, length)); end.set(clamp(b, 0, length)); });
  };
  function markIn() {
    const t = playhead();
    if (t < length) setRange(t, t < end() ? end() : length);
  }
  function markOut() {
    const t = playhead();
    if (t > 0) setRange(t > start() ? start() : 0, t);
  }
  function edit(kind: "cut" | "trim" | "speed" | "split", rate = 1) {
    if (busy()) return;
    try {
      const p = project();
      // Do not discard a usable draft, move Range or schedule a save for an
      // unchanged timeline. The S shortcut shares the Split button's guard.
      if ((kind === "speed" && rate === actualRate()) ||
          (kind === "trim" && !keepsMediaOutside(p.segments, start(), end())) ||
          (kind === "split" && !canSplitAt(p.segments, playhead()))) return;
      const next = kind === "trim" ? trim(p, start(), end()) :
        kind === "cut" ? cut(p, start(), end()) : kind === "split" ? split(p, playhead()) :
          setSpeed(p, start(), end(), rate);
      commit(next);
      if (kind === "split") {
        const seg = next.segments.find(s => s.start === playhead());
        if (seg) setRange(seg.start, seg.end);
      } else if (kind === "cut" || kind === "trim") {
        setRange(next.segments[0].start, next.segments[next.segments.length - 1].end);
      }
    } catch (error) { props.report(String(error)); }
  }

  function focusZoom(index: number, time?: number) {
    const z = zooms()[index];
    tab.set("Zoom");
    mode(false);
    selectedZoom.set(z ? index : -1);
    if (z) setRange(z.start, z.end);
    if (time != null || z) seek(time ?? (z.start + z.end) / 2);
  }
  function updateZoom(values: Partial<Zoom>) {
    // Keep the selected player and saved Draft for an exact unchanged edit.
    const current = zoom();
    if (!current || (Object.keys(values) as (keyof Zoom)[]).every(key => values[key] === current[key])) return;
    const next = zooms().map((z, i) => i === selectedZoom() ? { ...z, ...values } : z);
    commit({ ...project(), zooms: next });
  }
  function insertZoom() {
    if (!hasSelectedMedia() || busy()) return;
    // Earlier entries win when multiple zooms overlap. Manual focus therefore
    // takes priority over an automatic zoom without destroying the latter.
    commit({ ...project(), zooms: [{ ...selection(), x: 0.5, y: 0.5, scale: 1.75 }, ...zooms()] });
    focusZoom(0);
  }
  function maskDefaults(k: MaskKind) {
    kind.set(k);
    maskColor.set(k === "highlight" ? MASK_DEFAULTS.highlight : MASK_DEFAULTS.solid);
    strength.set(MASK_DEFAULTS.strength);
  }
  function selectMask(index: number, time?: number) {
    tab.set("Mask");
    mode(false);
    const m = masks()[index];
    selectedMask.set(m ? index : -1);
    typedBox.set(false);
    if (m) {
      setRange(m.start, m.end);
      maskValues.set(maskFields(m));
      maskDefaults(m.kind);
      strength.set(m.strength ?? MASK_DEFAULTS.strength);
      if (m.color) maskColor.set(m.color);
    } else {
      maskValues.set(["25", "25", "50", "20"]);
      maskDefaults("solid");
    }
    if (time != null || m) seek(time ?? m.start);
  }
  const formArea = computed((): Area | null => {
    const m = mask();
    // A displayed percentage may be rounded. Preserve every original bit
    // when only changing color, blur intensity or category on a tracked box.
    if (m && maskFields(m).every((value, i) => value === maskValues()[i])) {
      return { x:m.x, y:m.y, width:m.width, height:m.height };
    }
    const fields = maskValues().map(v => v.trim().replace(",", "."));
    if (!fields.every(v => /^(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(v))) return null;
    const [x, y, w, h] = fields.map(n => Math.round(Number(n) * 100));
    if (w < 1 || h < 1 || x + w > 10000 || y + h > 10000) return null;
    return { x:x/10000, y:y/10000, width:Math.min(1-x/10000,w/10000), height:Math.min(1-y/10000,h/10000) };
  });
  const motionDirty = computed(() => {
    const m = mask(), area = formArea();
    return !!m && (!area || area.x !== m.x || area.y !== m.y || area.width !== m.width ||
      area.height !== m.height || start() !== m.start || end() !== m.end);
  });
  const dirtyMask = computed(() => {
    const m = mask();
    if (!m) return false;
    const fallback = m.kind === "highlight" ? MASK_DEFAULTS.highlight : MASK_DEFAULTS.solid;
    return motionDirty() || kind() !== m.kind ||
      (m.kind !== "solid" && strength() !== (m.strength ?? MASK_DEFAULTS.strength)) ||
      (m.kind !== "blur" && maskColor().toUpperCase() !== (m.color ?? fallback).toUpperCase());
  });
  // A typed box is not in the project until Add/Update. Never silently
  // render an old redaction; a timeline selection alone is not a form edit.
  const staged = computed(() => mask() ? dirtyMask() && (typedBox() ||
    kind() !== mask()?.kind || strength() !== (mask()?.strength ?? MASK_DEFAULTS.strength)) : typedBox());
  const motionBlocker = computed(() => {
    const m = mask();
    if (!m || !props.trackMask) return "Save a box on the source video first.";
    if (dirtyMask()) return "Update the mask to apply your changes first.";
    if (rendered()) return "Switch to Source and check alignment before tracking.";
    if (!sourceURL() || mediaError()) return "Open a playable source video before tracking.";
    if (m.end - m.start > MAX_TRACK_SECONDS) return "Shorten this mask to " + MAX_TRACK_SECONDS + " s or less.";
    if (!m.tracking && nTracks() >= MAX_TRACKED_MASKS) return "Remove a motion path first. Limit: " + MAX_TRACKED_MASKS + ".";
    if (!inSpan(m, playhead())) return "Move the playhead inside the selected mask.";
    return "";
  });
  function startTracking() {
    const m = mask();
    if (!m || busy() || m.tracking || motionBlocker()) return;
    // Pass the raw source timestamp, never an edited player's clock. The
    // original box must match the actual reference frame chosen by the user.
    paused.set(true);
    props.trackMask(selectedMask(), playhead());
  }
  function clearTracking() {
    const m = mask();
    if (!m?.tracking || busy()) return;
    const i = selectedMask(), t = playhead();
    // A static box can be reseeded at the selected image; during a gap use
    // the original geometry, never the full-frame fallback.
    const area = maskPositionAt(m, t) ?? { x:m.x, y:m.y, width:m.width, height:m.height };
    const next = updateMask(project(), i, { ...area, tracking:undefined });
    commit(next);
    selectMask(i, inSpan(m, t) ? t : m.start);
  }
  function reviewGap(onlySelected: boolean) {
    const list = onlySelected ? maskGaps() : gaps();
    if (!list.length) return;
    const { masks, segments } = project();
    const cursor = reviewedGap;
    const previous = !onlySelected && cursor && cursor.masks === masks && cursor.segments === segments
      ? cursor.item : undefined;
    // A long warning's midpoint can pass a shorter warning's start.
    // Consecutive global Review actions follow identity, not that midpoint.
    const i = previous ? list.findIndex(g => g.index === previous.index &&
      g.start === previous.start && g.end === previous.end && g.kind === previous.kind) : -1;
    const item = i >= 0 ? list[(i + 1) % list.length] : list.find(g => g.start > playhead()) ?? list[0];
    selectMask(item.index, (item.start + item.end) / 2);
    // mode/seek cleared the previous intent. Per-mask Inspect never rearms it.
    if (!onlySelected) reviewedGap = { item, masks, segments };
  }

  function saveMask(box: Area | null) {
    if (busy() || !box || !hasSelectedMedia()) {
      props.report("Choose a valid rectangle and a range containing video.");
      return;
    }
    if (kind() !== "blur" && !/^#[0-9A-Fa-f]{6}$/.test(maskColor())) {
      props.report("Use a six-digit mask color, e.g. #111827.");
      return;
    }
    const entry: Mask = { ...selection(), ...box, kind:kind(), strength:strength(),
      color: kind() === "blur" ? undefined : maskColor().toUpperCase() };
    const i = mask() ? selectedMask() : masks().length;
    try {
      const next = mask() ? updateMask(project(), i, entry) : addMask(project(), entry);
      commit(next);
      const t = playhead();
      selectMask(i, inSpan(entry, t) ? t : entry.start);
    } catch (e) { props.report(String(e)); }
  }
  function deleteMask() {
    if (!mask() || busy()) return;
    commit(removeMask(project(), selectedMask()));
    selectMask(-1);
  }

  function focusCaption(index: number, time?: number) {
    const c = captions()[index];
    tab.set("Text");
    // A second click in the same cue (or empty lane while composing a
    // new cue) seeks, but must not reload the text over a local edit.
    if (time == null || index !== selectedCaption()) captionInput.set(c?.text || "");
    selectedCaption.set(c ? index : -1);
    if (c) setRange(c.start, c.end);
    if (time != null) seekFromTransportControl(time);
    else if (c) seek(c.start);
  }
  async function navigateCaption(index: number, time?: number) {
    // Only user navigation asks. The explicit Add/Update/Delete and the
    // internal focus after a confirmed write keep their existing behavior.
    if (historyPrompt()) return;
    const from = selectedCaption(), current = caption(), typed = captionInput();
    const replaces = time == null || index !== from;
    if (!replaces || typed.trim() === (current?.text.trim() ?? "")) {
      focusCaption(index, time); return;
    }
    // A competing import request must not silently consume a pending edit
    // merely because this selection was intercepted before it could change.
    // Its own pre-dispatch guard and after-dispatch reconciliation remain.
    const importingNow = importing(), pickingNow = pickingSrt();
    if (importingNow) { importingNow.stale = true; return; }
    if (pickingNow) { pickingNow.stale = true; return; }
    if (busy() || props.previewPending?.()) return;
    const origin = project(), target = captions()[index], panel = tab();
    const a = start(), b = end(), srtText = srt(), srtOpen = editingSrt();
    const edited = rendered(), media = src(), instance = videoInstance();
    const profile = props.draftProfile?.(), error = mediaError(), ready = loaded();
    const ticket = { stale: false, navigation: true as const };
    // The shell's Mod+O can otherwise reach its own leave dialog even
    // while the platform hosts this one. Acquire before showing it.
    if (props.holdCaptionNavigation && !props.holdCaptionNavigation(ticket)) return;
    historyPrompt.set(ticket);
    try {
      const choice = await AlertDialog.show({
        title: "Discard unapplied caption changes?",
        description: "Stay to finish editing in Text. Switching leaves saved captions unchanged.",
        closeOnEscape: true, closeOnBackdropPress: true,
        actions: [{ id: "stay", label: "Stay", role: "cancel" },
          { id: "discard", label: "Discard and switch", role: "destructive" }],
      });
      if (choice.action !== "discard" || historyPrompt() !== ticket || ticket.stale ||
          busy() || props.previewPending?.() || importing() || pickingSrt() ||
          project() !== origin || captions()[index] !== target || selectedCaption() !== from ||
          caption() !== current || captionInput() !== typed || tab() !== panel ||
          start() !== a || end() !== b || srt() !== srtText || editingSrt() !== srtOpen ||
          rendered() !== edited || src() !== media || videoInstance() !== instance ||
          props.draftProfile?.() !== profile || mediaError() !== error || loaded() !== ready) return;
      focusCaption(index, time);
    } catch {
      if (!ticket.stale) props.report("Couldn't confirm the caption change. Nothing was discarded.");
    } finally {
      if (historyPrompt() === ticket) historyPrompt.set(undefined);
      props.releaseCaptionNavigation?.(ticket);
    }
  }
  const importing = signal<{ stale: boolean }>();
  effect(() => {
    const ticket = importing();
    if (!ticket) return;
    // Only the edit and SRT visible at confirmation may be replaced.
    selectedCaption(); captionInput(); srt(); start(); end(); tab(); editingSrt();
    return () => { ticket.stale = true; };
  });
  cleanup(() => importing.set(undefined));
  async function importCaptions() {
    const input = srt();
    if (busy() || importing() || historyPrompt() || !srtDraft()) return;
    const prior = captions(), ticket = { stale: false };
    importing.set(ticket);
    try {
      const result = await props.importSRT(input, () => importing() === ticket && !ticket.stale);
      if (importing() !== ticket || result !== project()) return;
      // A new draft can arrive even after dispatch. Don't attach it to
      // a different imported cue at the same index, or move its range.
      const changed = captionInput() !== prior[selectedCaption()]?.text;
      batch(() => {
        selectedCaption.set(-1);
        if (prior.length && !(ticket.stale && changed)) captionInput.set("");
        // Clear only the text this project confirmed, not edits made in flight.
        if (srt() === input) {
          srt.set("");
          pickerMessage.set("");
        }
      });
    } finally {
      if (importing() === ticket) importing.set(undefined);
    }
  }

  // Only stage text on Web. Picking never writes captions or a project.
  const webSrtPicker=platform.name==="web" && typeof Picker.pickFiles==="function";
  const pickingSrt=signal<{ stale:boolean }>();
  const pickerMessage=signal("");
  effect(()=>{
    const ticket=pickingSrt();
    if(!ticket) return;
    tab(); srt(); editingSrt(); project(); busy(); importing(); historyPrompt();
    return ()=>{ticket.stale=true;};
  });
  cleanup(()=>pickingSrt.set(undefined));
  function canPickSrt() {
    return webSrtPicker && !!props.importSRT && !busy() && !pickingSrt() &&
      !srt().length && !importing() && !historyPrompt() && tab()==="Text";
  }
  async function pickSrt() {
    if(!canPickSrt()) return;
    const ticket={stale:false}, origin=project();
    const current=()=>pickingSrt()===ticket && !ticket.stale && project()===origin &&
      tab()==="Text" && !srt().length && !busy() && !importing() && !historyPrompt();
    pickingSrt.set(ticket);
    pickerMessage.set("");
    try {
      const files=await Picker.pickFiles(SRT_PICK_OPTIONS);
      if(!current()) return;
      const content=await decodeSelectedSrt(files);
      if(content===null || !current()) return;
      batch(()=>{
        pickingSrt.set(undefined);
        srt.set(content);
        editingSrt.set(true);
        pickerMessage.set("File loaded. Review it before importing.");
      });
    } catch(error) {
      if(current()) pickerMessage.set(error instanceof SrtFileError ? error.message : "Could not open the SRT file. You can still paste SRT.");
    } finally {
      if(pickingSrt()===ticket) pickingSrt.set(undefined);
    }
  }

  function saveCaption() {
    const text = captionInput().trim();
    if (!text || !hasSelectedMedia() || busy()) return;
    const entry = { ...selection(), text };
    const current = caption();
    // A canonical, already ordered cue can be reapplied without retiring
    // usable media, scheduling a duplicate save or seeking to its start.
    // Keep the original replacement/sort path for noncanonical legacy cues.
    if (current && current.start === entry.start && current.end === entry.end &&
        current.text === text && Object.keys(current).length === 3 &&
        Object.keys(current).every(key => key === "start" || key === "end" || key === "text") &&
        captions().every((cue, i, list) => i === 0 || list[i - 1].start <= cue.start)) {
      captionInput.set(text);
      return;
    }
    const list = [...captions()];
    if (current) list[selectedCaption()] = entry;
    else list.push(entry);
    list.sort((a, b) => a.start - b.start);
    commit({ ...project(), captions: list });
    focusCaption(list.indexOf(entry));
  }
  function useColor() {
    if (busy()) return;
    const color = hexInput().trim();
    if (/^#[a-f\d]{6}$/i.test(color)) {
      appearance({ background: color.toUpperCase() });
      hexInput.set("");
    } else props.report("Enter a six-digit color such as #315670.");
  }
  function exportVideo(kind: "mp4" | "gif") {
    paused.set(true);
    props.exportMedia(kind);
  }

  const ratio = computed(() => {
    const [w, h] = style().aspect.split(":").map(Number);
    return w > 0 && h > 0 ? w / h : rawRatio();
  });
  const canvas = computed(() => fit(frame().width, frame().height, ratio()));
  const guideBackground = computed(() => {
    const {background, backgroundGradient} = style();
    if (rendered() || !backgroundGradient) return "none";
    let angle = FRAME_GUIDE_ANGLE;
    if (webMedia) {
      const {width, height} = canvas();
      angle = webFrameGuideAngle(width, height);
    }
    return "linear-gradient(" + angle + "deg, " + background + " 0%, " + backgroundGradient + " 100%)";
  });
  const sourceSize = computed(() => {
    if (rendered()) return canvas();
    const fraction = 1 - 2 * style().padding;
    return fit(canvas().width * fraction, canvas().height * fraction, rawRatio());
  });
  const corner = () => rendered() ? 0 : Math.round(style().cornerRadius * Math.min(canvas().height, canvas().width) / 720);
  const zoomEdit = () => tab() === "Zoom" && !!zoom() && !rendered();
  const captionPreview = computed(() => buildCaptionPreview(captions()));
  const captionAtTime = computed(() => rendered() ? "" : captionPreview()(playhead()));

  function hotkey(e: any) {
    // Native text fields handle their own editing; NSH does not bubble typing.
    if (e.modifiers?.platform || e.modifiers?.control) {
      if (!e.modifiers.alt && !(e.modifiers.platform && e.modifiers.control) &&
          e.key.toLowerCase() === "z" && !e.repeat) historyStep(!e.modifiers.shift);
      return;
    }
    if (e.modifiers?.alt) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      const hz = keyStepHz();
      stepKeys((e.key === "ArrowLeft" ? -1 : 1) * (e.modifiers?.shift ? hz : 1), hz);
    } else if (!e.repeat) {
      switch (e.key.toLowerCase()) {
        case "i": markIn(); break;
        case "o": markOut(); break;
        case "s": edit("split"); break;
        case " ": togglePlay(); break;
      }
    }
  }

  return (
    <View testID="editor" style={{ ...row, alignItems: "stretch", flex: 1, minHeight: 0, gap: 0, backgroundColor: C.page }}>
      <View style={{ flex: 1, minWidth: 0, minHeight: 0 }}>
        <View style={{ ...row, paddingHorizontal: 15, height: 47 }}>
          <Action label="Source" id="source" selected={!rendered()} small run={() => selectPlayerMode(false)} />
          <Action label={props.draftProfile?.()==="motion60" ? "Draft 60" : "Draft"} id="draft" disabled={!previewURL() || !!props.previewPending?.()} selected={rendered()} small run={() => selectPlayerMode(true)} />
          <View style={{ flex: 1 }} />
          {/* Typed Go follows the selected player's clock, while the timeline stays in source time. */}
          <View style={{ width: 104, gap: 1 }}>
            <Text testID="timecode-context" accessibilityElementsHidden
              style={{ color: C.quiet, fontSize: 11, lineHeight: 12, numberOfLines: 1 }}>
              {rendered() ? "Edited time" : "Source time"}
            </Text>
            <Input testID="timecode" accessibilityLabel={rendered() ? "Go to edited time" : "Go to source time"}
              autoCorrect={false} autoCapitalize="none"
              placeholder="mm:ss.sss" selectTextOnFocus maxLength={15}
              accessibilityState={{ invalid: !!timeWarning() }} accessibilityDescription={timeWarning() || undefined}
              value={timeInput()} onChange={({ value }) => { rejectedClock.set(null); timeInput.set(value); }} onSubmit={jump}
              style={{ ...field, borderColor: timeWarning() ? C.warm : C.line, height: 27, width: 104, fontSize: 11, fontFamily: "monospace", paddingVertical: 3 }} />
          </View>
          <Action label="Go" id="jump" returnFocus={focusStage} small disabled={!timeInput().trim()} run={jump} />
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text testID="time-warning" accessibilityLiveRegion="polite"
              style={{ color: C.warm, fontSize: 11, lineHeight: 13, numberOfLines: 3 }}>{timeWarning()}</Text>
          </View>
          <Action label="Undo" id="undo" returnFocus={focusStage} small disabled={!undoable() || busy()} run={() => historyStep(true)} />
          <Action label="Redo" id="redo" returnFocus={focusStage} small disabled={!redoable() || busy()} run={() => historyStep(false)} />
          <Action id="render-preview" returnFocus={focusStage} label={props.draftProfile?.()==="motion60" ? "Render Draft 30" : previewURL() ? "Refresh draft" : "Render preview"}
            disabled={busy() || staged() || !props.previewMedia} run={()=>renderDraft()} />
        </View>

        {/* The raw player shows framing and caption guides. Only the rendered
            video includes edits to timing, focus, pointer, camera and mix. */}
        <View testID="stage" ref={stage} focusable captureKeys={historyKeys()} onKeyDown={hotkey}
          onLayout={({ bounds }) => frame.set({ width: Math.max(1, bounds.size.width - 32), height: Math.max(1, bounds.size.height - 8) })}
          style={{ flex: 1, minHeight: 0, alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
          <View style={{
            ...canvas(), backgroundColor: rendered() ? "#000000" : style().background,
            backgroundImage: guideBackground(),
            alignItems: "center", justifyContent: "center", overflow: "hidden", borderRadius: 5,
          }}>
            <If when={!!src()} else={<Hint text="No local video source available." />}>
              <View style={{ ...sourceSize(), borderRadius: corner(), overflow: "hidden", backgroundColor: "#07080a",
                boxShadow: !rendered() && style().shadow ? "0 5px 14px #07080a55" : "none" }}>
                <If when={webMedia} else={webMedia ? null : player()}>
                  <Each of={[videoInstance()]}>{(entry)=>{
                    const instance=entry();
                    return player(()=>videoInstance()===instance);
                  }}</Each>
                </If>
                {/* The Stage handles Space on keydown. On this focused Web pressable,
                    consume the same plain or exact Shift+Space stroke before the host also activates
                    onPress at release. Keep Enter, pointer and Zoom/native behavior. */}
                <View testID="focus-canvas" focusable={!webMedia || !zoomEdit()}
                  captureKeys={webMedia && !zoomEdit() ? ["space", "shift+space"] : undefined} onPress={(e) => {
                  if (zoomEdit()) {
                    // Keyboard activation has no pointer position. Do not
                    // save a fabricated top-left point on the Web canvas.
                    if (webMedia && e.clickCount === 0) return;
                    updateZoom({
                      x: rounded(clamp(e.position.x / sourceSize().width, 0, 1)),
                      y: rounded(clamp(e.position.y / sourceSize().height, 0, 1)),
                    });
                  } else togglePlay();
                }} style={{ position: "absolute", left: 0, right: 0, top: 0, bottom: 0, cursor: zoomEdit() ? "crosshair" : "pointer" }}>
                  <If when={zoomEdit()}>
                    <View style={{
                      position: "absolute", pointerEvents: "none",
                      left: pct(zoom()?.x ?? 0.5), top: pct(zoom()?.y ?? 0.5),
                      marginLeft: -11, marginTop: -11, width: 22, height: 22,
                      borderWidth: 2, borderColor: "#ffffff", borderRadius: 11,
                      backgroundColor: "#ff7357be", alignItems: "center", justifyContent: "center",
                    }}>
                      <View style={{ width: 4, height: 4, borderRadius: 2, backgroundColor: "#ffffff" }} />
                    </View>
                  </If>
                </View>
                <If when={!rendered() && style().borderWidth > 0}>
                  <View style={{ position: "absolute", top: 0, bottom: 0, left: 0, right: 0,
                    borderRadius: corner(), borderWidth: Math.max(1, Math.round(style().borderWidth * Math.min(canvas().height, canvas().width) / 720)),
                    borderColor: style().borderColor, pointerEvents: "none" }} />
                </If>
                <If when={!rendered() && maskTrack()}>
                  <MaskOverlay editable={tab() === "Mask" && !busy() && !atLimit()} visible={activeMasks()}
                    begin={() => paused.set(true)} finish={saveMask} />
                </If>
              </View>
            </If>
            <If when={!rendered() && activeMasks().some(item => item.lost)}>
              <View testID="lost-screen" style={{ position:"absolute", backgroundColor:"#000000", borderRadius:6,
                alignItems:"center", padding:9, pointerEvents:"none", maxWidth:"90%" }}>
                <Text style={{ color:C.amber, fontSize:12, fontWeight:"600", textAlign:"center" }}>Tracking lost · screen hidden</Text>
              </View>
            </If>
            <If when={!rendered() && !!captionAtTime()}>
              <View style={{ position: "absolute", bottom: "7%", maxWidth: "88%", paddingHorizontal: 10, paddingVertical: 6,
                borderRadius: 5, backgroundColor: "#0b0c10dc", pointerEvents: "none" }}>
                <Text style={{ textAlign: "center", color: "#ffffff", fontSize: 14, fontWeight: "600", numberOfLines: 3 }}>{captionAtTime()}</Text>
              </View>
            </If>
            <If when={mediaError()}>
              <View style={{ position: "absolute", padding: 12, gap: 6, backgroundColor: C.field, borderRadius: 8, maxWidth: "84%" }}>
                <Hint text={!webMedia ? "This video could not play. Try a new preview or export an MP4." :
                  props.exportUnavailable?.() ? "Video unavailable. Wait for the recorder to reconnect." : "This video could not play."} />
                <If when={webMedia && !props.exportUnavailable?.() && !!src()}>
                  <Action id="reload-video" label="Reload video" returnFocus={focusStage} disabled={!mediaError() || !canReloadVideo()} run={retryVideo} />
                </If>
              </View>
            </If>
          </View>
        </View>
        <If when={!!sourcePictureNote()}>
          <View style={{ paddingHorizontal: 16, paddingVertical: 4 }}>
            <Text testID="source-picture-note" accessibilityLiveRegion="polite"
              style={{ color: C.warm, fontSize: 12, lineHeight: 16, textAlign: "center" }}>{sourcePictureNote()}</Text>
          </View>
        </If>

        <View style={{ ...row, paddingHorizontal: 16, height: 53 }}>
          <Action id="prev-cut" returnFocus={focusStage} label="Prev cut" hint="Previous clip start" small
            disabled={prevCutDisabled()} run={() => jumpCut(false)} />
          <Action id="back" hint="Back one second" label="−1 s" run={() => nudge(-1)} small />
          <Action id="play" label={paused() ? "Play" : "Pause"} disabled={!src() || mediaError() || restartingVideo()} run={togglePlay} />
          <Action id="forward" hint="Forward one second" label="+1 s" run={() => nudge(1)} small />
          <Action id="next-cut" returnFocus={focusStage} label="Next cut" hint="Next clip start" small
            disabled={nextCutDisabled()} run={() => jumpCut(true)} />
          <Text style={{ ...mono, color: C.label, marginLeft: 6 }}>
            {clock(rendered() ? position() ?? 0 : playhead()) + " / " + clock(rendered() ? duration() : length)}
          </Text>
          <View style={{ flex: 1 }} />
          <Text style={{ color: !rendered() && masks().length ? C.warm : C.quiet, fontSize: 11 }}>
            {rendered() ? "Rendered draft" : masks().length ? "Source · mask guides only" : "Source · frame guide"}
          </Text>
          <Action id="mute-player" label={muted() ? "Unmute" : "Mute"} selected={muted()} run={() => muted.set(!muted())} small />
        </View>

        <View testID="timeline" style={{ paddingHorizontal: 15, paddingVertical: 12, gap: 8, backgroundColor: C.panel, borderTopWidth: 1, borderColor: C.line }}>
          <View style={{ ...row, gap: 7 }}>
            <Action label="In" id="mark-in" small run={markIn} disabled={markInDisabled()} />
            <Action label="Out" id="mark-out" small run={markOut} disabled={markOutDisabled()} />
            <Text style={{ ...mono, color: C.warm }}>{describe(start(), end())}</Text>
            <Action label="All" id="select-all" small tone="quiet" run={() => setRange(0, length)} />
            <View style={{ flex: 1 }} />
            <Action label="Split" id="split" returnFocus={focusStage} small disabled={splitDisabled()}
              run={() => edit("split")} />
            <Action label="Trim" id="trim" small disabled={busy() || !hasSelectedMedia()} run={() => edit("trim")} />
            <Action label="Cut" id="cut" returnFocus={focusStage} small tone="danger" disabled={busy() || !hasSelectedMedia() ||
              !keepsMediaOutside(segments(), start(), end())} run={() => edit("cut")} />
          </View>
          <View style={{ ...row, alignItems: "stretch", gap: 10 }}>
            <View style={{ width: 48, gap: 4 }}>
              <Text style={{ ...mono, height: 16 }}>TIME</Text>
              <Text style={{ ...mono, height: 24, lineHeight: 24, color: C.blue }}>Video</Text>
              <Text style={{ ...mono, height: 24, lineHeight: 24, color: C.lavender }}>Zoom</Text>
              <Text style={{ ...mono, height: 24, lineHeight: 24, color: C.amber }}>Text</Text>
              <If when={maskTrack()}><Text style={{ ...mono, height: 24, lineHeight: 24, color: "#71dfbe" }}>Mask</Text></If>
            </View>
            <View style={{ flex: 1, minWidth: 0, gap: 4 }}>
              <View style={{ ...row, height: 16, justifyContent: "space-between" }}>
                <Each of={markers}>{(fraction) =>
                  <Text style={{ ...mono, fontSize: 10 }}>{clock(length * fraction(), length < 8)}</Text>
                }</Each>
              </View>
              <Lane id="clips" clips={project().segments} selected={picked()} length={length} tint={C.blue}
                seek={(t, index) => {
                  seekFromTransportControl(t);
                  const s = project().segments[index];
                  if (s && project().segments.length > 1) setRange(s.start, s.end);
                }} />
              <Lane id="zooms" clips={zooms()} selected={selectedZoom()} length={length} tint={C.lavender}
                seek={(t, i) => focusZoom(i, t)} />
              <Lane id="captions" compactOverlaps clips={captions()} selected={selectedCaption()} length={length} tint={C.amber}
                seek={(t, i) => { void navigateCaption(i, t); }} />
              <If when={maskTrack()}>
                <Lane id="masks" clips={masks()} selected={selectedMask()} length={length} tint="#71dfbe"
                  seek={(t, i) => selectMask(i, t)} />
              </If>
              <View style={{ position: "absolute", top: 17, bottom: 0, left: pct(start() / length), width: pct((end() - start()) / length),
                pointerEvents: "none", backgroundColor: "#ff735710", borderLeftWidth: 1, borderRightWidth: 1, borderColor: "#ff7357ad" }} />
              <View style={{ position: "absolute", top: 14, bottom: 0, left: pct(playhead() / length),
                marginLeft: -1, width: 2, backgroundColor: "#ffffff", pointerEvents: "none" }}>
                <View style={{ marginLeft: -3, width: 8, height: 7, borderRadius: 2, backgroundColor: "#ffffff" }} />
              </View>
            </View>
          </View>
          <View style={{ ...row, gap: 10 }}
            onTouchStartCapture={webMedia ? scrubGestureStart : undefined}
            onTouchEndCapture={webMedia ? (() => {
              if (!scrubIntent) scrubPointer = undefined;
              else if (scrubPointer) scrubPointer.ended = true;
            }) : undefined}
            onTouchCancelCapture={webMedia ? (() => { scrubPointer = undefined; scrubIntent = undefined; }) : undefined}>
            <Text style={{ ...mono, width: 48 }}>Seek</Text>
            <Slider {...track} testID="scrubber" accessibilityLabel="Source playhead"
              value={playhead()} min={0} max={length} step={0} onChange={(e) => {
                if (typeof e.value === "number") moveSourceScrub(e.value);
              }} onChangeEnd={(e) => { if (typeof e.value === "number") finishSourceScrub(e.value); }} />
          </View>
          <View style={{ ...row, gap: 10 }}>
            <Text style={{ ...mono, width: 48 }}>Range</Text>
            <Slider {...track} testID="range" startAccessibilityLabel="In point" accessibilityLabel="Out point"
              value={[start(), end()]} min={0} max={length} step={0} onChange={({ value }) => {
                if (Array.isArray(value)) setRange(value[0], value[1]);
              }} />
          </View>
          <View style={{ ...row, gap: 5 }}>
            <Text style={{ ...mono, width: 53 }}>Speed</Text>
            <Each of={speeds}>{(rate) => <Action id={"speed-" + rate()} small label={rate() + "×"} selected={actualRate() === rate()}
              disabled={busy() || !hasSelectedMedia()} run={() => edit("speed", rate())} />}</Each>
            <View testID="range-speed-state" role="group" accessibilityLabel={speedContext().label}
              style={{ flex: 1, minWidth: 0 }}>
              <Text accessibilityElementsHidden
                style={{ numberOfLines: 1, fontSize: 11, color: C.label }}>{speedContext().text}</Text>
            </View>
            <Text style={{ ...mono, color: C.label }}>{"Export  " + clock(duration())}</Text>
          </View>
        </View>
      </View>

      <View testID="inspector" style={{ width: 292, backgroundColor: C.panel, borderLeftWidth: 1, borderColor: C.line }}>
        <View style={{ ...row, paddingHorizontal: 12, height: 49, gap: 3 }}>
          <Each of={props.motionIdentity?.() ? motionTabs : tabs}>{(name) => (
            <Action id={"tab-" + name()} label={name()} selected={tab() === name()} grow tone="quiet" small tight={!!props.motionIdentity?.()}
              run={() => { forgetGap(); tab.set(name()); if (name() === "Mask") mode(false); }} />
          )}</Each>
        </View>
        <Rule />
        <Scroll testID="inspector-scroll" style={{ flex: 1 }} contentStyle={{ padding: 16, gap: 18 }}>
          <If when={tab() === "Motion" && !!props.motionIdentity?.()}>
            <SourceMotion source={()=>!rendered()} available={()=>!busy() && !!sourceURL() && !props.exportUnavailable?.()}
              identity={props.motionIdentity} range={()=>[start(),end()]} run={props.checkMotion} jump={jumpMotionSource} />
            <If when={!!props.motionDraftSupported?.()}>
              <Section title="Edited motion" note="Draft only">
                <Hint text="Render the edit at 60 fps and standard Draft size. Slower than the regular draft; does not change recording or export." />
                <Hint text={keyStepHz() === 60
                  ? "Focus the player: Left/Right steps 1 frame (1/60 s), Shift + arrow steps 1 s."
                  : "Open Draft 60 to use 1-frame arrow steps. Source and Draft 30 keep 1/30 s steps."} />
                <Action id="render-motion-draft" label="Render Draft · 60 fps" grow
                  disabled={busy() || staged() || !!props.exportUnavailable?.() || props.draftProfile?.()==="motion60"}
                  run={()=>renderDraft(true)} />
              </Section>
            </If>
          </If>
          <If when={tab() === "Frame"}>
            <Section title="Canvas" note={style().aspect}>
              <View style={{ ...row, flexWrap: "wrap" }}>
                <Each of={aspects}>{(ratio) => (
                  <View style={{ width: 81 }}>
                    <Action id={"aspect-" + ratio()} label={ratio() === "source" ? "Original" : ratio()}
                      disabled={busy()} selected={style().aspect === ratio()} run={() => appearance({ aspect: ratio() })} />
                  </View>
                )}</Each>
              </View>
            </Section>
            <Rule />
            <Section title="Background">
              <View style={{ ...row, justifyContent: "space-between" }}>
                <Each of={swatches}>{(color) => (
                  <View role="button" testID={"swatch-" + color().slice(1)} accessibilityLabel={"Use " + color()}
                    disabled={busy()} focusVisibleStyle={ring} hoverStyle={{ opacity: 0.78 }} onPress={() => {
                      if (busy()) return;
                      appearance({ background: color() }); hexInput.set("");
                    }} style={{
                      cursor: busy() ? "default" : "pointer", opacity: busy() ? 0.4 : undefined,
                      width: 36, height: 32, borderRadius: 8, backgroundColor: color(),
                      borderColor: style().background.toUpperCase() === color() ? C.label : C.mid,
                      borderWidth: style().background.toUpperCase() === color() ? 2 : 1,
                    }} />
                )}</Each>
              </View>
              <View style={row}>
                <Input testID="hex" style={{ ...field, flex: 1 }} placeholder={style().background}
                  autoCorrect={false} autoCapitalize="none" maxLength={7} value={hexInput()}
                  onChange={({ value }) => hexInput.set(value)} onSubmit={useColor} />
                <Action label="Apply" id="set-hex" run={useColor} disabled={busy() || !hexInput().trim()} />
              </View>
              <Adjust label="Padding" id="padding" disabled={busy()} value={style().padding} min={0} max={0.35} step={0.01}
                format="pct" ownsKeySave={ownsKeySave} change={(padding, key) => appearance({ padding },appearanceKey(key))} />
              <Adjust label="Corners" id="corners" disabled={busy()} value={style().cornerRadius} min={0} max={96} step={2}
                format="px" ownsKeySave={ownsKeySave} change={(cornerRadius, key) => appearance({ cornerRadius },appearanceKey(key))} />
            </Section>
            <Rule />
            <Section title="Finish">
              <Toggle id="shadow" disabled={busy()} label="Drop shadow" on={style().shadow} change={(shadow) => appearance({shadow})} />
              <Toggle id="gradient" disabled={busy()} label="Two-color gradient" on={!!style().backgroundGradient}
                change={(on) => appearance({backgroundGradient:on ? "#6357A9" : null})} />
              <If when={!!style().backgroundGradient}>
                <ColorField id="gradient-color" applyDisabled={busy()} label="Second color" value={style().backgroundGradient || "#6357A9"}
                  apply={(backgroundGradient) => appearance({backgroundGradient})} />
              </If>
              <Adjust id="frame-border" disabled={busy()} label="Border" value={style().borderWidth} min={0} max={64} step={1}
                format="px" ownsKeySave={ownsKeySave} change={(borderWidth, key) => appearance({borderWidth},appearanceKey(key))} />
              <If when={style().borderWidth > 0}>
                <ColorField id="border-color" applyDisabled={busy()} label="Border color" value={style().borderColor} apply={(borderColor) => appearance({borderColor})} />
              </If>
              <View style={row}>
                <Each of={filters}>{(f) =>
                  <Action id={"filter-" + f()} label={f() === "none" ? "Natural" : f() === "mono" ? "Mono" : "Warm"}
                    disabled={busy() || !!props.previewPending?.()} selected={style().effect === f()} grow small run={() => appearance({effect:f()})} />
                }</Each>
              </View>
              <Hint text="Render a draft to check the color filter and exact border size." />
            </Section>
            <Rule />
            <Section title="Pointer">
              <If when={!!project().events} else={<Hint text="This video has no pointer track." />}>
                <Toggle id="cursor" disabled={busy()} label="Show cursor" on={style().showCursor} change={(showCursor) => appearance({ showCursor })} />
                <Toggle id="clicks" disabled={busy()} label="Click highlights" on={style().showClicks} change={(showClicks) => appearance({ showClicks })} />
                <If when={style().showClicks}>
                  <ColorField id="click-color" applyDisabled={busy()} label="Click accent" value={style().clickColor} apply={(clickColor) => appearance({clickColor})} />
                </If>
                <Adjust label="Cursor size" id="cursor-size" disabled={busy()} value={style().cursorScale} min={0.25} max={4} step={0.25}
                  change={(cursorScale) => appearance({ cursorScale })} />
                <Adjust label="Smoothing" id="smoothing" disabled={busy()} value={style().cursorSmoothing} min={0} max={1} step={0.05}
                  format="pct" change={(cursorSmoothing) => appearance({ cursorSmoothing })} />
              </If>
            </Section>
            <Hint text="Render a draft to preview cuts, speed, zooms, pointer effects, camera and audio together." />
          </If>

          <If when={tab() === "Zoom"}>
            <Section title="Focus" note={zooms().length + (zooms().length === 1 ? " zoom" : " zooms")}>
              <Hint text="Drag the Range handles to mark a moment. Add a zoom, then click the source video to place its focus." />
              <Action id="add-zoom" label="Add zoom to range" disabled={!hasSelectedMedia() || busy()} run={insertZoom} />
              <View style={row}>
                <Action id="auto-zoom" label="Auto from clicks" grow
                  disabled={!props.regenerateZooms || !project().events || busy()}
                  run={() => { paused.set(true); selectedZoom.set(-1); props.regenerateZooms(); }} />
                <Action id="clear-zooms" label="Clear all" tone="danger"
                  disabled={!zooms().length || busy()} run={() => { commit({ ...project(), zooms: [] }); selectedZoom.set(-1); }} />
              </View>
              <Hint text="Auto replaces all zooms. Undo restores your previous edits." />
            </Section>
            <If when={zooms().length > 0}>
              <Rule />
              <View style={row}>
                <Action id="prev-zoom" label="Previous" small disabled={selectedZoom() <= 0}
                  run={() => focusZoom(selectedZoom() - 1)} />
                <View style={{ flex: 1, alignItems: "center" }}>
                  <Text style={mono}>{zoom() ? (selectedZoom() + 1) + " / " + zooms().length : "Choose zoom"}</Text>
                </View>
                <Action id="next-zoom" label={zoom() ? "Next" : "First"} small
                  disabled={!!zoom() && selectedZoom() >= zooms().length - 1} run={() => focusZoom(zoom() ? selectedZoom() + 1 : 0)} />
              </View>
              <If when={!!zoom()} else={<Hint text="Select a purple clip on the Zoom track or choose First above." />}>
                <Section title="Selected zoom" note={describe(zoom()?.start ?? 0, zoom()?.end ?? 0)}>
                  <Adjust label="Magnification" id="zoom-scale" disabled={zoomAdjustLocked()} gestureOwner={zoomGestureOwner} value={zoom()?.scale ?? 1.75} min={1} max={8} step={0.25}
                    change={(scale) => updateZoom({ scale })} />
                  <Adjust label="Horizontal focus" id="zoom-x" disabled={zoomAdjustLocked()} gestureOwner={zoomGestureOwner} value={zoom()?.x ?? 0.5} min={0} max={1} step={0.01}
                    format="pct" change={(x) => updateZoom({ x })} />
                  <Adjust label="Vertical focus" id="zoom-y" disabled={zoomAdjustLocked()} gestureOwner={zoomGestureOwner} value={zoom()?.y ?? 0.5} min={0} max={1} step={0.01}
                    format="pct" change={(y) => updateZoom({ y })} />
                  <View style={row}>
                    <Action id="zoom-range" grow label="Use current range" disabled={!hasSelectedMedia() || busy()}
                      run={() => updateZoom(selection())} />
                    <Action id="remove-zoom" label="Delete" tone="danger" disabled={busy()}
                      run={() => { commit({ ...project(), zooms: zooms().filter((_, i) => i !== selectedZoom()) }); selectedZoom.set(-1); }} />
                  </View>
                </Section>
              </If>
            </If>
          </If>

          <If when={tab() === "Mask"}>
            <View style={{ gap:10 }}>
              <View style={{...row, padding:3, gap:4, borderRadius:10, backgroundColor:C.field}}>
                <Action id="mask-highlight" label="Highlight" selected={!sensitive()} grow
                  run={() => { if (sensitive()) maskDefaults("highlight"); }} />
                <Action id="mask-sensitive" label="Sensitive" selected={sensitive()} grow
                  run={() => { if (!sensitive()) maskDefaults("solid"); }} />
              </View>
              <If when={sensitive()} else={<Hint text="Outline a detail without obscuring it." />}>
                <View style={row}>
                  <Action id="mask-solid" label="Solid" selected={kind() === "solid"} small grow
                    run={() => { if (kind() !== "solid") maskDefaults("solid"); }} />
                  <Action id="mask-blur" label="Blur" selected={kind() === "blur"} small grow
                    run={() => { if (kind() !== "blur") maskDefaults("blur"); }} />
                </View>
                <If when={kind() === "blur"} else={<Hint text="Opaque cover for sensitive details. Verify the export before sharing." />}>
                  <Text testID="blur-warning" style={{color:C.amber, fontSize:12, lineHeight:16}}>
                    Blur is not reliable redaction. Use Solid for private information.
                  </Text>
                </If>
              </If>
              <If when={kind() !== "solid"}>
                <Adjust id="mask-strength" label={kind() === "blur" ? "Blur intensity" : "Line weight"} value={strength()}
                  min={0} max={1} step={0.05} format="pct" change={(v) => strength.set(v)} />
              </If>
              <View style={{ ...row, justifyContent:"space-between" }}>
                <Text style={{fontSize:12,fontWeight:"600",color:C.label}}>{mask() ? "Edit mask" : "New mask"}</Text>
                <Text style={{...mono,fontSize:10}}>{describe(start(),end())}</Text>
              </View>
              <If when={!rendered()} else={<Action id="mask-source" label="Switch to source to edit" run={() => mode(false)} />}>
                <Hint text={tracked() ? "Reshaping the box or changing its timing clears the motion path." :
                  mask() ? "Drag on the source to reshape. Release to save." : "Set a range, then drag on the source. Release to save."} />
              </If>
              <View style={row}>
                <Each of={coordinates}>{(name, i) =>
                  <View style={{ flex: 1, gap: 4 }}>
                    <Text style={{ color:C.quiet, fontSize:11 }}>{name()}</Text>
                    <Input testID={"mask-field-" + i()} selectTextOnFocus autoCorrect={false} maxLength={6}
                      accessibilityLabel={name()} value={maskValues()[i()]} style={{ ...field, height:30, paddingHorizontal:5, paddingVertical:3, fontSize:12 }}
                      onChange={({value}) => { typedBox.set(true); maskValues.set(maskValues().map((v,j) => j===i() ? value : v)); }} />
                  </View>
                }</Each>
              </View>
              <If when={atLimit()}><Hint text={"Limit: " + MAX_MASKS + " masks. Select one to edit or remove it."} /></If>
              <If when={!formArea()}><Hint text="Use positive sizes and keep the rectangle within 100%." /></If>
              <If when={kind() !== "blur"}>
                <View style={row}>
                  <Text style={{ flex:1, color:C.label, fontSize:12 }}>{kind() === "solid" ? "Fill color" : "Line color"}</Text>
                  <View style={{ width:22, height:22, backgroundColor:/^#[a-f0-9]{6}$/i.test(maskColor()) ? maskColor() : C.mid, borderRadius:5 }} />
                  <Input testID="mask-color" accessibilityLabel="Mask color" autoCorrect={false} autoCapitalize="none" selectTextOnFocus maxLength={7}
                    style={{ ...field, width:96, fontFamily:"monospace", height:30 }} value={maskColor()}
                    onChange={({value}) => { typedBox.set(true); maskColor.set(value); }} />
                </View>
              </If>
              <View style={row}>
                <Action id="save-mask" label={mask() ? "Update mask" : "Add mask"} grow tone="primary"
                  disabled={!formArea() || busy() || atLimit() || !hasSelectedMedia()} run={() => saveMask(formArea())} />
                <If when={!!mask()}>
                  <Action id="new-mask" label="New" disabled={busy()} run={() => selectMask(-1)} />
                  <Action id="remove-mask" label="Delete" tone="danger" disabled={busy()} run={deleteMask} />
                </If>
              </View>
              <If when={!!mask() && (!!props.trackMask || tracked())}>
                <Rule />
                <View style={{...row,justifyContent:"space-between"}}>
                  <Text style={{fontSize:12,color:C.label,fontWeight:"700"}}>Motion tracking</Text>
                  <Text style={mono}>{tracked() ? "Path saved" : "Local"}</Text>
                </View>
                <If when={!!failed()}>
                  <Text testID="tracking-error" style={{color:C.warm,fontSize:12,lineHeight:16}}>
                    {"Tracking failed. " + (job()?.message || "Check the box and retry.") + " Review the export."}
                  </Text>
                </If>
                <If when={!!tracked()} else={
                  <View style={{gap:8}}>
                    <View style={row}>
                      <Action id="track-mask" label={tracking() && forSelection() ? "Tracking…" : "Track motion"} grow
                        disabled={busy() || !!motionBlocker()} run={startTracking} />
                      <Action id="mask-start" label="Go to start" small disabled={busy()} run={() => { mode(false); seek(mask()?.start ?? 0); }} />
                    </View>
                    <If when={!!motionBlocker()} else={
                      <Hint text={tracking() && forSelection() ? "Following visible details locally…" :
                        (!loaded() ? "Wait for the picture. " : "") + "Align the box at " + clock(playhead()) +
                        ". Follow visible content as it scrolls or a window moves."} />
                    }>
                      <Hint text={motionBlocker()} />
                    </If>
                  </View>
                }>
                  <View style={row}>
                    <Action id="review-motion" label="Render draft" grow
                      disabled={busy() || !props.previewMedia || dirtyMask()} run={()=>renderDraft()} />
                    <Action id="clear-tracking" label="Clear path" small tone="danger"
                      disabled={busy() || dirtyMask()} run={clearTracking} />
                  </View>
                  <If when={!!dirtyMask()}><Hint text="Update the mask to apply your changes." /></If>
                  <If when={maskGaps().length > 0} else={<Hint text="Review the rendered draft for drift, especially after scrolling or window changes." />}>
                    <Text testID="mask-gaps" style={{color:C.amber,fontSize:12,lineHeight:16}}>
                      {maskGaps().length + (maskGaps().length === 1 ? " tracking gap. " : " tracking gaps. ") +
                        (mask()?.kind === "highlight" ? "The highlight disappears there." : "The entire screen layer is hidden there.")}
                    </Text>
                    <Action id="mask-review-gap" label="Inspect next gap" small disabled={busy()} run={() => reviewGap(true)} />
                  </If>
                </If>
                <Hint text={sensitive() ? "On lost tracking the full screen layer is hidden, not camera, audio or captions." :
                  "Highlights vanish when the target is lost. They do not conceal details."} />
              </If>
              <If when={masks().length > 0}>
                <View style={row}>
                  <Action id="prev-mask" label="Previous" small disabled={selectedMask() <= 0 || busy()} run={() => selectMask(selectedMask()-1)} />
                  <View style={{ flex:1, alignItems:"center" }}>
                    <Text style={mono}>{mask() ? (selectedMask()+1) + " / " + masks().length : masks().length + " total"}</Text>
                  </View>
                  <Action id="next-mask" label={mask() ? "Next" : "First"} small
                    disabled={busy() || (!!mask() && selectedMask() >= masks().length - 1)} run={() => selectMask(mask() ? selectedMask()+1 : 0)} />
                </View>
              </If>
              <Hint text="Use Add or Update after typing. Source shows guides only. Check the entire export; the original is unchanged." />
            </View>
          </If>

          <If when={tab() === "Mix"}>
            <Section title="Camera" note={project().camera ? "Picture in picture" : "No camera"}>
              <If when={!!project().camera} else={<Hint text="Enable a camera before recording to add a presenter here." />}>
                <Toggle id="camera-visible" disabled={busy()} label="Show camera" on={style().showCamera} change={(showCamera) => appearance({ showCamera })} />
                <Toggle id="mirror" disabled={busy()} label="Mirror camera" on={style().mirrorCamera} change={(mirrorCamera) => appearance({ mirrorCamera })} />
                <Adjust label="Camera size" id="camera-size" disabled={busy()} value={style().cameraScale} min={0.05} max={1} step={0.01}
                  format="pct" ownsKeySave={ownsKeySave} change={(cameraScale, key) => appearance({ cameraScale },appearanceKey(key))} />
                <View style={{ ...row, flexWrap: "wrap" }}>
                  <Each of={corners}>{(corner) => (
                    <View style={{ width: 124 }}>
                      <Action id={"cam-" + corner()} label={corner().replace("-", " ")} disabled={busy()} selected={style().cameraPosition === corner()}
                        run={() => appearance({ cameraPosition: corner() })} />
                    </View>
                  )}</Each>
                </View>
              </If>
            </Section>
            <Rule />
            <Section title="Audio mix">
              <Adjust id="system" disabled={busy()} label="System audio" value={style().systemVolume}
                min={0} max={2} step={0.05} format="pct" keyboardSaving={props.sliderKeySave?.()==="system"}
                change={(systemVolume,key) => appearance({ systemVolume },key?"system":undefined)} />
              <If when={!!project().mic} else={<Hint text="No separate microphone track was recorded." />}>
                <Adjust id="mic" disabled={busy()} label="Microphone" value={style().micVolume}
                  min={0} max={2} step={0.05} format="pct" keyboardSaving={props.sliderKeySave?.()==="mic"}
                  change={(micVolume,key) => appearance({ micVolume },key?"mic":undefined)} />
                <If when={style().micVolume === 0}>
                  <Text testID="mic-muted-hint" style={{fontSize:12,color:C.quiet}}>
                    Microphone is not included at 0%. Restore the original file before raising this level if it is missing.
                  </Text>
                </If>
              </If>
              <If when={!!project().mic}>
                <Toggle id="denoise-mic" disabled={busy()} label="Reduce microphone noise" on={style().micNoiseReduction}
                  change={(micNoiseReduction) => appearance({micNoiseReduction})} />
              </If>
              <Toggle id="normalize-audio" disabled={busy()} label="Normalize audio" on={style().normalizeAudio}
                change={(normalizeAudio) => appearance({normalizeAudio})} />
              <Hint text="These levels affect recorded tracks in the rendered draft and MP4. GIFs have no audio." />
            </Section>
          </If>

            <If when={tab() === "Mix" && !!project().camera}>
              <Rule />
              <Section title="Camera finish">
                <View style={row}>
                  <Each of={shapes}>{(shape) =>
                    <Action id={"camera-" + shape()} label={shape() === "circle" ? "Circle" : shape() === "rounded" ? "Rounded" : "Square"}
                      small grow disabled={busy()} selected={style().cameraShape === shape()} run={() => appearance({cameraShape:shape()})} />
                  }</Each>
                </View>
                <Adjust id="camera-border" disabled={busy()} label="Camera border" value={style().cameraBorderWidth} min={0} max={32} step={1}
                  format="px" ownsKeySave={ownsKeySave} change={(cameraBorderWidth, key) => appearance({cameraBorderWidth},appearanceKey(key))} />
                <If when={style().cameraBorderWidth > 0}>
                  <ColorField id="camera-color" applyDisabled={busy()} label="Border color" value={style().cameraBorderColor}
                    apply={(cameraBorderColor) => appearance({cameraBorderColor})} />
                </If>
                <If when={!!project().events}>
                  <Toggle id="camera-avoid" disabled={busy()} label="Move away from clicks" on={style().cameraAvoidClicks}
                    change={(cameraAvoidClicks) => appearance({cameraAvoidClicks})} />
                </If>
              </Section>
            </If>

          <If when={tab() === "Text"}>
            <Section title="Captions" note={captions().length + (captions().length === 1 ? " cue" : " cues")}>
              <If when={!!props.transcribe && !!props.canTranscribe?.() && !captions().length}>
                <Action id="transcribe" label="Transcribe locally" disabled={busy() || !project().mic}
                  run={() => { paused.set(true); props.transcribe(); }} />
              </If>
              <If when={captions().length > 0}>
                <View style={row}>
                  <Action id="prev-caption" label="Previous" small disabled={selectedCaption() <= 0} run={() => { void navigateCaption(selectedCaption() - 1); }} />
                  <View style={{ flex: 1, alignItems: "center" }}>
                    <Text style={mono}>{caption() ? (selectedCaption() + 1) + " / " + captions().length : "New cue"}</Text>
                  </View>
                  <Action id="next-caption" label={caption() ? "Next" : "First"} small
                    disabled={!!caption() && selectedCaption() >= captions().length - 1}
                    run={() => { void navigateCaption(caption() ? selectedCaption() + 1 : 0); }} />
                </View>
              </If>
              <Hint text={"Source range: " + describe(start(), end())} />
              <Input testID="caption-input" accessibilityLabel="Caption text" multiline
                style={{ ...field, height: 72 }} value={captionInput()} placeholder="Write a caption for this range"
                onChange={({ value }) => captionInput.set(value)} />
              <View style={row}>
                <Action id="save-caption" grow label={caption() ? "Update cue" : "Add cue"} disabled={busy() || !hasSelectedMedia() || !captionInput().trim()}
                  run={saveCaption} />
                <If when={!!caption()}>
                  <Action id="new-caption" label="New" run={() => { void navigateCaption(-1); }} />
                  <Action id="remove-caption" label="Delete" tone="danger" disabled={busy()}
                    run={() => { commit({ ...project(), captions: captions().filter((_, i) => i !== selectedCaption()) }); focusCaption(-1); }} />
                </If>
              </View>
              <Hint text="Set In and Out on the source, then add or update a cue. Click a gold clip to edit it." />
            </Section>
            <If when={!!props.importSRT || !!props.exportSRT}>
              <Rule />
              <Section title="Subtitles">
                <View style={row}>
                  <Action id="paste-srt" label={editingSrt() ? "Close" : "Paste SRT"} grow disabled={!props.importSRT}
                    run={() => editingSrt.set(!editingSrt())} />
                  <Action id="export-srt" label="Export SRT" grow disabled={!props.exportSRT || !captions().length || busy()}
                    run={() => props.exportSRT()} />
                </View>
                <If when={webSrtPicker && !!props.importSRT}>
                  <View style={row}>
                    <Action id="choose-srt" label="Choose SRT" grow disabled={!canPickSrt()} run={()=>{void pickSrt();}} />
                    <Hint text="One .srt · 256 KiB max" />
                  </View>
                  <If when={!!pickerMessage()}>
                    <Text testID="srt-picker-message" accessibilityLiveRegion="polite"
                      style={{color:C.label,fontSize:12}}>{pickerMessage()}</Text>
                  </If>
                  <If when={!!srt().length}>
                    <Hint text="Clear the SRT text before choosing another file." />
                  </If>
                </If>
                <If when={editingSrt()}>
                  <Input testID="srt-input" style={{ ...field, fontFamily: "monospace", fontSize: 11, height: 90 }}
                    accessibilityLabel="SRT contents" placeholder="Paste SRT in source time" multiline autoCorrect={false}
                    value={srt()} onChange={({ value }) => {
                      srt.set(value);
                      if(webSrtPicker) pickerMessage.set("");
                    }} />
                  <Action id="import-srt" label="Import from text" disabled={!srtDraft() || busy() || !!importing()}
                    run={importCaptions} />
                </If>
                <Hint text="Import uses original timestamps. Export applies cuts and speed changes." />
              </Section>
            </If>
          </If>
        </Scroll>
        <Rule />
        <If when={staged()}>
          <View style={{...row,paddingHorizontal:14,paddingTop:8}}>
            <Text style={{flex:1,fontSize:11,color:C.amber}}>Apply edits in Mask first</Text>
            <Action id="discard-mask" label="Discard" small disabled={busy()} run={() => selectMask(selectedMask(),playhead())} />
          </View>
        </If>
        <If when={gaps().length > 0}>
          <View style={{...row, paddingHorizontal:14, paddingTop:8}}>
            <Text style={{flex:1, fontSize:11, color:C.amber}}>
              {gaps().length + (gaps().length === 1 ? " tracking gap" : " tracking gaps")}
            </Text>
            <Action id="review-gap" label="Review" small disabled={busy()} run={() => reviewGap(false)} />
          </View>
        </If>
        <View style={{ ...row, padding: 14 }}>
          <Action id="export-mp4" tone="primary" label="Export MP4" grow disabled={exportDisabled()} run={() => exportVideo("mp4")} />
          <Action id="export-gif" label="GIF · 15 fps · silent" hint="Export GIF at 15 fps without audio"
            disabled={exportDisabled()} run={() => exportVideo("gif")} />
        </View>
      </View>
    </View>
  );
}
