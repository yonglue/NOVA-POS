import { nextTick } from "vue";
import { normalizeQty } from "../utils/quantity";

/** 收银台购物车键盘/鼠标辅助操作：选中行移动、改数量、扫码报错、聚焦扫码框。 */
export function usePosCartActions({
  props,
  selectedCartIndex,
  cartTableRef,
  lastScan,
  showScanError,
  showToast,
  tExt,
  scanBarRef,
}) {
  const moveCartSelection = (delta) => {
    const length = props.cartItems.length;
    if (!length) return;
    const current =
      selectedCartIndex.value < 0
        ? (delta > 0 ? 0 : length - 1)
        : selectedCartIndex.value;
    selectedCartIndex.value = Math.min(
      length - 1,
      Math.max(0, current + (selectedCartIndex.value < 0 ? 0 : delta)),
    );
    nextTick(() => cartTableRef.value?.scrollToCartIndex?.(selectedCartIndex.value));
  };

  const adjustSelectedQty = (delta) => {
    const index = selectedCartIndex.value;
    const item = props.cartItems[index];
    if (!item) return;
    cartTableRef.value?.adjustQty(index, delta);
    const allowDecimal =
      (item.unit_code || "base") === "base" &&
      Boolean(item.base_unit_allows_decimal);
    lastScan.value = {
      status: "ok",
      code: item.code || "",
      name: item.name || "",
      quantity: normalizeQty(Number(item.quantity || 1) + delta, {
        allowDecimal,
        min: allowDecimal ? 0.001 : 1,
      }),
    };
    nextTick(() => cartTableRef.value?.scrollToCartIndex?.(index));
  };

  const handleStockError = (part) => {
    showScanError(part?.code || "", tExt.value.toastStockError);
    showToast(`${tExt.value.toastStockError}: ${part?.code || ""}`, "error");
  };

  const focusSearch = () => {
    nextTick(() => scanBarRef.value?.focus?.());
  };

  return { moveCartSelection, adjustSelectedQty, handleStockError, focusSearch };
}
