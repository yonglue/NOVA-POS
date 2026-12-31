<!-- src/components/StockTransfersView.vue -->
<template>
  <div class="w-full min-w-0 space-y-5">
    <section class="space-y-4 rounded-xl border border-line bg-surface p-4 shadow-xs sm:p-5">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div class="flex flex-wrap items-center gap-2">
          <AppSegmented v-model="statusFilter" :items="statusOptions" />
        </div>
        <div class="flex items-center gap-2">
          <AppButton variant="secondary" size="sm" :icon="RefreshCw" :loading="loading" @click="loadAll">
            {{ $tv("Actualizar") }}
          </AppButton>
          <AppButton variant="primary" size="sm" :icon="Plus" data-testid="btn-new-transfer" @click="toggleForm">
            {{ $tv("Nuevo traslado") }}
          </AppButton>
        </div>
      </div>

      <div v-if="formVisible" class="space-y-3 rounded-xl border border-line bg-surface-raised/40 p-4">
        <div class="grid gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Almacén de origen") }}</label>
            <BaseSelect v-model="form.from_warehouse_id" :options="warehouseOptions" :placeholder="$tv('Seleccionar almacén')" size="sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Almacén de destino") }}</label>
            <BaseSelect v-model="form.to_warehouse_id" :options="warehouseOptions" :placeholder="$tv('Seleccionar almacén')" size="sm" />
          </div>
        </div>

        <div class="space-y-2">
          <div v-for="(line, idx) in form.lines" :key="idx" class="flex flex-wrap items-end gap-2">
            <div class="min-w-[240px] flex-1">
              <label v-if="idx === 0" class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Producto") }}</label>
              <BaseSelect v-model="line.part_id" :options="productOptions" :placeholder="$tv('Buscar producto')" size="sm" searchable />
            </div>
            <div class="w-28">
              <label v-if="idx === 0" class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Cantidad") }}</label>
              <BaseInput v-model.number="line.quantity" type="number" min="0.001" step="1" size="sm" />
            </div>
            <AppButton v-if="form.lines.length > 1" variant="ghost" size="sm" :icon="Trash2" @click="removeLine(idx)" />
          </div>
          <AppButton variant="secondary" size="sm" :icon="Plus" @click="addLine">{{ $tv("Agregar artículo") }}</AppButton>
        </div>

        <div>
          <label class="mb-1 block text-xs font-semibold text-secondary">{{ $tv("Notas") }}</label>
          <BaseInput v-model="form.notes" :placeholder="$tv('Opcional')" size="sm" />
        </div>

        <div class="flex items-center justify-end gap-2">
          <AppButton variant="secondary" size="sm" @click="formVisible = false">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" :loading="saving" :disabled="!formValid" @click="submitCreate">
            {{ $tv("Crear traslado") }}
          </AppButton>
        </div>
        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv("Con permiso de ajuste de stock el traslado queda pendiente y bloquea la existencia de origen; sin ese permiso queda como solicitud para aprobación.") }}
        </p>
      </div>

      <p v-if="errorMessage" role="alert" class="rounded-lg bg-danger/15 px-4 py-3 text-sm text-danger">{{ errorMessage }}</p>

      <BaseTable
        :columns="columns"
        :data="filteredRows"
        embedded
        min-width="min-w-[960px]"
        max-height="calc(100vh - 380px)"
        fixed
        :empty-text="loading ? 'Cargando traslados...' : $tv('No hay traslados')"
        :empty-icon="Truck"
      >
        <template #cell-transfer_no="{ row }">
          <span class="font-mono text-xs font-bold text-accent">{{ row.transfer_no }}</span>
        </template>
        <template #cell-route="{ row }">
          <span class="text-xs font-semibold text-primary">{{ row.from_warehouse_code }} → {{ row.to_warehouse_code }}</span>
          <p class="text-[10px] text-muted">{{ row.from_warehouse_name }} → {{ row.to_warehouse_name }}</p>
        </template>
        <template #cell-items="{ row }">
          <span class="text-xs text-secondary">{{ row.items.length }} · {{ formatQty(itemsQty(row)) }}</span>
        </template>
        <template #cell-total_cost_usd="{ row }">
          <span class="font-mono tabular-nums text-xs text-secondary">{{ formatMoney(row.total_cost_usd) }}</span>
        </template>
        <template #cell-status="{ row }">
          <span class="inline-flex whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] font-bold" :class="statusClass(row.status)">
            {{ statusLabel(row.status) }}
          </span>
        </template>
        <template #cell-requested="{ row }">
          <span class="block text-[11px] text-secondary">{{ row.requested_by }}</span>
          <span class="font-mono text-[10px] text-muted">{{ row.requested_at }}</span>
        </template>
        <template #cell-actions="{ row }">
          <div class="flex flex-wrap justify-end gap-1">
            <AppButton v-if="row.status === 'REQUESTED' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'approve')">
              {{ $tv("Aprobar") }}
            </AppButton>
            <AppButton v-if="row.status === 'PENDING' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'dispatch')">
              {{ $tv("Despachar") }}
            </AppButton>
            <AppButton v-if="row.status === 'IN_TRANSIT' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'receive')">
              {{ $tv("Recibir") }}
            </AppButton>
            <AppButton v-if="row.status === 'IN_TRANSIT' && canDispatch" variant="danger" size="sm" :loading="busyId === row.id" @click="reject(row)">
              {{ $tv("Rechazar") }}
            </AppButton>
            <AppButton
              v-if="['IN_TRANSIT', 'RECEIVED'].includes(row.status)"
              variant="secondary"
              size="sm"
              :icon="FileDown"
              @click="downloadVoucher(row)"
            >
              {{ $tv("Guía de traslado") }}
            </AppButton>
            <AppButton
              v-if="['REQUESTED', 'PENDING'].includes(row.status) && (canDispatch || row.requested_by === currentUsername)"
              variant="secondary"
              size="sm"
              :loading="busyId === row.id"
              @click="runAction(row, 'cancel')"
            >
              {{ $tv("Cancelar") }}
            </AppButton>
          </div>
        </template>
      </BaseTable>
    </section>
    <PromptDialog
      :visible="rejectVisible"
      :title="'Motivo del rechazo'"
      :label="'Motivo del rechazo'"
      :confirm-text="'Rechazar'"
      :require-value="false"
      @cancel="rejectVisible = false"
      @confirm="confirmReject"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { FileDown, Plus, RefreshCw, Trash2, Truck } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import BaseTable from "./ui/BaseTable.vue";
