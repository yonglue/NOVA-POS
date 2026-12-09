<!-- src/components/pos/PosHelpModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="tExt.title"
    size="standard"
    body-class="p-6"
    @update:visible="$emit('update:visible', $event)"
    @close="$emit('close')"
  >
    <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
      <section
        v-for="group in groups"
        :key="group.title"
        class="rounded-xl border border-line bg-surface p-4"
      >
        <h3 class="mb-3 text-[11px] font-black uppercase tracking-[0.14em] text-muted">{{ group.title }}</h3>
        <div class="space-y-2">
          <div
            v-for="item in group.items"
            :key="item.keys"
            class="flex items-center justify-between gap-3 rounded-lg bg-surface-raised px-3 py-2"
          >
            <span class="text-xs font-bold text-primary">{{ item.label }}</span>
            <span class="shrink-0 rounded-md border border-line bg-surface px-2 py-0.5 font-mono text-[11px] font-black text-accent">
              {{ item.keys }}
            </span>
          </div>
        </div>
      </section>
    </div>

    <template #footer-meta>
      <p class="text-[11px] font-bold text-muted">{{ tExt.footerHint }}</p>
    </template>

    <template #footer>
      <AppButton variant="secondary" size="lg" @click="$emit('close')">{{ $tv('Cerrar') }}</AppButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  showOverdue: { type: Boolean, default: true },
  // 税控开票页不切模式、不挂单，对应两行不给看，免得照着按没反应
  showModeSwitch: { type: Boolean, default: true },
  showHold: { type: Boolean, default: true },
  showQuickCash: { type: Boolean, default: true },
  showCashClose: { type: Boolean, default: true },
  // Detal 价格只读，不再展示 F4 改价提示。
  showPriceEdit: { type: Boolean, default: true },
});
defineEmits(["close"]);

const tExt = computed(() =>
  localize({
    title: "Atajos de Detal / Mayor",
    sale: "Búsqueda y cliente",
    cash: "Ventas y cobros",
    payment: "Cobro",
    cart: "Carrito",
    searchFocus: "Enfocar línea de búsqueda",
    searchResult: "Elegir resultado",
    addProduct: "Agregar y pasar a la siguiente línea",
    changeRow: "Cambiar línea del carrito",
    qty: "Ajustar cantidad",
    editCell: "Código → Producto → Cantidad → Unidad → Precio",
    confirmCell: "Confirmar y bajar de línea",
    removeLine: "Borrar la línea actual",
    clearCart: "Vaciar el carrito completo",
    client: "Buscar cliente",
    switchMode: "Cambiar Detal / Mayor",
    hold: "Pausar / recuperar venta",
    history: "Historial de ventas",
    overdue: "Cuentas por cobrar vencidas",
    help: "Ver esta guía",
    cashClose: "Cierre de caja",
    charge: "Abrir cobro",
    reprint: "Reimprimir último ticket",
    drawer: "Abrir gaveta",
    quickCash: "Cobro rápido en efectivo",
    priceEdit: "Editar precio de la línea",
    channel1: "Punto de venta (Bs)",
    channel2: "Pago móvil (Bs)",
    channelBiopago: "Biopago (Bs)",
    channel3: "Efectivo Bs",
    channel4: "Efectivo USD",
    autoFill: "Completar monto que falta",
    confirm: "Confirmar cobro",
    payCurrency: "Alternar USD / Bs",
    discount: "Descuento de la venta",
    resetDiscount: "Restaurar descuento del cliente",
    refCode: "Número de referencia",
    close: "Cerrar",
    footerHint: "Consejo: F5 está bloqueado para evitar que se recargue la página y se pierda la venta.",
  }),
);

const visibleItems = (items) =>
  items.filter((item) => {
    if (item.overdueOnly && !props.showOverdue) return false;
    if (item.modeSwitchOnly && !props.showModeSwitch) return false;
    if (item.holdOnly && !props.showHold) return false;
    if (item.quickCashOnly && !props.showQuickCash) return false;
    if (item.cashCloseOnly && !props.showCashClose) return false;
    if (item.priceEditOnly && !props.showPriceEdit) return false;
    return true;
  });

const groups = computed(() => [
  {
    title: tExt.value.sale,
    items: visibleItems([
      { label: tExt.value.searchFocus, keys: "F2" },
      { label: tExt.value.searchResult, keys: "↑ / ↓" },
      { label: tExt.value.addProduct, keys: "Enter" },
      { label: tExt.value.client, keys: "F3" },
      { label: tExt.value.switchMode, keys: "Ctrl + M", modeSwitchOnly: true },
    ]),
  },
  {
    title: tExt.value.cash,
    items: visibleItems([
      { label: tExt.value.hold, keys: "F8", holdOnly: true },
      { label: tExt.value.charge, keys: "F9" },
      { label: tExt.value.quickCash, keys: "F12", quickCashOnly: true },
      { label: tExt.value.drawer, keys: "F11" },
      { label: tExt.value.reprint, keys: "F10" },
      { label: tExt.value.history, keys: "F6" },
      { label: tExt.value.cashClose, keys: "Alt + C", cashCloseOnly: true },
      { label: tExt.value.overdue, keys: "F7" },
      { label: tExt.value.help, keys: "F1" },
    ]),
  },
  {
    title: tExt.value.payment,
    items: [
      { label: tExt.value.channel1, keys: "F1" },
      { label: tExt.value.channel2, keys: "F2" },
      { label: tExt.value.channelBiopago, keys: "Shift + F2" },
      { label: tExt.value.channel3, keys: "F3" },
      { label: tExt.value.channel4, keys: "F4" },
      { label: tExt.value.payCurrency, keys: "F5" },
      { label: tExt.value.discount, keys: "F6" },
      { label: tExt.value.resetDiscount, keys: "F7" },
      { label: tExt.value.refCode, keys: "F8" },
      { label: tExt.value.autoFill, keys: "Space" },
      { label: tExt.value.confirm, keys: "Ctrl + Enter" },
      { label: tExt.value.close, keys: "Esc" },
    ],
  },
  {
    title: tExt.value.cart,
    items: [
      { label: tExt.value.changeRow, keys: "↑ / ↓" },
      { label: tExt.value.editCell, keys: "Tab / Shift + Tab" },
      { label: tExt.value.confirmCell, keys: "Enter" },
      { label: tExt.value.priceEdit, keys: "F4", priceEditOnly: true },
      { label: tExt.value.removeLine, keys: "Delete" },
      { label: tExt.value.clearCart, keys: "Alt + Delete" },
    ],
  },
]);
</script>
