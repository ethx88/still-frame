import type { Span } from "../Core/timeline.mjs";

export interface CaptionRun extends Span {
  index: number;
  lastIndex: number;
  small: boolean;
  cluster: boolean;
}
export function captionLaneRuns(clips: readonly Span[], duration: number, width: number): CaptionRun[] | null;
