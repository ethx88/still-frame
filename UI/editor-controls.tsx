import {buildClusterSelection, buildLaneHitIndex} from "./caption-preview.mjs";
import {captionLaneRuns} from "./caption-lane.mjs";
import { cleanup, computed, effect, inputModality, platform, signal, Text, View, type JSX, type GestureResponderEvent } from "nsh";
import { Slider, Input } from "nsh/base";

export const C = {
  page: "#101115", panel: "#191a20", line: "#30323b", key: "#292b34", field: "#111217",
  label: "#edf0f6", quiet: "#acafbc", accent: "#ff7357", warm: "#ffad9a",
  amber: "#efbe78", blue: "#80c7f1", lavender: "#bcb3ff", mid: "#494d5b",
};
export const row = { flexDirection: "row", alignItems: "center", gap: 6 } as const;
export const mono = { fontFamily: "monospace", fontSize: 11, color: C.quiet } as const;
export const field = {
  backgroundColor: C.field, color: C.label, fontSize: 13, borderWidth: 1,
  borderColor: C.line, borderRadius: 7, paddingHorizontal: 9, paddingVertical: 8,
  placeholderColor: "#838694",
} as const;
export const ring = { outlineWidth: 2, outlineOffset: 2, outlineColor: C.warm } as const;
export const track = {
  style: { flex: 1, minWidth: 0, paddingHorizontal: 6 },
  trackStyle: { height: 22, justifyContent: "center", cursor: "ew-resize" },
  indicatorStyle: { backgroundColor: C.mid, height: 4, borderRadius: 2 },
  rangeStyle: { backgroundColor: C.accent, borderRadius: 2 },
  thumbStyle: { width: 12, height: 12, borderRadius: 6, backgroundColor: "#fafafa" },
} as const;
export const clamp = (n: number, low: number, high: number) => Math.max(low, Math.min(n, high));
export const pct = (n: number): `${number}%` => `${clamp(n, 0, 1) * 100}%`;

// Floor instead of rounding at clip boundaries, so 59.99 cannot show as 00:60.
export function clock(seconds: number, detail = true) {
  const n = Math.max(0, Math.floor(seconds * 100 + 0.0001));
  const hours = Math.floor(n / 360000);
  const two = (x: number) => String(x).padStart(2, "0");
  return (hours ? hours + ":" : "") + two(Math.floor(n / 6000) % 60) + ":" +
    two(Math.floor(n / 100) % 60) + (detail ? "." + two(n % 100) : "");
}

export function Action(props: {
  label: string; run: () => void; id?: string; hint?: string; disabled?: boolean;
  tone?: "primary" | "quiet" | "danger"; selected?: boolean; grow?: boolean; small?: boolean; tight?: boolean;
  returnFocus?: () => void;
}) {
  // Tab focus only. An unrelated state change or pointer press must never
  // move the keyboard away from the user's current control.
  let focused = false;
  const watch = props.returnFocus ? {
    onFocus: () => { focused = true; }, onBlur: () => { focused = false; },
  } : {};
  const primary = () => props.tone === "primary";
  return (
    <View {...watch} testID={props.id} role="button" accessibilityLabel={props.hint || props.label}
      disabled={!!props.disabled}
      accessibilityState={props.selected === undefined ? undefined : { selected: props.selected }}
      onPress={(event) => {
        if (props.disabled) return;
        const restore = focused && event.clickCount === 0 && props.returnFocus;
        props.run();
        if (restore && props.disabled) restore();
      }}
      hoverStyle={{ opacity: 0.82 }} activeStyle={{ opacity: 0.6 }}
      focusVisibleStyle={ring}
      style={{
        flex: props.grow ? 1 : undefined, minWidth: 0, height: props.small ? 25 : 31,
        justifyContent: "center", alignItems: "center", borderRadius: 7,
        paddingHorizontal: props.tight ? 2 : props.small ? 7 : 10, cursor: props.disabled ? "default" : "pointer",
        opacity: props.disabled ? 0.4 : 1,
        backgroundColor: primary() ? C.accent : props.selected ? "#55332f" :
          props.tone === "quiet" ? "transparent" : C.key,
      }}>
      <Text style={{
        fontSize: props.small ? 11 : 12, fontWeight: "600", numberOfLines: 1,
        color: primary() ? "#260f0c" : props.selected || props.tone === "danger" ? C.warm :
          props.tone === "quiet" ? C.quiet : C.label,
      }}>{props.label}</Text>
    </View>
  );
}