import PromptDialog from "./ui/PromptDialog.vue";
import { apiFetch, readApiError } from "../utils/api";
import { usePermissions } from "../composables/usePermissions";
import { useNotifications } from "../composables/useNotifications";
import { useAuth } from "../composables/useAuth";
import { localize } from "../composables/useI18n";
import { formatMoney } from "../utils/money";
import { apiDownload } from "../utils/download";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
});
const emit = defineEmits(["refresh-data"]);

const { hasPermission } = usePermissions();
const { showToast } = useNotifications();
const { currentUserObj } = useAuth();

const canDispatch = computed(() => hasPermission("parts:stock_adjust") || ["admin", "super_admin"].includes(currentUserObj.value?.role));
const currentUsername = computed(() => currentUserObj.value?.username || "");

const loading = ref(false);
const saving = ref(false);
const busyId = ref(null);
const errorMessage = ref("");
const rows = ref([]);
const warehouses = ref([]);
const statusFilter = ref("ALL");
const formVisible = ref(false);
const rejectVisible = ref(false);
const rejectTarget = ref(null);

const form = reactive({
  from_warehouse_id: "",
  to_warehouse_id: "",
  lines: [{ part_id: "", quantity: 1 }],
  notes: "",
});

const statusOptions = computed(() => [
  { value: "ALL", label: localize("Todos") },
  { value: "REQUESTED", label: localize("Solicitado") },
  { value: "PENDING", label: localize("Pendiente") },
  { value: "IN_TRANSIT", label: localize("En tránsito") },
  { value: "RECEIVED", label: localize("Recibido") },
  { value: "REJECTED", label: localize("Rechazado") },
  { value: "CANCELLED", label: localize("Cancelado") },
]);

