<!-- src/components/pos/PosHelpModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="tExt.title"
    size="xl"
    panel-class="max-w-4xl"
    body-class="p-5"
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

    <template #footer>
      <div class="flex items-center justify-between gap-4">
        <p class="text-[11px] font-bold text-muted">{{ tExt.footerHint }}</p>
        <AppButton variant="primary" size="md" @click="$emit('close')">{{ tExt.btnClose }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed } from "vue";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { localize } from "../../composables/useI18n";

defineProps({
  visible: { type: Boolean, default: false },
});
defineEmits(["close"]);

const tExt = computed(() =>
  localize({
    title: "Atajos de Facturación",
    sale: "Búsqueda y cliente",
    cash: "Ventas y cobros",
    payment: "Cobro",
    cart: "Carrito",
    searchFocus: "Buscar producto",
    searchResult: "Moverse entre resultados",
    addProduct: "Agregar producto",
    changeRow: "Cambiar línea del carrito",
    qty: "Ajustar cantidad",
    removeLine: "Quitar línea seleccionada",
    clearCart: "Vaciar carrito",
    client: "Buscar cliente",
    hold: "Pausar venta",
    recall: "Recuperar venta en espera",
    history: "Historial de ventas",
    overdue: "Cuentas por cobrar vencidas",
    quotes: "Cotizaciones",
    help: "Ver esta guía",
    charge: "Abrir cobro",
    channel1: "Punto de venta (Bs)",
    channel2: "Pago móvil (Bs)",
    channel3: "Efectivo Bs",
    channel4: "Efectivo USD",
    autoFill: "Completar monto que falta",
    confirm: "Confirmar cobro",
    close: "Cerrar ventana",
    footerHint: "Consejo: F5 está bloqueado para evitar que se recargue la página y se pierda la venta.",
    btnClose: "Entendido",
  }),
);

const groups = computed(() => [
  {
    title: tExt.value.sale,
    items: [
      { label: tExt.value.searchFocus, keys: "F2 o /" },
      { label: tExt.value.searchResult, keys: "↑ / ↓" },
      { label: tExt.value.addProduct, keys: "Enter" },
      { label: tExt.value.client, keys: "F3" },
    ],
  },
  {
    title: tExt.value.cash,
    items: [
      { label: tExt.value.hold, keys: "F4" },
      { label: tExt.value.recall, keys: "Shift + F4" },
      { label: tExt.value.history, keys: "F6" },
      { label: tExt.value.overdue, keys: "F7" },
      { label: tExt.value.quotes, keys: "F8" },
      { label: tExt.value.charge, keys: "F9" },
      { label: tExt.value.help, keys: "F1" },
    ],
  },
  {
    title: tExt.value.payment,
    items: [
      { label: tExt.value.channel1, keys: "Alt + 1" },
      { label: tExt.value.channel2, keys: "Alt + 2" },
      { label: tExt.value.channel3, keys: "Alt + 3" },
      { label: tExt.value.channel4, keys: "Alt + 4" },
      { label: tExt.value.autoFill, keys: "Space" },
      { label: tExt.value.confirm, keys: "Ctrl + Enter" },
      { label: tExt.value.close, keys: "Esc" },
    ],
  },
  {
    title: tExt.value.cart,
    items: [
      { label: tExt.value.changeRow, keys: "↑ / ↓" },
      { label: tExt.value.qty, keys: "+ / -" },
      { label: tExt.value.removeLine, keys: "Delete" },
      { label: tExt.value.clearCart, keys: "Alt + Delete" },
    ],
  },
]);
</script>
