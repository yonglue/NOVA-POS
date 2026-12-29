<template>
  <MobileBottomSheet :open="open" :title="$tv('Traslados')" body-class="px-4 py-3" @close="$emit('close')">
    <div class="space-y-3" data-testid="mobile-transfers-sheet">
      <div class="space-y-2">
        <MobileButton v-if="canDispatch" variant="primary" size="sm" block :icon="Plus" @click="formOpen = !formOpen">
          {{ $tv("Nuevo traslado") }}
        </MobileButton>
        <div class="flex gap-1.5 overflow-x-auto pb-1">
          <MobileChip
            v-for="opt in statusOptions"
            :key="opt.value"
            :active="statusFilter === opt.value"
            class="shrink-0"
            @click="setStatus(opt.value)"
          >
            {{ opt.label }}
          </MobileChip>
        </div>
      </div>

      <div v-if="formOpen" class="space-y-2 rounded-xl border border-line bg-surface p-3 shadow-sm">
        <p class="text-xs font-bold text-primary">{{ $tv("Nuevo traslado") }}</p>
        <div class="grid grid-cols-2 gap-2">
          <select v-model="form.from_warehouse_id" class="h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs text-primary">
            <option value="">{{ $tv("Almacén de origen") }}</option>
            <option v-for="w in warehouses" :key="w.id" :value="String(w.id)">{{ w.code }} · {{ w.name }}</option>
          </select>
          <select v-model="form.to_warehouse_id" class="h-10 w-full rounded-xl border border-line bg-surface px-2 text-xs text-primary">
            <option value="">{{ $tv("Almacén de destino") }}</option>
            <option v-for="w in warehouses" :key="w.id" :value="String(w.id)">{{ w.code }} · {{ w.name }}</option>
          </select>
        </div>
        <div class="grid grid-cols-[1fr_90px] gap-2">
          <input
            v-model.trim="form.code"
            type="text"
            class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs text-primary"
            :placeholder="$tv('Código del producto')"
          />
          <input
            v-model.number="form.quantity"
            type="number"
            min="0.001"
            step="any"
            class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs text-primary"
            :placeholder="$tv('Cantidad')"
          />
        </div>
        <input
          v-model.trim="form.notes"
          type="text"
          class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs text-primary"
          :placeholder="$tv('Observaciones')"
        />
        <MobileButton variant="primary" size="sm" block :loading="saving" :disabled="!formValid" @click="submitCreate">
          {{ $tv("Guardar") }}
        </MobileButton>
      </div>

      <div v-if="error" class="rounded-xl border border-danger/30 bg-danger/5 p-3 text-xs font-semibold text-danger">
        {{ error }}
        <MobileButton variant="ghost" size="sm" class="mt-1" @click="load">{{ $tv("Reintentar") }}</MobileButton>
      </div>
      <div v-else-if="loading && !rows.length" class="space-y-2">
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted" />
        <div class="h-20 animate-pulse rounded-xl bg-surface-muted" />
      </div>
      <MobileEmpty v-else-if="!rows.length" :text="$tv('Sin traslados')" />
      <div v-else class="space-y-2">
        <article v-for="row in rows" :key="row.id" class="rounded-xl border border-line bg-surface p-3 shadow-sm">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="font-mono text-xs font-black text-accent">{{ row.transfer_no }}</p>
              <p class="mt-0.5 truncate text-xs font-bold text-primary">{{ row.from_warehouse_code }} → {{ row.to_warehouse_code }}</p>
              <p class="truncate text-[10px] text-muted">{{ row.from_warehouse_name }} → {{ row.to_warehouse_name }}</p>
            </div>
            <MobileBadge :tone="statusTone(row.status)">{{ statusLabel(row.status) }}</MobileBadge>
          </div>
          <p class="mt-1.5 font-mono text-[10px] text-muted">
            {{ row.items?.length || 0 }} {{ $tv("Artículos") }} · {{ row.requested_by }} · {{ row.requested_at || "" }}
          </p>
          <p v-if="row.notes" class="mt-1 truncate text-[11px] text-secondary">{{ row.notes }}</p>
          <div class="mt-2 flex flex-wrap justify-end gap-1.5">
            <MobileButton v-if="row.status === 'REQUESTED' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'approve')">
              {{ $tv("Aprobar") }}
            </MobileButton>
            <MobileButton v-if="row.status === 'PENDING' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'dispatch')">
              {{ $tv("Despachar") }}
            </MobileButton>
            <MobileButton v-if="row.status === 'IN_TRANSIT' && canDispatch" variant="primary" size="sm" :loading="busyId === row.id" @click="runAction(row, 'receive')">
              {{ $tv("Recibir") }}
            </MobileButton>
            <MobileButton v-if="row.status === 'IN_TRANSIT' && canDispatch" variant="danger" size="sm" :loading="busyId === row.id" @click="reject(row)">
              {{ $tv("Rechazar") }}
            </MobileButton>
            <MobileButton v-if="['IN_TRANSIT', 'RECEIVED'].includes(row.status)" variant="secondary" size="sm" :icon="FileDown" @click="downloadVoucher(row)">
              {{ $tv("Guía de traslado") }}
            </MobileButton>
            <MobileButton
              v-if="['REQUESTED', 'PENDING'].includes(row.status) && (canDispatch || row.requested_by === currentUsername)"
              variant="secondary"
              size="sm"
              :loading="busyId === row.id"
              @click="runAction(row, 'cancel')"
            >
              {{ $tv("Cancelar") }}
            </MobileButton>
          </div>
        </article>
      </div>
    </div>
    <MobilePromptSheet
      :open="rejectOpen"
      :title="'Motivo del rechazo'"
      :placeholder="'Motivo del rechazo'"
      :confirm-text="'Rechazar'"
      :require-value="false"
      @confirm="confirmReject"
      @close="rejectOpen = false"
    />
  </MobileBottomSheet>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { FileDown, Plus } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileChip from "./ui/MobileChip.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobilePromptSheet from "./ui/MobilePromptSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import { apiFetch, readApiError } from "../utils/api";