export function Toggle(props: { id: string; label: string; on: boolean; disabled?: boolean; change: (on: boolean) => void }) {
  return (
    <View role="switch" testID={props.id} accessibilityLabel={props.label}
      disabled={props.disabled} accessibilityState={{ checked: props.on }}
      onPress={() => { if (!props.disabled) props.change(!props.on); }}
      style={{ ...row, height: 27, cursor: props.disabled ? "default" : "pointer",
        opacity: props.disabled ? 0.4 : undefined }} focusVisibleStyle={ring}>
      <Text style={{ flex: 1, color: C.label, fontSize: 13 }}>{props.label}</Text>
      <View style={{
        width: 30, height: 18, borderRadius: 9, padding: 3, backgroundColor: props.on ? C.accent : C.mid,
        alignItems: props.on ? "flex-end" : "flex-start",
      }}>
        <View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: "#ffffff" }} />
      </View>
    </View>
  );
}

export type SliderSaveKey = "system" | "mic" | symbol;
const adjustKeys = new Set(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Home","End","PageUp","PageDown"]);

// Preview the slider's readout as it moves. Commit once on release so drag
// gestures produce one history entry, not hundreds of individual edits.
export function Adjust(props: {
  id: string; label: string; value: number; disabled?: boolean;
  min: number; max: number; step: number; format?: "pct" | "scale" | "px";
  keyboardSaving?: boolean;
  ownsKeySave?: (key: symbol) => boolean;
  gestureOwner?: () => object | undefined;
  change: (value: number, keyboard?: true | symbol) => void;
}) {
  const webMix=platform.name==="web" && props.keyboardSaving!==undefined;
  // A detached inspector's save cannot extend the focus of the next
  // mount of the same control, even if its id and project are unchanged.
  const appearanceKey=platform.name==="web" && props.ownsKeySave ? Symbol(props.id) : undefined;
  const webKey=webMix || appearanceKey!==undefined;
  const dragging = signal<number | undefined>(undefined);
  const owner = props.gestureOwner;
  const webOwner = !!owner && platform.name === "web";
  let ticket: { owner: object | undefined } | undefined, disposed = false;
  const owns = () => !disposed && ticket?.owner !== undefined && ticket.owner === owner?.();
  if (owner) {
    // Watch continuously so returning to a previous selection or unlocking
    // before pointerup doesn't revive a stale gesture. A detached Slider can
    // still report its final value, so guard the old callback too.
    effect(() => {
      const current = owner();
      if (ticket && ticket.owner !== current) {
        ticket.owner = undefined;
        dragging.set(undefined);
      }
    });
    cleanup(() => { disposed = true; ticket = undefined; });
  }
  // A disabled control discards its local drag preview.
  // A late release is not a new change after the lock clears.
  let pointer:number|undefined, pointerInput=false, cancelled=false;
  const discard = () => {cancelled=true; dragging.set(undefined);};
  const holdingKeyFocus = () => !!props.disabled &&
    ((webMix && !!props.keyboardSaving) || (appearanceKey !== undefined && !!props.ownsKeySave?.(appearanceKey)));
  if (props.disabled !== undefined) effect(() => {
    if (props.disabled) {
      dragging.set(undefined);
      if(webKey && pointer!==undefined) discard();
    }
  });
  const n = () => dragging() ?? props.value;
  const valueLabel = () => props.format === "pct" ? Math.round(n() * 100) + "%" :
    props.format === "px" ? Math.round(n()) + " px" : Number(n().toFixed(2)) + "×";
  const end = (v: number, keyboard?: true | symbol) => {
    dragging.set(undefined);
    if (props.disabled) return;
    const next = clamp(Number(v.toFixed(4)), props.min, props.max);
    if (next !== props.value) props.change(next,keyboard);
  };
  const slider=()=> <Slider {...track} testID={props.id} value={n()} min={props.min} max={props.max} step={props.step}
    accessibilityLabel={props.label+(holdingKeyFocus()?" · Saving":"")}
    disabled={props.disabled && !holdingKeyFocus()} accessibilityState={holdingKeyFocus()?{busy:true}:undefined}
    style={holdingKeyFocus()?{...track.style,pointerEvents:"none"}:track.style}
    trackStyle={props.disabled ? { ...track.trackStyle, cursor: "default", opacity: 0.4 } : track.trackStyle}
    onChange={(e) => {
      if (owner) {
        if (disposed) return;
        // Key and accessibility increments can start with a change event.
        // A Web pointer drag must have started on this mounted control.
        if (!ticket && (!webOwner || inputModality() !== "pointer")) ticket = { owner: owner() };
        if (!owns()) return;
      }
      if (!props.disabled && !cancelled && typeof e.value === "number") dragging.set(e.value);
    }}
    onChangeEnd={(e) => {
      // The SDK can also send a release for a key pressed with a held pointer.
      if ((webKey || webOwner) && pointer!==undefined) return;
      if (owner) {
        const valid = owns();
        ticket = undefined;
        if (!valid) { dragging.set(undefined); return; }
      }
      const key=webKey && !pointerInput && inputModality()==="keyboard"
        ? appearanceKey ?? true : undefined;
      pointerInput=false;
      if(cancelled) {cancelled=false;dragging.set(undefined);return;}
      if (typeof e.value === "number" && (props.disabled === undefined || dragging() !== undefined)) end(e.value,key);
    }} />;
  return (
    <View style={{ gap: 1 }}>
      <View style={row}>
        <Text style={{ flex: 1, color: C.label, fontSize: 13 }}>{props.label}</Text>
        <Text style={{ ...mono, color: C.label }}>{valueLabel()}</Text>
      </View>
      <View style={row}>
        <Action id={props.id + "-minus"} hint={"Decrease " + props.label} label="−" small
          disabled={props.disabled || n() <= props.min} run={() => end((owner ? props.value : n()) - props.step)} />
        {webKey || owner ? <View style={{flex:1,minWidth:0}}
          onTouchStartCapture={e=>{
            if (e.touches.length > 1) {
              if (owner) ticket = { owner: undefined };
              discard();
              return;
            }
            if (owner) ticket = { owner: props.disabled ? undefined : owner() };
            pointer=e.identifier;
            pointerInput=true;
            cancelled=!!props.disabled;
          }}
          onTouchEndCapture={e=>{if(pointer===e.identifier) pointer=undefined;}}
          onTouchCancelCapture={e=>{
            if(pointer===e.identifier) {
              if (owner) ticket = { owner: undefined };
              pointer=undefined; discard();
            }
          }}
          onKeyDown={e=>{
            if(pointer===undefined && adjustKeys.has(e.key)) {
              // Allow a fresh key after pointercancel, not while still held.
              if (owner) ticket = undefined;
              pointerInput=false;cancelled=false;
            }
          }}>{slider()}</View> : slider()}
        <Action id={props.id + "-plus"} hint={"Increase " + props.label} label="+" small
          disabled={props.disabled || n() >= props.max} run={() => end((owner ? props.value : n()) + props.step)} />
      </View>
    </View>
  );
}

export function Section(props: { title: string; note?: string; children: JSX.Element }) {
  return (
    <View style={{ gap: 12 }}>
      <View style={{ ...row, justifyContent: "space-between" }}>
        <Text style={{ fontSize: 12, fontWeight: "700", color: C.label }}>{props.title}</Text>
        <If when={!!props.note}><Text style={mono}>{props.note}</Text></If>
      </View>
      {props.children}
    </View>
  );
}

export function Hint(props: { text: string }) {
  return <Text style={{ fontSize: 12, lineHeight: 17, color: C.quiet }}>{props.text}</Text>;
}

export function Rule() {
  return <View style={{ height: 1, backgroundColor: C.line }} />;
}

type Clip = { start: number; end: number; rate?: number; scale?: number; text?: string; kind?: string };
type LaneBlock = Clip & { index?: number; cluster?: boolean };
export function Lane(props: {
  id: string; clips: Clip[]; tint: string; length: number; selected: number; compactOverlaps?: boolean;
  seek: (time: number, index: number) => void;
}) {
  const width = signal(1);
  // Build only on the first click. Selection and layout keep the same source
  // list; edits and undo replace it. Keep just one snapshot per lane.
  let hit: { clips: Clip[]; find: (time: number) => number } | undefined;
  const seek = (x: number) => {
    const time = clamp(x / width(), 0, 1) * props.length;
    const clips = props.clips;
    if (props.id === "clips" || props.id === "captions") {
      if (hit?.clips !== clips) hit = { clips, find: buildLaneHitIndex(clips) };
      props.seek(time, hit.find(time));
    } else {
      props.seek(time, clips.findIndex(item => item.start <= time && time < item.end));
    }
  };
  const label = (clip: Clip) => clip.rate ? clip.rate + "×" :
    clip.scale ? clip.scale.toFixed(2) + "×" : (clip.text || clip.kind || "").replace(/\s+/g, " ").slice(0, 36);
  // Before onLayout, use a conservative wide estimate for sub-pixel grouping.
  const compact = computed(() => props.compactOverlaps
    ? captionLaneRuns(props.clips, props.length, width() <= 1 ? 4096 : width()) : null);
  const blocks = computed<LaneBlock[]>(() => compact() ?? props.clips);
  const clustered = computed(() => {
    const runs = compact();
    if (!runs) return null;
    const count = props.clips.length;
    let contains: ((index: number) => boolean) | undefined;
    return (index: number) => index >= 0 && (contains ??= buildClusterSelection(runs, count))(index);
  });
  const chosen = computed(() => clustered()?.(props.selected) ? props.clips[props.selected] : undefined);
  // Two one-point edges need a third point for the video fill. Below
  // that width, drop the frame instead of widening the clip over a gap.
  const thinVideo = (clip: Clip) => props.id === "clips" && width() > 1 &&
    (clip.end - clip.start) / props.length * width() < 3;
  const selected = (clip: LaneBlock, i: number) => compact()
    ? !clip.cluster && clip.index === props.selected : i === props.selected;
  // A lane background needs a real source-time coordinate; NSH Web
  // positionless activation reports the view origin. The keyboard already
  // has named Go/Seek, range and inspector navigation controls.
  const web = platform.name === "web";
  const laneNames: Record<string, string> = {
    clips: "Video track", zooms: "Zoom track", captions: "Text track", masks: "Mask track",
  };
  return (
    <View testID={props.id} onLayout={(e) => width.set(Math.max(1, e.bounds.size.width))}
      focusable={web ? false : undefined} role={web ? "group" : undefined}
      accessibilityLabel={web ? laneNames[props.id] : undefined}
      style={{ height: 24, backgroundColor: C.field, borderRadius: 4, cursor: "crosshair", overflow: "hidden" }}
      onPress={(e) => { if (!web || e.clickCount !== 0) seek(e.position.x); }}>
      <Each of={blocks()} key="index">{(clip, i) => {
        // Most cues and zooms stay unselected on Next / Previous. Only send a new
        // block style when its own selection changes, even across gaps.
        const matches = () => selected(clip(), i());
        const active = props.id === "captions" || props.id === "zooms" ? computed(matches) : matches;
        return <View style={{
          pointerEvents: "none", position: "absolute", top: 0, bottom: 0, justifyContent: "center",
          left: pct(clip().start / props.length), width: pct((clip().end - clip().start) / props.length),
          borderRadius: thinVideo(clip()) ? 0 : 4, borderWidth: thinVideo(clip()) ? 0 : 1,
          borderColor: active() ? props.tint : C.field,
          backgroundColor: props.tint + (active() ? "52" : "2b"), overflow: "hidden",
        }}>
          <If when={!clip().cluster && (clip().end - clip().start) / props.length * width() > 46}>
            <Text style={{ fontSize: 11, paddingHorizontal: 7, color: props.tint, fontWeight: "600", numberOfLines: 1 }}>
              {label(clip().index === undefined ? clip() : (props.clips[clip().index!] ?? clip()))}
            </Text>
          </If>
        </View>;
      }}</Each>
      <If when={chosen()}>{(clip) => <View testID={props.id+"-selected-cue"} style={{
        pointerEvents: "none", position: "absolute", top: 0, bottom: 0,
        left: pct(clip().start / props.length), width: pct((clip().end - clip().start) / props.length),
        borderRadius: 4, borderColor: props.tint, borderWidth: 1,
        backgroundColor: props.tint+"52"
      }} />}</If>
    </View>
  );
}

export function ColorField(props: { id: string; label: string; value: string; applyDisabled?: boolean; apply: (color: string) => void }) {
  const typing = signal("");
  const valid = () => /^#[0-9a-f]{6}$/i.test(typing().trim());
  const save = () => {
    // Return and Apply share the same lock. Keep the typed color until it can be applied.
    if (props.applyDisabled || !valid()) return;
    props.apply(typing().trim().toUpperCase());
    typing.set("");
  };
  return (
    <View style={{ gap: 5 }}>
      <Text style={{ color: C.label, fontSize: 12 }}>{props.label}</Text>
      <View style={row}>
        <View style={{ width: 24, height: 24, borderRadius: 6, backgroundColor: props.value, borderColor: C.mid, borderWidth: 1 }} />
        <Input testID={props.id} accessibilityLabel={props.label} style={{ ...field, flex: 1, fontFamily: "monospace", height: 30 }}
          autoCapitalize="none" autoCorrect={false} maxLength={7} placeholder={props.value}
          value={typing()} onChange={({ value }) => typing.set(value)} onSubmit={save} />
        <Action small id={props.id + "-apply"} label="Apply" disabled={props.applyDisabled || !valid()} run={save} />
      </View>
    </View>
  );
}

export type Area = { x: number; y: number; width: number; height: number };
const extent = (a: Area) => ({ left: pct(a.x), top: pct(a.y), width: pct(a.width), height: pct(a.height) });

// This overlay is exactly the size of the source picture, never its padding
// or letterbox. The views below it are guides only, not privacy redactions.
export function MaskOverlay(props: {
  editable: boolean;
  visible: Array<Area & { kind: string; color?: string; selected: boolean; lost?: boolean }>;
  begin: () => void;
  finish: (box: Area) => void;
}) {
  const transient = signal<Area | null>(null);
  let w = 1, h = 1;
  let anchor: {x:number; y:number} | null = null;
  const point = (e: GestureResponderEvent) => ({
    x: clamp(e.locationX / w, 0, 1), y: clamp(e.locationY / h, 0, 1),
  });
  const region = (e: GestureResponderEvent) => {
    if (!anchor || !props.editable) return null;
    const p = point(e);
    const x = Math.min(anchor.x, p.x), y = Math.min(anchor.y, p.y);
    const width = Math.abs(anchor.x - p.x), height = Math.abs(anchor.y - p.y);
    if (width * w < 2 || height * h < 2) return null;
    // Round the outline outwards, never inwards, at 0.01% precision.
    const left = Math.floor(x * 10000), top = Math.floor(y * 10000);
    const right = Math.min(10000, Math.ceil(Math.max(anchor.x, p.x) * 10000));
    const bottom = Math.min(10000, Math.ceil(Math.max(anchor.y, p.y) * 10000));
    return { x: left / 10000, y: top / 10000,
      width: Math.min(1 - left / 10000, (right - left) / 10000),
      height: Math.min(1 - top / 10000, (bottom - top) / 10000) };
  };
  const clear = () => { anchor = null; transient.set(null); };
  return (
    <View testID="mask-plane" accessibilityLabel="Mask guide on original video"
      style={{ position: "absolute", left: 0, right: 0, top: 0, bottom: 0, overflow: "hidden",
        pointerEvents: props.editable ? "auto" : "none", cursor: props.editable ? "crosshair" : "default" }}
      onLayout={({ bounds }) => { w = Math.max(1, bounds.size.width); h = Math.max(1, bounds.size.height); }}
      onStartShouldSetResponder={() => props.editable}
      onResponderGrant={(e) => { if (props.editable) { props.begin(); anchor = point(e); } return true; }}
      onResponderMove={(e) => transient.set(region(e))}
      onResponderRelease={(e) => { const box = region(e); clear(); if (box) props.finish(box); }}
      onResponderTerminate={clear}>
      <Each of={props.visible} key="index">{(mask, i) => (
        <View testID={"guide-" + i()} style={{
          ...extent(mask()), position: "absolute", pointerEvents: "none",
          borderWidth: mask().lost ? 0 : mask().selected ? 2 : 1, borderStyle: "dashed",
          borderColor: mask().selected ? C.accent : mask().kind === "highlight" ? mask().color || C.amber : "#ffffff",
          backgroundColor: mask().kind === "solid" ? mask().color || "#111827" : "#ffffff16",
        }} />
      )}</Each>
      <If when={transient()}>{(box) =>
        <View style={{ ...extent(box()), position: "absolute", pointerEvents: "none",
          borderWidth: 2, borderColor: "#ffffff", backgroundColor: "#ff735739" }}/>
      }</If>
    </View>
  );
}
