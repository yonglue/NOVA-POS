import { getCurrentInstance, onBeforeUnmount } from "vue";
import { createPreviewIframeBridge } from "./usePreviewIframeBridge";
import { localize } from "./useI18n";
import { measurePreviewOverflow, paginateA4Preview as paginateA4PreviewDoc } from "../utils/print/previewDom";

/**
 * 预览 iframe 桥接装配与生命周期：组合块级拖拽/列宽/校准交互与自由排版交互，
 * 并提供 A4 分页、溢出检测和区块重排辅助。
 */
export function usePrintTemplatePreviewBridge(ctx) {
  const {
    A4_LAYOUT_BLOCKS,
    draft,
    focusBlock,
    layoutPositions,
    previewOverflow,
    previewOverflowBlockTypes,
  } = ctx;

  function paginateA4Preview(doc) {
    return paginateA4PreviewDoc(doc, draft.value?.elements || []);
  }

  function refreshPreviewOverflow(doc) {
    const { count, overflowBlockTypes } = measurePreviewOverflow(doc, localize("Excede el bloque"));
    previewOverflow.value = count;
    previewOverflowBlockTypes.value = overflowBlockTypes;
  }

  function a4BoxesComplete(blocks) {
    const map = layoutPositions(false) || {};
    return blocks.every((el) => {
      const type = el.getAttribute("data-block-type") || "";
      if (!A4_LAYOUT_BLOCKS.includes(type)) return true;
      const box = map[type];
      return Boolean(
        box &&
          Number.isFinite(Number(box.x_mm)) &&
          Number.isFinite(Number(box.y_mm)) &&
          Number(box.w_mm) > 0 &&
          Number(box.h_mm) > 0,
      );
    });
  }

  function reorderByType(fromType, targetType, below) {
    if (!draft.value) return;
    const list = draft.value.blocks;
    const from = list.findIndex((b) => b.type === fromType);
    const target = list.findIndex((b) => b.type === targetType);
    if (from < 0 || target < 0 || from === target) return;
    let to = below ? target + 1 : target;
    if (from < to) to -= 1;
    const [block] = list.splice(from, 1);
    list.splice(Math.max(0, Math.min(list.length, to)), 0, block);
  }

  const previewIframeBridge = createPreviewIframeBridge({
    ...ctx,
    paginateA4Preview,
    refreshPreviewOverflow,
    a4BoxesComplete,
    reorderByType,
    focusBlock,
  });

  function onPreviewLoad() {
    previewIframeBridge.onPreviewLoad();
  }

  if (getCurrentInstance()) {
    onBeforeUnmount(() => {
      previewIframeBridge.cleanupPreview();
    });
  }

  return {
    a4BoxesComplete,
    onPreviewLoad,
    paginateA4Preview,
    previewIframeBridge,
    refreshPreviewOverflow,
    reorderByType,
  };
}
