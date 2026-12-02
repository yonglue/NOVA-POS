<!-- src/components/FiscalInvoiceView.vue -->
<template>
  <div class="w-full min-w-0 space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <AppSegmented
        v-model="activeTab"
        :items="[
          { value: 'pending', label: $tv('Pendientes de factura') },
          { value: 'issued', label: $tv('Facturas emitidas') },
          { value: 'issues', label: $tv('Incidencias') },
        ]"
        size="md"
      />
      <AppButton variant="secondary" size="md" :icon="RefreshCw" :loading="loading" @click="loadAll">
        {{ $tv("Actualizar") }}
      </AppButton>
    </div>

    <div
      v-if="showPrintHelp"
      class="rounded-xl border border-line/80 bg-surface-raised px-4 py-3"
    >
      <div class="flex items-start justify-between gap-3">
        <div class="min-w-0">
          <p class="text-xs font-black text-primary">{{ $tv("Cómo imprimir la factura") }}</p>
          <ol class="mt-1.5 space-y-1 text-[11px] leading-relaxed text-muted">
            <li>1. {{ $tv("El pedido entra aquí cuando se cobra en Facturación (o queda pendiente si la máquina falló).") }}</li>
            <li>2. {{ $tv("Pulse «Emitir factura» en la fila del pedido y confirme: la impresora saca el ticket y el número vuelve a TOS.") }}</li>
            <li>3. {{ $tv("Si faltó papel o salió mal, no re-emita: vaya a Configuración del terminal → Reimpresión y reimprima ese número.") }}</li>
          </ol>
        </div>
        <button
          type="button"
          class="shrink-0 text-[11px] font-bold text-muted hover:text-primary"
          @click="showPrintHelp = false"
        >
          {{ $tv("Ocultar") }}
        </button>
      </div>
    </div>

    <div class="rounded-xl border border-line/80 bg-surface shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div class="w-64">
          <BaseSearchInput v-model="query" :placeholder="$tv('Buscar pedido o cliente...')" @search="loadPending" />
        </div>
        <div class="flex items-center gap-2 text-xs font-bold text-muted">
          <span
            v-if="terminalStatus === 'loading'"
            class="inline-flex items-center gap-1 rounded-full bg-surface-raised px-2 py-1 text-muted"
          >
            <Receipt :size="14" />
            {{ $tv("VERIFICANDO TERMINAL") }}
          </span>
          <span
            v-else-if="terminalStatus === 'unknown'"
            class="inline-flex items-center gap-1 rounded-full bg-danger/10 px-2 py-1 text-danger"
          >
            <Receipt :size="14" />
            {{ $tv("SIN TERMINAL FISCAL") }}
          </span>
          <span
            v-else-if="terminalStatus === 'mock'"
            class="inline-flex items-center gap-1 rounded-full bg-warning/10 px-2 py-1 text-warning"
          >
            <Receipt :size="14" />
            {{ $tv("MODO MOCK") }}
          </span>
          <span
            v-else
            class="inline-flex items-center gap-1 rounded-full bg-danger/10 px-2 py-1 text-danger"
          >
            <Receipt :size="14" />
            {{ $tv("FISCAL REAL") }} · {{ defaultTerminal?.code }}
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
        v-else-if="activeTab === 'issued'"
        :columns="issuedColumns"
        :data="issuedDocuments"
        row-key="id"
        :empty-text="$tv('Aún no hay facturas emitidas')"
        min-width="min-w-[1080px]"
      >
        <template #cell-fiscal_invoice_no="{ row }">
          <div class="flex items-center gap-2">
            <span class="font-mono font-black text-primary">{{ row.fiscal_invoice_no || "-" }}</span>
            <span v-if="row.mock" class="rounded bg-accent/10 px-1.5 py-0.5 text-[10px] font-black text-accent">MOCK</span>
            <span v-if="row.status === 'TEST_ISSUED'" class="rounded bg-warning/10 px-1.5 py-0.5 text-[10px] font-black text-warning">TEST</span>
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
          <span
            class="rounded-md px-2 py-0.5 text-[11px] font-black"
            :class="row.status === 'TEST_ISSUED' ? 'bg-warning/10 text-warning' : 'bg-success/10 text-success'"
          >
            {{ row.status === "TEST_ISSUED" ? "TEST" : row.status }}
          </span>
        </template>
      </BaseTable>

      <BaseTable
        v-else
        :columns="issueColumns"
        :data="issueDocuments"
        row-key="id"
        :empty-text="$tv('No hay facturas FAILED ni UNKNOWN')"
        min-width="min-w-[1080px]"
      >
        <template #cell-status="{ row }">
          <span
            class="rounded-md px-2 py-0.5 text-[11px] font-black"
            :class="row.status === 'UNKNOWN' ? 'bg-warning/10 text-warning' : 'bg-danger/10 text-danger'"
          >
            {{ row.status }}
          </span>
        </template>
        <template #cell-order_no="{ row }">
          <span class="font-mono text-xs text-secondary">{{ row.order_no || "-" }}</span>
        </template>
        <template #cell-client_name="{ row }">
          <span class="font-semibold text-primary">{{ row.client_name || "-" }}</span>
        </template>
        <template #cell-error_code="{ row }">
          <span class="font-mono text-[11px] text-danger">{{ row.error_code || "-" }}</span>
        </template>
        <template #cell-actions="{ row }">
          <div class="flex justify-end gap-2">
            <AppButton
              v-if="row.status === 'FAILED'"
              variant="success"
              size="xs"
              :loading="retryingId === row.id"
              @click.stop="retryDocument(row)"
            >
              {{ $tv("Reintentar") }}
            </AppButton>
            <AppButton
              v-if="canManualFiscal"
              variant="secondary"
              size="xs"
              :loading="manualSaving"
              @click.stop="openManual(row)"
            >
              {{ $tv("Registrar número") }}
            </AppButton>
          </div>
        </template>
      </BaseTable>
    </div>

    <BaseModal
      v-model:visible="manualVisible"
      :title="$tv('Registrar factura real')"
      size="sm"
    >
      <div v-if="manualTarget" class="space-y-3">
        <p class="text-xs text-secondary">
          {{ $tv("Solo registre números que existan realmente en la máquina fiscal.") }}
        </p>
        <input v-model="manualForm.invoice_no" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('N° de factura')" />
        <input v-model="manualForm.control_no" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('N° de control')" />
        <input v-model="manualForm.issued_at" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" :placeholder="$tv('Fecha ISO (opcional)')" />
        <textarea v-model="manualForm.reason" class="w-full rounded-xl border border-line bg-surface-raised px-3 py-2 text-sm outline-none focus:border-accent" rows="2" :placeholder="$tv('Motivo / observación')" />
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="manualVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton variant="success" size="md" :loading="manualSaving" @click="submitManual">
            {{ $tv("Guardar número real") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal
      v-model:visible="confirmVisible"
      :title="isMockTerminal ? $tv('Emitir factura Mock') : $tv('Emitir factura fiscal REAL')"
      size="sm"
    >
      <div v-if="selected" class="space-y-3">
        <p class="text-sm text-secondary">
          {{
            isMockTerminal
              ? $tv("Se generará una factura simulada para el pedido")
              : $tv("Se emitirá una factura fiscal real para el pedido")
          }}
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
          <div v-if="!isMockTerminal" class="mt-1 flex justify-between gap-3">
            <span class="text-muted">{{ $tv("Terminal") }}</span>
            <span class="text-right font-mono font-bold text-danger">
              {{ defaultTerminal?.code }} · {{ defaultTerminal?.fiscal_serial || $tv("sin serial") }}
            </span>
          </div>
        </div>
        <p v-if="isMockTerminal" class="text-xs text-warning">
          {{ $tv("Modo de prueba: no se conecta a una máquina fiscal real y no consume numeración SENIAT.") }}
        </p>
        <p v-else-if="terminalStatus === 'real'" class="text-xs text-danger">
          {{ $tv("Esta operación consume numeración SENIAT y genera un documento fiscal real. Verifique el terminal y el RIF del cliente.") }}
        </p>
        <p v-else class="text-xs text-danger">
          {{ $tv("No hay terminal fiscal configurado. No se puede emitir una factura real.") }}
        </p>
        <label
          v-if="terminalStatus === 'real'"
          class="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger/5 p-3 text-xs text-danger"
        >
          <input v-model="realConfirmed" type="checkbox" class="mt-0.5 h-4 w-4" />
          <span>{{ $tv("Confirmo que este terminal es real y que se consumirá numeración fiscal.") }}</span>
        </label>
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="confirmVisible = false">
            {{ $tv("Cancelar") }}
          </AppButton>
          <AppButton
            v-if="terminalStatus !== 'unknown'"
            :variant="isMockTerminal ? 'success' : 'danger'"
            size="md"
            :icon="Receipt"
            :loading="Boolean(issuingId)"
            :disabled="!isMockTerminal && !realConfirmed"
            write-action
            @click="confirmIssue"
          >
            {{ isMockTerminal ? $tv("Confirmar factura Mock") : $tv("Confirmar factura fiscal real") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { Receipt, RefreshCw } from "lucide-vue-next";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseTable from "./ui/BaseTable.vue";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { apiFetch } from "../utils/api";
import { formatMoney } from "../utils/money";
import { usePermissions } from "../composables/usePermissions";

const props = defineProps({
  defaultTab: { type: String, default: "pending" },
});
const emit = defineEmits(["toast"]);
const { hasPermission } = usePermissions();

const activeTab = ref(props.defaultTab === "issued" ? "issued" : "pending");
const loading = ref(false);
const showPrintHelp = ref(true);
const query = ref("");
const pending = ref([]);
const documents = ref([]);
const confirmVisible = ref(false);
const selected = ref(null);
const issuingId = ref(null);
const retryingId = ref(null);
const manualVisible = ref(false);
const manualTarget = ref(null);
const manualSaving = ref(false);
const manualForm = ref({ invoice_no: "", control_no: "", issued_at: "", reason: "" });
const terminals = ref([]);
const terminalsLoaded = ref(false);
const realConfirmed = ref(false);

const defaultTerminal = computed(
  () => terminals.value.find((terminal) => terminal.is_default) || null,
);
const terminalStatus = computed(() => {
  if (!terminalsLoaded.value) return "loading";
  if (!defaultTerminal.value) return "unknown";
  return defaultTerminal.value.driver_key === "mock" ? "mock" : "real";
});
const isMockTerminal = computed(() => terminalStatus.value === "mock");
const canManualFiscal = computed(() => hasPermission("fiscal:manual"));

const issuedDocuments = computed(() =>
  documents.value.filter(
    (doc) =>
      doc.status === "ISSUED" ||
      doc.status === "MANUAL_ENTERED" ||
      doc.status === "TEST_ISSUED",
  ),
);
const issueDocuments = computed(() =>
  documents.value.filter((doc) => doc.status === "FAILED" || doc.status === "UNKNOWN"),
);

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

const issueColumns = [
  { key: "status", label: "Estado", align: "center" },
  { key: "order_no", label: "Pedido" },
  { key: "client_name", label: "Cliente" },
  { key: "fiscal_invoice_no", label: "Factura" },
  { key: "error_code", label: "Error" },
  { key: "actions", label: "", align: "right", cellClass: "px-4 w-56" },
];

const toast = (message, type = "success") => emit("toast", { message, type });

let autoTabDone = false;
const notifyPendingChanged = () => {
  window.dispatchEvent(new CustomEvent("erp:fiscal-pending-changed"));
};

const loadPending = async () => {
  try {
    const res = await apiFetch(
      `/api/fiscal/pending-invoices?limit=200&q=${encodeURIComponent(query.value || "")}`,
    );
    if (res.ok) {
      const data = await res.json();
      pending.value = data.items || [];
      // 打开时若一张都不欠，直接落到「已开票」，别让店员对着空列表。
      if (!query.value && !pending.value.length && activeTab.value === "pending" && !autoTabDone) {
        activeTab.value = "issued";
      }
      autoTabDone = true;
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

const loadTerminals = async () => {
  try {
    const res = await apiFetch("/api/fiscal/terminals");
    if (res.ok) {
      const data = await res.json();
      terminals.value = data.items || [];
    } else {
      terminals.value = [];
    }
  } catch (e) {
    terminals.value = [];
  } finally {
    terminalsLoaded.value = true;
  }
};

const loadAll = async () => {
  loading.value = true;
  try {
    await Promise.all([loadPending(), loadDocuments(), loadTerminals()]);
  } finally {
    loading.value = false;
  }
};

const openManual = (row) => {
  manualTarget.value = row;
  manualForm.value = { invoice_no: "", control_no: "", issued_at: "", reason: "" };
  manualVisible.value = true;
};

const retryDocument = async (row) => {
  retryingId.value = row.id;
  try {
    const res = await apiFetch(`/api/fiscal/documents/${row.id}/retry`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      throw new Error(
        (typeof detail === "object" && detail?.message) || data?.message || `${res.status}`,
      );
    }
    toast(`Factura emitida: ${data.document?.fiscal_invoice_no || ""}`, "success");
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo reintentar", "error");
  } finally {
    retryingId.value = null;
  }
};

const submitManual = async () => {
  if (!manualTarget.value) return;
  manualSaving.value = true;
  try {
    const res = await apiFetch(`/api/fiscal/documents/${manualTarget.value.id}/manual`, {
      method: "POST",
      body: JSON.stringify(manualForm.value),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data?.detail;
      throw new Error(
        (typeof detail === "object" && detail?.message) || data?.message || `${res.status}`,
      );
    }
    manualVisible.value = false;
    toast(`Factura registrada: ${data.document?.fiscal_invoice_no || ""}`, "success");
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo registrar", "error");
  } finally {
    manualSaving.value = false;
  }
};

const openConfirm = (row) => {
  selected.value = row;
  realConfirmed.value = false;
  confirmVisible.value = true;
};

const confirmIssue = async () => {
  if (!selected.value) return;
  if (terminalStatus.value === "loading" || terminalStatus.value === "unknown") return;
  if (terminalStatus.value === "real" && !realConfirmed.value) return;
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
    notifyPendingChanged();
    await loadAll();
  } catch (e) {
    toast(e.message || "No se pudo emitir la factura", "error");
    confirmVisible.value = false;
    selected.value = null;
    notifyPendingChanged();
    await loadAll();
  } finally {
    issuingId.value = null;
  }
};

onMounted(loadAll);
</script>
