<!-- src/components/FiscalInvoiceView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        v-model="activeTab"
        :items="[
          { value: 'pending', label: $tv('Pendientes de factura') },
          { value: 'issued', label: $tv('Facturas emitidas') },
        ]"
        size="md"
      />
      <AppButton variant="secondary" size="md" :icon="RefreshCw" :loading="loading" @click="loadAll">
        {{ $tv("Actualizar") }}
      </AppButton>
    </div>

    <div class="rounded-xl border border-line/80 bg-surface shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div class="w-64">
          <BaseSearchInput v-model="query" :placeholder="$tv('Buscar pedido o cliente...')" @search="loadPending" />
        </div>
        <div class="flex items-center gap-2 text-xs font-bold text-muted">
          <span class="inline-flex items-center gap-1 rounded-full bg-warning/10 px-2 py-1 text-warning">
            <Receipt :size="14" />
            {{ $tv("MODO MOCK") }}
          </span>
          <span>{{ pending.length }} {{ $tv("pendientes") }}</span>
        </div>
      </div>

      <BaseTable
        v-if="activeTab === 'pending'"
        :columns="pendingColumns"
        :data="pending"
        row-key="order_id"
        :empty-text="$tv('No hay pedidos pendientes de factura')"
        min-width="min-w-[980px]"
      >
        <template #cell-order_no="{ row }">
          <span class="font-mono font-bold text-primary">{{ row.order_no }}</span>
        </template>
        <template #cell-client_name="{ row }">
          <span class="font-semibold text-primary">{{ row.client_name }}</span>
        </template>
        <template #cell-sale_mode="{ row }">
          <span class="rounded-md bg-surface-raised px-2 py-0.5 text-[11px] font-bold uppercase text-secondary">
            {{ row.sale_mode }}
          </span>
        </template>
        <template #cell-total_bs="{ row }">
          <span class="font-mono font-bold text-primary">Bs {{ formatMoney(row.total_bs) }}</span>
        </template>
        <template #cell-total_usd="{ row }">
          <span class="font-mono text-secondary">$ {{ formatMoney(row.total_usd) }}</span>
        </template>
        <template #cell-actions="{ row }">
          <AppButton
            variant="success"
            size="xs"
            :icon="Receipt"
            write-action
            :loading="issuingId === row.order_id"
            @click.stop="openConfirm(row)"
          >
            {{ $tv("Emitir factura") }}
          </AppButton>
        </template>
      </BaseTable>

      <BaseTable
        v-else
        :columns="issuedColumns"
        :data="documents"
        row-key="id"
        :empty-text="$tv('Aún no hay facturas emitidas')"
        min-width="min-w-[1080px]"
      >
        <template #cell-fiscal_invoice_no="{ row }">
          <div class="flex items-center gap-2">
            <span class="font-mono font-black text-primary">{{ row.fiscal_invoice_no || "-" }}</span>
            <span v-if="row.mock" class="rounded bg-accent/10 px-1.5 py-0.5 text-[10px] font-black text-accent">MOCK</span>
          </div>
        </template>
        <template #cell-fiscal_control_no="{ row }">
          <span class="font-mono text-xs text-secondary">{{ row.fiscal_control_no || "-" }}</span>
        </template>
        <template #cell-order_no="{ row }">
          <span class="font-mono text-xs text-secondary">{{ row.order_no || "-" }}</span>
        </template>
        <template #cell-client_name="{ row }">
          <span class="font-semibold text-primary">{{ row.client_name || "-" }}</span>
        </template>
        <template #cell-total_bs="{ row }">
          <span class="font-mono font-bold text-primary">Bs {{ formatMoney(row.total_bs) }}</span>
        </template>
        <template #cell-status="{ row }">
          <span class="rounded-md bg-success/10 px-2 py-0.5 text-[11px] font-black text-success">
            {{ row.status }}
          </span>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      v-model:visible="confirmVisible"
      :title="$tv('Emitir factura Mock')"
      size="sm"
    >
      <div v-if="selected" class="space-y-3">
        <p class="text-sm text-secondary">
          {{ $tv("Se generará una factura simulada para el pedido") }}
          <strong class="font-mono text-primary">{{ selected.order_no }}</strong>.
        </p>
        <div class="rounded-xl border border-line bg-surface-raised p-3 text-sm">
          <div class="flex justify-between">
            <span class="text-muted">{{ $tv("Cliente") }}</span>
            <span class="font-semibold text-primary">{{ selected.client_name }}</span>
          </div>
          <div class="mt-1 flex justify-between">
            <span class="text-muted">{{ $tv("Total") }}</span>
            <span class="font-mono font-bold text-primary">Bs {{ formatMoney(selected.total_bs) }}</span>
          </div>
        </div>
        <p class="text-xs text-warning">
          {{ $tv("Modo de prueba: no se conecta a una máquina fiscal real y no consume numeración SENIAT.") }}
        </p>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="confirmVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            variant="success"
            size="md"
            :icon="Receipt"
            :loading="Boolean(issuingId)"
            write-action
            @click="confirmIssue"
          >
            {{ $tv("Confirmar factura Mock") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { Receipt, RefreshCw } from "lucide-vue-next";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { apiFetch } from "../utils/api";
import { formatMoney } from "../utils/money";

const emit = defineEmits(["toast"]);

const activeTab = ref("pending");
const loading = ref(false);
const query = ref("");
const pending = ref([]);
const documents = ref([]);
const confirmVisible = ref(false);
const selected = ref(null);
const issuingId = ref(null);

const pendingColumns = [
  { key: "order_no", label: "Pedido" },
  { key: "created_at", label: "Fecha" },
  { key: "client_name", label: "Cliente" },
  { key: "sale_mode", label: "Modo", align: "center" },
  { key: "total_bs", label: "Total Bs", align: "right" },
  { key: "total_usd", label: "Ref. USD", align: "right" },
  { key: "actions", label: "", align: "right", cellClass: "px-4 w-44" },
];

const issuedColumns = [
  { key: "fiscal_invoice_no", label: "Factura" },
  { key: "fiscal_control_no", label: "Control" },
  { key: "order_no", label: "Pedido" },
  { key: "client_name", label: "Cliente" },
  { key: "fiscal_issued_at", label: "Emitida" },
  { key: "total_bs", label: "Total Bs", align: "right" },
  { key: "status", label: "Estado", align: "center" },
];

const toast = (message, type = "success") => emit("toast", { message, type });

const loadPending = async () => {
  try {
    const res = await apiFetch(
      `/api/fiscal/pending-invoices?limit=200&q=${encodeURIComponent(query.value || "")}`,
    );
    if (res.ok) {
      const data = await res.json();
      pending.value = data.items || [];
    }
  } catch (e) {
    toast(e.message || "Error de red", "error");
  }
};

const loadDocuments = async () => {
  try {
    const res = await apiFetch("/api/fiscal/documents?limit=200");
    if (res.ok) {
      const data = await res.json();
      documents.value = data.items || [];
    }
  } catch (e) {
    toast(e.message || "Error de red", "error");
  }
};

const loadAll = async () => {
  loading.value = true;
  try {
    await Promise.all([loadPending(), loadDocuments()]);
  } finally {
    loading.value = false;
  }
};

const openConfirm = (row) => {
  selected.value = row;
  confirmVisible.value = true;
};

const confirmIssue = async () => {
  if (!selected.value) return;
  issuingId.value = selected.value.order_id;
  try {
    const res = await apiFetch(`/api/fiscal/orders/${selected.value.order_id}/invoice`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      const message =
        (typeof detail === "object" && detail?.message) ||
        data?.message ||
        `${res.status}`;
      throw new Error(message);
    }
    confirmVisible.value = false;
    toast(`Factura emitida: ${data.document?.fiscal_invoice_no || ""}`, "success");
    selected.value = null;
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo emitir la factura", "error");
  } finally {
    issuingId.value = null;
  }
};

onMounted(loadAll);
</script>
