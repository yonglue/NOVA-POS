<!-- src/components/procurement/SupplierPaymentModal.vue -->
<!--
  采购单行内「登记付款」。

  为什么不复用 SuppliersView 的付款抽屉：那套是"供应商级"付款（可跨单按 FIFO
  自动核销、可手工分配），挂在供应商页。仓管在收货现场只想给这一张单付一笔，
  跳页面会丢上下文。这里只做定向核销（MANUAL + 单条 allocation），走同一个
  POST /api/suppliers/{id}/pay，校验口径与后端保持一致：
    * 金额必须 > 0
    * 凭证必传（后端强制 attachment_url 以 /uploads/ 开头）
    * 不超过该供应商当前总欠款
-->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Registrar pago al proveedor')"
    size="md"
    body-class="p-6 space-y-4"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="rounded-xl border border-line bg-surface-raised/60 p-3 text-xs">
      <div class="flex items-center justify-between gap-3">
        <span class="font-semibold text-secondary">{{ supplierName || "—" }}</span>
        <span class="font-mono text-muted">
          {{ $tv("Deuda total") }}: <span class="font-bold text-danger">{{ formatMoney(supplierDebt) }}</span>
        </span>
      </div>
      <div class="mt-2 flex items-center justify-between gap-3 border-t border-line/60 pt-2">
        <span class="text-muted">{{ poNo }} · {{ $tv("Saldo de esta orden") }}</span>
        <span class="font-mono font-bold text-warning">{{ formatMoney(maxAmount) }}</span>
      </div>
    </div>

    <div class="grid grid-cols-2 gap-4">
      <div>
        <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Monto a pagar") }} *</label>
        <input
          v-model.number="form.amount"
          type="number"
          step="0.01"
          min="0"
          class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
        />
      </div>
      <div>
        <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Moneda") }}</label>
        <select
          v-model="form.currency"
          class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm font-bold text-primary outline-none focus:border-accent"
        >
          <option value="USD">USD ($)</option>
          <option value="BS">Bs</option>
          <option value="USDT">USDT</option>
        </select>
      </div>
    </div>

    <div v-if="form.currency === 'BS'" class="rounded-xl border border-line bg-surface-raised/60 p-3">
      <div class="flex items-end gap-3">
        <div class="flex-1">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Tasa de Cambio (Bs/$)") }}</label>
          <input
            v-model.number="form.exchange_rate"
            type="number"
            step="0.01"
            min="0"
            class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
          />
        </div>
        <div class="pb-2 text-right">
          <div class="text-[11px] text-muted">{{ $tv("Equivale a") }}</div>
          <div class="font-mono text-base font-bold text-success">{{ formatMoney(amountUsd) }}</div>
        </div>
      </div>
      <p class="mt-1 text-[11px] text-muted">
        {{ $tv("El sistema registra el pago en USD con esta tasa; queda como foto del día.") }}
      </p>
    </div>

    <div class="grid grid-cols-2 gap-4">
      <div>
        <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Método de Pago") }}</label>
        <select
          v-model="form.payment_method"
          class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm font-bold text-primary outline-none focus:border-accent"
        >
          <option value="Efectivo USD">{{ $tv("Efectivo USD") }}</option>
          <option value="Efectivo Bs">{{ $tv("Efectivo Bs") }}</option>
          <option value="Pago Móvil">{{ $tv("Pago Móvil") }}</option>
          <option value="Transferencia">{{ $tv("Transferencia") }}</option>
          <option value="Zelle">Zelle</option>
        </select>
      </div>
      <div>
        <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Referencia") }}</label>
        <input
          v-model="form.reference_no"
          type="text"
          class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
          placeholder="0000"
        />
      </div>
    </div>

    <div>
      <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Comprobante") }} *</label>
      <div class="flex items-center gap-3">
        <label
          class="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs font-semibold text-primary"
        >
          <Upload :size="14" />
          {{ proofUploading ? $tv("Subiendo…") : $tv("Adjuntar archivo") }}
          <input type="file" class="hidden" accept="image/*,application/pdf" @change="uploadProof" />
        </label>
        <span v-if="form.attachment_name" class="truncate text-xs text-success">{{ form.attachment_name }}</span>
        <span v-else class="text-xs text-muted">{{ $tv("Obligatorio para respaldar el pago") }}</span>
      </div>
    </div>

    <p v-if="error" class="rounded-lg bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">{{ error }}</p>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="$emit('update:visible', false)">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton variant="primary" size="md" write-action :loading="submitting" @click="submit">
          {{ $tv("Registrar pago") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Upload } from "lucide-vue-next";

import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { localize, localizeTemplate } from "../../composables/useI18n";
import { useNotifications } from "../../composables/useNotifications";

const props = defineProps({
  visible: { type: Boolean, default: false },
  purchaseOrder: { type: Object, default: null },
  supplierName: { type: String, default: "" },
  supplierDebt: { type: Number, default: 0 },
});
const emit = defineEmits(["update:visible", "paid"]);

const { showToast } = useNotifications();

const submitting = ref(false);
const proofUploading = ref(false);
const error = ref("");

const poNo = computed(() => props.purchaseOrder?.po_no || "");
// 本单还能付多少：订单总额 - 已付，且不超过供应商总欠款
const maxAmount = computed(() => {
  const order = props.purchaseOrder || {};
  const unpaid = Number(order.total_amount_usd || 0) - Number(order.paid_amount_usd || 0);
  const debt = Number(props.supplierDebt || 0);
  return Math.max(0, Math.floor(Math.min(unpaid, debt) * 100) / 100);
});

const blank = () => ({
  amount: 0,
  currency: "USD",
  exchange_rate: 0,
  payment_method: "Efectivo USD",
  reference_no: "",
  attachment_url: "",
  attachment_name: "",
  request_id:
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : Date.now().toString(36),
});
const form = ref(blank());

watch(
  () => props.visible,
  (open) => {
    if (!open) return;
    form.value = blank();
    form.value.amount = maxAmount.value;
    error.value = "";
  },
);

const amountUsd = computed(() => {
  const amount = Number(form.value.amount) || 0;
  if (form.value.currency === "USD" || form.value.currency === "USDT") return amount;
  const rate = Number(form.value.exchange_rate) || 0;
  return rate > 0 ? Math.round((amount / rate) * 100) / 100 : 0;
});

const uploadProof = async (event) => {
  const file = event?.target?.files?.[0];
  if (!file) return;
  if (file.size > 10 * 1024 * 1024) {
    showToast(localize("El comprobante supera 10MB"), "error");
    event.target.value = "";
    return;
  }
  proofUploading.value = true;
  try {
    const body = new FormData();
    body.append("file", file);
    const res = await apiFetch("/api/suppliers/payment-attachment", { method: "POST", body });
    if (res.ok) {
      const data = await res.json();
      form.value.attachment_url = data.url;
      form.value.attachment_name = data.name;
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("No se pudo subir el comprobante"), "error");
  } finally {
    proofUploading.value = false;
    if (event?.target) event.target.value = "";
  }
};

const submit = async () => {
  error.value = "";
  if (!(Number(form.value.amount) > 0)) {
    error.value = localize("Ingrese un monto válido");
    return;
  }
  if (!form.value.attachment_url) {
    error.value = localize("El comprobante de pago es obligatorio");
    return;
  }
  if (form.value.currency === "BS" && !(Number(form.value.exchange_rate) > 0)) {
    error.value = localize("Indique la tasa de cambio");
    return;
  }
  if (amountUsd.value > maxAmount.value + 0.005) {
    error.value = localizeTemplate("El monto supera el saldo de la orden ({amount})", {
      amount: formatMoney(maxAmount.value),
    });
    return;
  }

  const supplierId = props.purchaseOrder?.supplier_id;
  if (!supplierId) {
    error.value = localize("Orden sin proveedor");
    return;
  }

  const payload = {
    amount_paid: Number(form.value.amount),
    currency: form.value.currency,
    payment_method: form.value.payment_method,
    reference_no: form.value.reference_no,
    allocation_mode: "MANUAL",
    attachment_url: form.value.attachment_url,
    attachment_name: form.value.attachment_name,
    request_id: form.value.request_id,
    allocations: [
      { purchase_order_id: props.purchaseOrder.id, amount_usd: amountUsd.value },
    ],
  };
  if (form.value.currency === "BS") payload.exchange_rate = Number(form.value.exchange_rate) || 0;

  submitting.value = true;
  try {
    const res = await apiFetch(`/api/suppliers/${supplierId}/pay`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      showToast(localize("Pago registrado"), "success");
      emit("update:visible", false);
      emit("paid", await res.json());
    } else {
      error.value = await readApiError(res);
    }
  } catch (e) {
    error.value = localize("No se pudo registrar el pago");
  } finally {
    submitting.value = false;
  }
};
</script>
