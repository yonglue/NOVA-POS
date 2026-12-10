<!-- src/components/FiscalCashierView.vue -->
<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";
import { X } from "lucide-vue-next";
import PosView from "./PosView.vue";
import FiscalInvoiceView from "./FiscalInvoiceView.vue";
import { useNotifications } from "../composables/useNotifications";
import { localize } from "../composables/useI18n";
import { apiFetch } from "../utils/api";

defineProps({
  partsList: Array,
  clientsList: Array,
  bcvRate: Number,
  bcvRateMeta: { type: Object, default: () => ({}) },
  currentDateTime: String,
  currentUser: Object,
  canViewSalesHistory: { type: Boolean, default: true },
  canCloseCash: { type: Boolean, default: true },
  canViewCashClose: { type: Boolean, default: true },
});

defineEmits(["exit-pos", "refresh-clients", "refresh"]);

const { showToast } = useNotifications();
// 正单收银台使用独立购物车，避免与 Presupuestos 的购物车串单。
const cartItems = ref([]);
const queueVisible = ref(false);

// 待处理单据走与 Detal 共用的挂单池；这里只保留已开票税票历史。
const openFiscalQueue = () => {
  queueVisible.value = true;
};

// 唯一税控出票入口在 Facturación：共享 POS 只下单，这里负责请求开票。
// 税控单必须选建档客户，consumidor_final 仅为旧客户端兼容字段，恒为 false。
const requestFiscalInvoice = async ({ orderId }) => {
  try {
    const res = await apiFetch(`/api/fiscal/orders/${orderId}/invoice`, {
      method: "POST",
      body: JSON.stringify({
        reason: "Facturación checkout",
        consumidor_final: false,
      }),
    });
    const body = await res.json().catch(() => ({}));
    if (res.ok) return { document: body.document || null };
    const detail = body?.detail;
    const message =
      (detail && typeof detail === "object" && detail.message) ||
      (typeof detail === "string" ? detail : "") ||
      localize("No se pudo emitir la factura fiscal. Revise Facturación.");
    return { error: message };
  } catch (err) {
    return {
      error: err?.message || localize("No se pudo emitir la factura fiscal. Revise Facturación."),
    };
  }
};

// 开票队列弹层补 Esc：和 POS 其它弹窗一致，不必去找右上角关闭
const onEsc = (e) => {
  if (e.key === "Escape" && queueVisible.value) {
    e.preventDefault();
    e.stopPropagation();
    queueVisible.value = false;
  }
};
onMounted(() => window.addEventListener("keydown", onEsc, true));
onBeforeUnmount(() => window.removeEventListener("keydown", onEsc, true));
</script>

<template>
  <PosView
    mode="detal"
    :fiscalCheckout="true"
    :requestFiscalInvoice="requestFiscalInvoice"
    :partsList="partsList"
    :clientsList="clientsList"
    :cartItems="cartItems"
    :bcvRate="bcvRate"
    :bcvRateMeta="bcvRateMeta"
    :currentDateTime="currentDateTime"
    :currentUser="currentUser"
    :can-view-sales-history="canViewSalesHistory"
    :can-close-cash="canCloseCash"
    :can-view-cash-close="canViewCashClose"
    @clear-cart="cartItems = []"
    @open-fiscal-queue="openFiscalQueue"
    @exit-pos="$emit('exit-pos')"
    @refresh-clients="$emit('refresh-clients')"
    @generate-quote="$emit('refresh')"
  />

  <Teleport to="body">
    <div
      v-if="queueVisible"
      class="fixed inset-0 z-[95] flex items-center justify-center bg-black/40 p-2 backdrop-blur-[2px] md:p-6"
      @click.self="queueVisible = false"
    >
      <div class="mx-auto flex max-h-full min-h-[420px] w-full max-w-[1280px] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl">
        <header class="flex shrink-0 items-center justify-between gap-4 border-b border-line px-6 py-4">
          <div>
            <h2 class="text-lg font-black text-primary">{{ $tv("Facturas fiscales") }}</h2>
            <p class="mt-0.5 text-xs text-muted">{{ $tv("Consulte facturas emitidas, notas de crédito y pedidos por facturar.") }}</p>
          </div>
          <button
            type="button"
            class="rounded-lg border border-line bg-surface-raised p-2 text-muted hover:text-primary"
            @click="queueVisible = false"
          >
            <X :size="18" />
          </button>
        </header>
        <div class="min-h-0 flex-1 overflow-y-auto p-4 md:p-6">
          <FiscalInvoiceView @toast="({ message, type }) => showToast(message, type)" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
