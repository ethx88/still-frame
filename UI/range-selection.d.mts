import type { Segment, Span } from "../Core/timeline.mjs";

export function buildRangeSelection(segments: readonly Segment[]): (start: number, end: number) => {
  picked: number;
  hasMedia: boolean;
  rate: number | null;
};
export function canSplitAt(segments: readonly Span[], time: number): boolean;
export function keepsMediaOutside(segments: readonly Span[], start: number, end: number): boolean;
