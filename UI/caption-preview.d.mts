import type { Caption, Span } from "../Core/timeline.mjs";
import type { CaptionRun } from "./caption-lane.mjs";

export function buildCaptionPreview(cues: readonly Caption[]): (time: number) => string;
export function buildLaneHitIndex(clips: readonly Span[]): (time: number) => number;
export function buildClusterSelection(runs: readonly CaptionRun[], count: number): (index: number) => boolean;
