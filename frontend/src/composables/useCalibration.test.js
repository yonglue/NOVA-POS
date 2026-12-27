import { describe, expect, it } from "vitest";
import { ref } from "vue";
import {
  clampCalibration,
  formatCalibration,
  snapCalibration,
  useCalibration,
} from "./useCalibration";

describe("useCalibration helpers", () => {
  it("clamps, snaps, and formats calibration offsets", () => {
    expect(clampCalibration(99)).toBe(10);
    expect(clampCalibration(-99)).toBe(-10);
    expect(clampCalibration("bad")).toBe(0);
    expect(snapCalibration(1.24)).toBe(1);
    expect(snapCalibration(-1.26)).toBe(-1.5);
    expect(formatCalibration(0)).toBe("0.0");
    expect(formatCalibration(1.25)).toBe("+1.3");
    expect(formatCalibration(-0.5)).toBe("-0.5");
  });

  it("creates meta block lazily and persists offsets", () => {
    const draft = ref({ blocks: [{ type: "header" }] });
    const cal = useCalibration(draft);
    expect(cal.calibrationX.value).toBe(0);
    expect(cal.calibrationMetaBlock()).toBeNull();

    cal.nudgeCalibration(2.2, -3.6);
    const block = cal.calibrationMetaBlock();
    expect(block).toBeTruthy();
    expect(block.options.offset_x_mm).toBe(2.2);
    expect(block.options.offset_y_mm).toBe(-3.6);
    expect(cal.calibrationX.value).toBe(2.2);
    expect(cal.calibrationY.value).toBe(-3.6);

    cal.resetCalibration();
    expect(cal.calibrationX.value).toBe(0);
    expect(cal.calibrationY.value).toBe(0);

    cal.toggleCalibration();
    expect(cal.calibrationMode.value).toBe(true);
  });
});