import { usePermissions } from "../composables/usePermissions";
import { useAuth } from "../composables/useAuth";
import { localize } from "../composables/useI18n";
import { apiDownload } from "../utils/download";

const props = defineProps({ open: { type: Boolean, default: false } });
const emit = defineEmits(["close", "changed"]);
const { hasPermission } = usePermissions();
const { currentUserObj } = useAuth();
const currentUsername = computed(() => currentUserObj.value?.username || "");
const canDispatch = computed(
  () => hasPermission("parts:stock_adjust") || ["admin", "super_admin"].includes(currentUserObj.value?.role),
);

const statusOptions = computed(() => [
  { value: "ALL", label: localize("Todos") },
  { value: "REQUESTED", label: localize("Solicitado") },
  { value: "PENDING", label: localize("Pendiente") },
  { value: "IN_TRANSIT", label: localize("En tránsito") },
  { value: "RECEIVED", label: localize("Recibido") },
  { value: "REJECTED", label: localize("Rechazado") },
  { value: "CANCELLED", label: localize("Cancelado") },
]);
const statusLabels = {
  REQUESTED: "Solicitado",
  PENDING: "Pendiente",
  IN_TRANSIT: "En tránsito",
  RECEIVED: "Recibido",
  REJECTED: "Rechazado",
  CANCELLED: "Cancelado",
};
const statusTones = { REQUESTED: "warning", PENDING: "accent", IN_TRANSIT: "info", RECEIVED: "success", REJECTED: "danger", CANCELLED: "neutral" };
function statusLabel(s) { return localize(statusLabels[s] || s || "—"); }
function statusTone(s) { return statusTones[s] || "neutral"; }

const rows = ref([]);
const warehouses = ref([]);
const statusFilter = ref("ALL");
const loading = ref(false);
const saving = ref(false);
const busyId = ref(null);
const error = ref("");
const rejectOpen = ref(false);
const rejectTarget = ref(null);
const formOpen = ref(false);
const form = reactive({ from_warehouse_id: "", to_warehouse_id: "", code: "", quantity: 1, notes: "" });
const formValid = computed(
  () => form.from_warehouse_id && form.to_warehouse_id && form.from_warehouse_id !== form.to_warehouse_id && form.code && Number(form.quantity) > 0,
);

async function loadWarehouses() {
  if (warehouses.value.length) return;
  try {
    const res = await apiFetch("/api/warehouses", { silent: true });
    if (!res.ok) return;
    const data = await res.json();
    warehouses.value = data.items || data || [];
  } catch {
    warehouses.value = [];
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const q = statusFilter.value === "ALL" ? "" : `?status=${encodeURIComponent(statusFilter.value)}`;
    const res = await apiFetch(`/api/transfers${q}`);
    if (!res.ok) {
      error.value = (await readApiError(res)) || localize("No se pudieron cargar los traslados");
      return;
    }
    rows.value = (await res.json()).items || [];
  } catch (e) {
    error.value = e?.message || localize("No se pudieron cargar los traslados");
  } finally {
    loading.value = false;
  }
}

function setStatus(value) {
  if (statusFilter.value === value) return;
  statusFilter.value = value;
  load();
}

async function submitCreate() {
  if (!formValid.value || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const res = await apiFetch("/api/transfers", {
      method: "POST",
      body: JSON.stringify({
        from_warehouse_id: Number(form.from_warehouse_id),
        to_warehouse_id: Number(form.to_warehouse_id),
        items: [{ code: form.code, quantity: Number(form.quantity) }],
        notes: form.notes || "",
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    formOpen.value = false;
    form.code = "";
    form.quantity = 1;
    form.notes = "";
    await load();
    emit("changed");
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

async function runAction(row, action) {
  if (busyId.value) return;
  busyId.value = row.id;
  error.value = "";
  try {
    const res = await apiFetch(`/api/transfers/${row.id}/${action}`, { method: "POST" });
    if (!res.ok) throw new Error(await readApiError(res));
    await load();
    emit("changed");
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    busyId.value = null;
  }
}

function reject(row) {
  rejectTarget.value = row;
  rejectOpen.value = true;
}

async function confirmReject(reason) {
  const row = rejectTarget.value;
  if (!row || busyId.value) return;
  rejectOpen.value = false;
  busyId.value = row.id;
  error.value = "";
  try {
    const res = await apiFetch(`/api/transfers/${row.id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    await load();
    emit("changed");
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    busyId.value = null;
  }
}

async function downloadVoucher(row) {
  if (!row) return;
  await apiDownload(`/api/transfers/${row.id}/voucher.pdf`, `Traslado_${row.transfer_no}.pdf`);
}

async function init() {
  await loadWarehouses();
  await load();
}

watch(
  () => props.open,
  (open) => {
    if (open) init();
  },
);
</script>