import { computed, ref } from "vue";

export const CALIBRATION_LIMIT = 10;
export const CALIBRATION_STEP = 0.5;

export function clampCalibration(value, limit = CALIBRATION_LIMIT) {
  const number = Number(value);
  if (!Number.isFinite(number)) return 0;
  return Math.round(Math.max(-limit, Math.min(limit, number)) * 100) / 100;
}

export function snapCalibration(value, step = CALIBRATION_STEP, limit = CALIBRATION_LIMIT) {
  return clampCalibration(Math.round(value / step) * step, limit);
}

export function formatCalibration(value) {
  const number = Number(value) || 0;
  if (Math.abs(number) < 0.001) return "0.0";
  return `${number > 0 ? "+" : ""}${number.toFixed(1)}`;
}

/**
 * Manages printer offset calibration state stored in the template's `meta` block.
 */
export function useCalibration(draft) {
  const calibrationMode = ref(false);

  function calibrationMetaBlock() {
    if (!draft.value || !Array.isArray(draft.value.blocks)) return null;
    return draft.value.blocks.find((block) => block && block.type === "meta") || null;
  }

  function ensureCalibrationMetaBlock() {
    if (!draft.value) return null;
    if (!Array.isArray(draft.value.blocks)) draft.value.blocks = [];
    let block = calibrationMetaBlock();
    if (!block) {
      block = { type: "meta", enabled: true, options: { offset_x_mm: 0, offset_y_mm: 0 } };
      draft.value.blocks.push(block);
    }
    if (!block.options || typeof block.options !== "object") block.options = {};
    return block;
  }

  function currentCalibration(key) {
    const block = calibrationMetaBlock();
    return clampCalibration(block?.options?.[key]);
  }

  function setCalibrationOffsets(x, y) {
    const block = ensureCalibrationMetaBlock();
    if (!block) return;
    block.options.offset_x_mm = clampCalibration(x);
    block.options.offset_y_mm = clampCalibration(y);
  }

  const calibrationX = computed(() => currentCalibration("offset_x_mm"));
  const calibrationY = computed(() => currentCalibration("offset_y_mm"));

  function nudgeCalibration(dx, dy) {
    setCalibrationOffsets(calibrationX.value + dx, calibrationY.value + dy);
  }

  function resetCalibration() {
    setCalibrationOffsets(0, 0);
  }

  function toggleCalibration() {
    calibrationMode.value = !calibrationMode.value;
  }

  return {
    calibrationMode,
    calibrationX,
    calibrationY,
    calibrationMetaBlock,
    ensureCalibrationMetaBlock,
    clampCalibration,
    snapCalibration,
    currentCalibration,
    setCalibrationOffsets,
    nudgeCalibration,
    resetCalibration,
    formatCalibration,
    toggleCalibration,
  };
}
