import { expect, test } from "nsh/test";
import { FRAME_GUIDE_ANGLE, webFrameGuideAngle } from "./frame-guide";

test("Source guide weights both normalized axes equally at fitted Web sizes", () => {
  expect(webFrameGuideAngle(202, 202)).toBe(135);
  for (const [w, h] of [[161.6, 202], [288, 162], [336, 210], [104, 185], [1436, 806]]) {
    const angle = webFrameGuideAngle(w, h) * Math.PI / 180;
    const x = w * Math.sin(angle), y = -h * Math.cos(angle);
    expect(Math.abs(x / (x + y) - .5) < 1e-12).toBe(true);
  }
});

test("Source guide handles invalid or not-yet-laid-out dimensions with the existing angle", () => {
  for (const [w, h] of [[0, 300], [400, 0], [-1, 100], [1, NaN], [Infinity, 1]]) {
    expect(webFrameGuideAngle(w, h)).toBe(FRAME_GUIDE_ANGLE);
  }
  expect(FRAME_GUIDE_ANGLE).toBe(160);
});

