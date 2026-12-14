/** All spans are in source seconds and exclude the end time. */
export interface Span { start: number; end: number }
export interface Segment extends Span { rate: number }
export interface Focus { x: number; y: number; scale: number }
export interface Zoom extends Span, Focus {}
export interface Caption extends Span { text: string }
export type MaskKind = 'blur' | 'solid' | 'highlight';
export interface MaskKeyframe { t: number; x: number; y: number }
export interface MaskTracking { keyframes: MaskKeyframe[]; lost?: Span[] }
export interface TrackingWarning extends Span { index: number; kind: MaskKind }
export interface MaskRect {
  x: number;
  y: number;
  width: number;
  height: number;
}
export interface Mask extends Span, MaskRect {
  kind: MaskKind;
  strength?: number;
  color?: string;
  tracking?: MaskTracking;
}

export interface ProjectStyle {
  background?: string;
  backgroundGradient?: string | null;
  borderWidth?: number;
  borderColor?: string;
  shadow?: boolean;
  effect?: 'none' | 'mono' | 'warm';
  aspect?: string;
  padding?: number;
  cornerRadius?: number;
  showCursor?: boolean;
  showClicks?: boolean;
  clickColor?: string;
  cursorScale?: number;
  cursorSmoothing?: number;
  showCamera?: boolean;
  cameraScale?: number;
  cameraPosition?: string;
  cameraShape?: 'circle' | 'rounded' | 'square';
  cameraBorderWidth?: number;
  cameraBorderColor?: string;
  cameraAvoidClicks?: boolean;
  mirrorCamera?: boolean;
  systemVolume?: number;
  micVolume?: number;
  micNoiseReduction?: boolean;
  normalizeAudio?: boolean;
}

export interface Project {
  duration: number;
  title?: string;
  screen: string;
  camera?: string | null;
  mic?: string | null;
  events?: string | null;
  segments: Segment[];
  zooms: Zoom[];
  captions: Caption[];
  masks?: Mask[];
  style: ProjectStyle;
}

export interface PointerEvent { t: number; x: number; y: number; kind: string }
export interface EventDocument {
  width?: number;
  height?: number;
  duration: number;
  events?: PointerEvent[];
}
export interface ZoomOptions {
  segments?: Span[];
  scale?: number;
  lead?: number;
  hold?: number;
  mergeGap?: number;
  radius?: number;
}
export type ProjectOptions = Omit<Partial<Project>, 'duration'> & {
  autoZoom?: boolean;
  zoomOptions?: ZoomOptions;
};
export const DEFAULT_STYLE: Readonly<Required<ProjectStyle>>;
export const MASK_DEFAULTS: Readonly<{strength: number; solid: string; highlight: string}>;
export const MAX_MASKS: 64;
export const MAX_TRACK_SECONDS: 99;
export const MAX_TRACKED_MASKS: 8;
export const MAX_TRACK_KEYFRAMES: 6000;
export const MAX_TRACK_LOST: 3000;
export const MAX_PROJECT_KEYFRAMES: 18001;
export function createProject(recording: EventDocument, options?: ProjectOptions): Project;
export function validateProject<P>(project: P): P & Pick<Project, 'duration' | 'screen' | 'segments'>;
export function autoZooms(recording: EventDocument, options?: ZoomOptions): Zoom[];
export function outputDuration(project: Pick<Project, 'segments'>): number;
export function sourceToOutput(project: Pick<Project, 'segments'>, seconds: number): number | null;
export function outputToSource(project: Pick<Project, 'segments'>, seconds: number): number;
export const PLAYBACK_INDEX_MIN_SEGMENTS: number;
export function buildPlaybackIndex(segments: Readonly<Project['segments']>): {
  duration: number;
  toOutput(seconds: number): number | null;
  toSource(seconds: number): number;
};
export function zoomAt(project: Pick<Project, 'zooms'>, seconds: number): Focus;

type Editable = Pick<Project, 'duration' | 'screen' | 'segments'>;
export function setStyle<P extends Editable>(project: P, patch: ProjectStyle): P & {style: ProjectStyle};
export function addMask<P extends Editable>(project: P, mask: Mask): P & {masks: Mask[]};
export function updateMask<P extends Editable>(project: P, index: number, patch: Partial<Mask>): P & {masks: Mask[]};
export function removeMask<P extends Editable>(project: P, index: number): P & {masks: Mask[]};
/** Returns null outside the active mask or when tracking is lost. */
export function maskPositionAt(mask: Mask, sourceSeconds: number): MaskRect | null;
/** Source-clock intervals, with original mask index. Pass keptOnly to omit removed footage. */
export function trackingWarnings(project: Pick<Project, 'masks'> & Partial<Pick<Project, 'segments'>>, keptOnly?: boolean): TrackingWarning[];
export function masksAt(project: Pick<Project, 'masks'>, sourceSeconds: number): Mask[];
export function draftMasksAt(project: Pick<Project, 'masks' | 'segments' | 'zooms'>, outputSeconds: number): Mask[];
export function trim<P extends Editable>(project: P, start: number, end: number): P;
export function cut<P extends Editable>(project: P, start: number, end: number): P;
export function split<P extends Editable>(project: P, seconds: number): P;
export function setSpeed<P extends Editable>(project: P, start: number, end: number, rate: number): P;
export const trimOutput: typeof trim;
export const cutOutput: typeof cut;
export const setOutputSpeed: typeof setSpeed;

export interface History<P> {
  readonly current: P;
  readonly undoTarget: P | undefined;
  readonly redoTarget: P | undefined;
  readonly canUndo: boolean;
  readonly canRedo: boolean;
  commit(project: P): P;
  commit<Args extends unknown[]>(edit: (project: P, ...args: Args) => P, ...args: Args): P;
  undo(): P;
  redo(): P;
  reset(project: P): P;
}
export function createHistory<P extends Editable>(project: P, limit?: number): History<P>;