const columns = computed(() => [
  { key: "transfer_no", label: localize("N° traslado"), headerClass: "px-3", cellClass: "px-3" },
  { key: "route", label: localize("Origen → Destino"), headerClass: "px-3", cellClass: "px-3" },
  { key: "items", label: localize("Artículos"), align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "total_cost_usd", label: localize("Costo"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "status", label: localize("Estado"), align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "requested", label: localize("Solicitado por"), headerClass: "px-3", cellClass: "px-3" },
  { key: "actions", label: localize("Acciones"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const warehouseOptions = computed(() =>
  warehouses.value
    .filter((w) => w.is_active && String(w.kind || "").toUpperCase() !== "TRANSIT")
    .map((w) => ({ value: w.id, label: `${w.code} · ${w.name}` })),
);

const productOptions = computed(() =>
  (props.partsList || [])
    .filter((p) => p.is_active !== false)
    .map((p) => ({ value: p.id, label: `${p.code} · ${p.name}` })),
);

const filteredRows = computed(() =>
  statusFilter.value === "ALL" ? rows.value : rows.value.filter((r) => r.status === statusFilter.value),
);

const formValid = computed(
  () =>
    form.from_warehouse_id &&
    form.to_warehouse_id &&
    Number(form.from_warehouse_id) !== Number(form.to_warehouse_id) &&
    form.lines.length > 0 &&
    form.lines.every((l) => l.part_id && Number(l.quantity) > 0),
);

const STATUS_LABELS = {
  REQUESTED: "Solicitado",
  PENDING: "Pendiente",
  IN_TRANSIT: "En tránsito",
  RECEIVED: "Recibido",
  REJECTED: "Rechazado",
  CANCELLED: "Cancelado",
};
const statusLabel = (s) => localize(STATUS_LABELS[s] || s);
const statusClass = (s) => ({
  REQUESTED: "border-warning/40 bg-warning/10 text-warning",
  PENDING: "border-accent/40 bg-accent/10 text-accent",
  IN_TRANSIT: "border-info/40 bg-info/10 text-info",
  RECEIVED: "border-success/40 bg-success/10 text-success",
  REJECTED: "border-danger/40 bg-danger/10 text-danger",
  CANCELLED: "border-line bg-surface-raised text-muted",
}[s] || "border-line bg-surface-raised text-secondary");

const formatQty = (v) => Number(v || 0).toLocaleString("es-VE", { maximumFractionDigits: 4 });
const itemsQty = (row) => (row.items || []).reduce((sum, i) => sum + Number(i.quantity || 0), 0);

const toggleForm = () => {
  formVisible.value = !formVisible.value;
};
const addLine = () => form.lines.push({ part_id: "", quantity: 1 });
const removeLine = (idx) => form.lines.splice(idx, 1);

const loadWarehouses = async () => {
  try {
    const res = await apiFetch("/api/warehouses?include_inactive=true", { silent: true });
    if (!res.ok) return;
    warehouses.value = (await res.json()).items || [];
  } catch {
    warehouses.value = [];
  }
};

const loadTransfers = async () => {
  loading.value = true;
  errorMessage.value = "";
  try {
    const res = await apiFetch("/api/transfers", { silent: true });
    if (!res.ok) throw new Error(await readApiError(res));
    rows.value = (await res.json()).items || [];
  } catch (e) {
    errorMessage.value = String(e?.message || e);
  } finally {
    loading.value = false;
  }
};

const loadAll = async () => {
  await Promise.all([loadWarehouses(), loadTransfers()]);
};

const submitCreate = async () => {
  if (!formValid.value || saving.value) return;
  saving.value = true;
  errorMessage.value = "";
  try {
    const res = await apiFetch("/api/transfers", {
      method: "POST",
      body: JSON.stringify({
        from_warehouse_id: Number(form.from_warehouse_id),
        to_warehouse_id: Number(form.to_warehouse_id),
        items: form.lines.map((l) => ({ part_id: Number(l.part_id), quantity: Number(l.quantity) })),
        notes: form.notes || "",
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Traslado creado"), "success");
    formVisible.value = false;
    form.lines = [{ part_id: "", quantity: 1 }];
    form.notes = "";
    await loadTransfers();
    emit("refresh-data");
  } catch (e) {
    errorMessage.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
};

const downloadVoucher = async (row) => {
  if (!row) return;
  await apiDownload(`/api/transfers/${row.id}/voucher.pdf`, `Traslado_${row.transfer_no}.pdf`);
};

const runAction = async (row, action) => {
  if (busyId.value) return;
  busyId.value = row.id;
  errorMessage.value = "";
  try {
    const res = await apiFetch(`/api/transfers/${row.id}/${action}`, { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Traslado actualizado"), "success");
    await loadTransfers();
    emit("refresh-data");
  } catch (e) {
    errorMessage.value = String(e?.message || e);
  } finally {
    busyId.value = null;
  }
};

const reject = (row) => {
  rejectTarget.value = row;
  rejectVisible.value = true;
};

const confirmReject = async (reason) => {
  const row = rejectTarget.value;
  if (!row || busyId.value) return;
  rejectVisible.value = false;
  busyId.value = row.id;
  errorMessage.value = "";
  try {
    const res = await apiFetch(`/api/transfers/${row.id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    showToast(localize("Traslado actualizado"), "success");
    await loadTransfers();
    emit("refresh-data");
  } catch (e) {
    errorMessage.value = String(e?.message || e);
  } finally {
    busyId.value = null;
  }
};

onMounted(loadAll);
</script>
