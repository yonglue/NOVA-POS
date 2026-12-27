// @ts-check
/** 内置模板预设的应用 / 匹配工具（纯函数，方便单元测试）。 */

const clone = (value) => JSON.parse(JSON.stringify(value ?? null));

const TEXT_FIELDS = {
  header: ["title_text", "watermark_text", "text"],
  items: ["label_item_no", "label_code", "label_unit_price", "label_qty", "label_total"],
  payments: ["title"],
  notes: ["text"],
  signatures: ["first_label", "second_label", "third_label", "left_label", "right_label"],
  footer: ["text", "thanks_text", "qr_text"],
};

const blockMap = (body) => {
  const map = {};
  for (const block of body?.blocks || []) {
    if (block && block.type) map[block.type] = block;
  }
  return map;
};

/**
 * 把预设 body 应用到当前草稿：
 * - 版式、区块开关、字体与字段显示来自预设；
 * - 用户已填写的文案（页脚、感谢语、标题、自定义列名、签名标签）与标签纸尺寸保留；
 * - 清除手工 positions，避免旧的自由排版盖住预设版式；
 * - 保留打印份数等通用设置。
 */
export function applyPresetToDraft(currentDraft, presetBody, family = "") {
  if (!presetBody || typeof presetBody !== "object") return currentDraft;
  const next = clone(presetBody);
  const current = currentDraft || {};
  if (current.settings && next) next.settings = clone(current.settings);
  if (current.orientation && next) next.orientation = current.orientation;
  if (family === "label" && current.paper_size) next.paper_size = clone(current.paper_size);
  if (next) delete next.positions;

  const currentBlocks = blockMap(current);
  const nextBlocks = blockMap(next);
  for (const [blockType, keys] of Object.entries(TEXT_FIELDS)) {
    const curBlock = currentBlocks[blockType];
    const nextBlock = nextBlocks[blockType];
    if (!curBlock?.options || !nextBlock?.options) continue;
    for (const key of keys) {
      const value = curBlock.options[key];
      if (typeof value === "string" && value.trim() && key in nextBlock.options) {
        nextBlock.options[key] = value;
      }
    }
  }

  const currentCols = currentBlocks.items?.options?.columns;
  const nextCols = nextBlocks.items?.options?.columns;
  if (Array.isArray(currentCols) && Array.isArray(nextCols)) {
    const byKey = new Map(currentCols.map((col) => [col?.key, col]));
    for (const col of nextCols) {
      const old = byKey.get(col?.key);
      if (!old) continue;
      if (typeof old.label === "string" && old.label && "label" in col) col.label = old.label;
      if (Number.isFinite(Number(old.width)) && Number(old.width) > 0 && "width" in col) col.width = Number(old.width);
      if (old.align && old.align !== "auto" && "align" in col) col.align = old.align;
    }
  }
  return next;
}

const stripTextFields = (options, blockType) => {
  for (const key of TEXT_FIELDS[blockType] || []) delete options[key];
};

/** 只比较「版式」：忽略文案字段、列自定义宽度/对齐/标题、标签纸尺寸、打印份数与手工 positions。 */
export function styleSignature(body, family = "") {
  if (!body) return "";
  const copy = clone(body);
  delete copy.settings;
  delete copy.positions;
  delete copy.orientation;
  if (family === "label") delete copy.paper_size;
  copy.blocks = (copy.blocks || []).map((block) => {
    const options = { ...(block.options || {}) };
    stripTextFields(options, block.type);
    if (block.type === "items" && Array.isArray(options.columns)) {
      options.columns = options.columns.map((col) => ({ key: col?.key, visible: Boolean(col?.visible) }));
    }
    return { type: block.type, enabled: Boolean(block.enabled), options };
  });
  return JSON.stringify(copy);
}

/** 当前草稿是否与某预设版式一致（文案、列宽、标签纸尺寸差异不算）。 */
export function presetMatchesDraft(draft, presetBody, family = "") {
  if (!draft || !presetBody) return false;
  return styleSignature(draft, family) === styleSignature(presetBody, family);
}
