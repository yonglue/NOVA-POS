<!-- src/components/FiscalCashierView.vue -->
<script setup>
import { defineAsyncComponent, ref } from "vue";
import PosView from "./PosView.vue";
import BaseModal from "./ui/BaseModal.vue";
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

const FiscalInvoiceView = defineAsyncComponent(() => import("./FiscalInvoiceView.vue"));

const { showToast } = useNotifications();
// 正单收银台使用独立购物车，避免与 Presupuestos 的购物车串单。
const cartItems = ref([]);
const queueVisible = ref(false);

// PosView 通过事件回传购物车变更；父级原地改写同一数组，保持行引用与输入焦点。
const replaceCartItems = (items = []) => {
  cartItems.value.splice(0, cartItems.value.length, ...items.map((item) => ({ ...item })));
};
const pushCartItem = (item) => {
  cartItems.value.push(item);
};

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
    @replace-cart="replaceCartItems"
    @push-cart-item="pushCartItem"
    @open-fiscal-queue="openFiscalQueue"
    @exit-pos="$emit('exit-pos')"
    @refresh-clients="$emit('refresh-clients')"
    @generate-quote="$emit('refresh')"
    @device-ready="$emit('refresh')"
  />

  <BaseModal
    :visible="queueVisible"
    :title="$tv('Facturas fiscales')"
    size="3xl"
    body-class="p-0"
    panel-class="max-h-[92vh]"
    @close="queueVisible = false"
  >
    <div class="min-h-[420px] p-4 md:p-6">
      <p class="mb-4 text-xs text-muted">{{ $tv("Consulte facturas emitidas y notas de crédito.") }}</p>
      <FiscalInvoiceView @toast="({ message, type }) => showToast(message, type)" />
    </div>
  </BaseModal>
</template>
