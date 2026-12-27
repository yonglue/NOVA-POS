import { ref, computed } from "vue";

/**
 * 收银台 Detal/Mayor 切换确认：空车直接切；有商品时先确认，确认后清空商品并保留客户/折扣。
 */
export function usePosModeSwitch({ cartItems, isMayor, emit, selectedCartIndex, localize }) {
// 模式切换（Ctrl+M）：空车直切；车里有货先询问，确认后清空再切，客户保留。
const modeSwitchConfirmVisible = ref(false);
const pendingSaleMode = ref(null);
const modeSwitchConfirmMessage = computed(() =>
  localize(
    pendingSaleMode.value === "mayor"
      ? "¿Vaciar el carrito y cambiar a Mayor? Si desea conservar la venta, pausarla con F8."
      : "¿Vaciar el carrito y cambiar a Detal? Si desea conservar la venta, pausarla con F8.",
  ),
);
const requestSwitchSaleMode = (target) => {
  if (!target) return;
  const alreadyThere = target === "mayor" ? isMayor.value : !isMayor.value;
  if (alreadyThere) return;
  if (cartItems.value.length === 0) {
    emit("switch-sale-mode", target);
    return;
  }
  pendingSaleMode.value = target;
  modeSwitchConfirmVisible.value = true;
};
const executeSwitchSaleMode = () => {
  const target = pendingSaleMode.value;
  modeSwitchConfirmVisible.value = false;
  pendingSaleMode.value = null;
  if (!target) return;
  // 只清商品行，客户与折扣保留
  emit("clear-cart");
  selectedCartIndex.value = 0;
  emit("switch-sale-mode", target);
};

  return {
    modeSwitchConfirmVisible,
    pendingSaleMode,
    modeSwitchConfirmMessage,
    requestSwitchSaleMode,
    executeSwitchSaleMode,
  };
}
