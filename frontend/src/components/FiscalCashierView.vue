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
const queueTab = ref("pending");

// 唯一入口：有待开票就落在「Pendientes」，一张都不欠就直接看「Facturas emitidas」。
const openFiscalQueue = async () => {
  queueTab.value = "pending";
  try {
    const res = await apiFetch("/api/fiscal/pending-invoices?limit=1");
    if (res.ok) {
      const data = await res.json();
      if (!(data.total > 0)) queueTab.value = "issued";
    }
  } catch (e) {
    // 取不到就按 pending 打开，页面里再判一次
  }
  queueVisible.value = true;
};

// 唯一税控出票入口在 Facturación：共享 POS 只下单，这里负责请求开票。
// 失败时订单保持 PENDING，可在弹层队列里重试或回填。
const requestFiscalInvoice = async ({ orderId, consumidorFinal }) => {
  try {
    const res = await apiFetch(`/api/fiscal/orders/${orderId}/invoice`, {
      method: "POST",
      body: JSON.stringify({
        reason: "Facturación checkout",
        consumidor_final: Boolean(consumidorFinal),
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
      class="fixed inset-0 z-[95] flex bg-black/40 p-2 backdrop-blur-[2px] md:p-6"
      @click.self="queueVisible = false"
    >
      <div class="mx-auto h-full w-full max-w-6xl overflow-y-auto rounded-2xl border border-line bg-surface p-4 shadow-2xl">
        <div class="mb-3 flex items-center justify-end">
          <button
            type="button"
            class="rounded-lg border border-line bg-surface-raised p-2 text-muted hover:text-primary"
            @click="queueVisible = false"
          >
            <X :size="18" />
          </button>
        </div>
        <FiscalInvoiceView :default-tab="queueTab" @toast="({ message, type }) => showToast(message, type)" />
      </div>
    </div>
  </Teleport>
</template>
