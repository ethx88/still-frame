// The native guide keeps its existing angle; this helper is for CSS on Web.
export const FRAME_GUIDE_ANGLE = 160;

export function webFrameGuideAngle(width: number, height: number): number {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0)
    return FRAME_GUIDE_ANGLE;
  // Renderer weight: (x/width + y/height)/2. In CSS the projection of
  // equal normalized x/y steps then needs width*sin(a) = -height*cos(a).
  return 180 - Math.atan2(height, width) * (180 / Math.PI);
}

