<template>
  <div class="space-y-6">
    <PageHeader
      :icon="Monitor"
      :title="$tv('Dispositivos')"
      :subtitle="$tv('Equipos registrados y su caja asignada.')"
    >
      <template #actions>
        <AppButton variant="secondary" size="md" :disabled="loading" @click="load">
          <RefreshCw :size="16" :class="{ 'animate-spin': loading }" />
          <span class="ml-1">{{ $tv("Actualizar") }}</span>
        </AppButton>
      </template>
    </PageHeader>

    <div
      v-if="pendingCount > 0"
      class="flex items-start gap-3 rounded-xl border border-warning/30 bg-warning/10 p-4 text-sm"
    >
      <AlertTriangle :size="18" class="mt-0.5 shrink-0 text-warning" />
      <p class="text-secondary">
        {{ $tv("Hay equipos pendientes. Asígneles un número de caja para que puedan operar.") }}
      </p>
    </div>

    <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
      <div class="flex items-center justify-between border-b border-line/60 px-5 py-4">
        <div>
          <h4 class="text-sm font-bold text-primary">{{ $tv("Equipos") }}</h4>
          <p class="mt-0.5 text-xs text-muted">
            {{ $tv("El número de caja no se puede repetir entre equipos activos.") }}
          </p>
        </div>
        <span class="rounded-md bg-surface-raised px-2.5 py-1 text-xs font-bold text-secondary">
          {{ devices.length }}
        </span>
      </div>

      <div v-if="loading && !devices.length" class="p-10 text-center text-sm text-muted">
        {{ $tv("Cargando...") }}
      </div>
      <div v-else-if="!devices.length" class="p-10 text-center text-sm text-muted">
        {{ $tv("Todavía no hay equipos registrados.") }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full min-w-[760px] text-left text-sm">
          <thead class="border-b border-line/60 bg-surface-raised/50 text-[10px] uppercase tracking-wider text-muted">
            <tr>
              <th class="px-5 py-3 font-bold">{{ $tv("Equipo") }}</th>
              <th class="px-5 py-3 font-bold">{{ $tv("Estado") }}</th>
              <th class="px-5 py-3 font-bold">{{ $tv("Caja") }}</th>
              <th class="px-5 py-3 font-bold">{{ $tv("Última conexión") }}</th>
              <th class="px-5 py-3 text-right font-bold">{{ $tv("Acciones") }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line/50">
            <tr v-for="row in devices" :key="row.device_id" class="hover:bg-surface-raised/30">
              <td class="px-5 py-3">
                <p class="font-bold text-primary">{{ row.hostname || $tv("Sin nombre") }}</p>
                <p class="mt-0.5 font-mono text-[11px] text-muted">{{ row.device_id }}</p>
              </td>
              <td class="px-5 py-3">
                <span
                  class="inline-flex rounded-full px-2.5 py-1 text-[10px] font-black uppercase tracking-wide"
                  :class="statusClass(row.status)"
                >
                  {{ statusLabel(row.status) }}
                </span>
              </td>
              <td class="px-5 py-3">
                <span v-if="row.register_code" class="font-mono font-bold text-primary">
                  {{ row.register_code }}
                </span>
                <span v-else class="text-muted">—</span>
              </td>
              <td class="px-5 py-3 text-xs text-secondary">{{ row.last_seen_at || "—" }}</td>
              <td class="px-5 py-3 text-right">
                <button
                  v-if="row.status !== 'DISABLED'"
                  type="button"
                  class="rounded-md px-2.5 py-1.5 text-xs font-bold text-accent hover:bg-accent/10"
                  @click="openBind(row)"
                >
                  {{ row.register_code ? $tv("Cambiar caja") : $tv("Vincular") }}
                </button>
                <button
                  v-if="row.status === 'BOUND'"
                  type="button"
                  class="ml-1 rounded-md px-2.5 py-1.5 text-xs font-bold text-secondary hover:bg-surface-raised"
                  @click="release(row)"
                >
                  {{ $tv("Liberar") }}
                </button>
                <button
                  v-if="row.status !== 'DISABLED'"
                  type="button"
                  class="ml-1 rounded-md px-2.5 py-1.5 text-xs font-bold text-danger hover:bg-danger/10"
                  @click="disable(row)"
                >
                  {{ $tv("Deshabilitar") }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <BaseModal
      :visible="bindModalVisible"
      :title="$tv('Vincular equipo')"
      size="sm"
      body-class="p-6 space-y-4"
      @update:visible="(value) => { if (!value) closeBind() }"
    >
      <p class="text-sm text-secondary">
        {{ $tv("Asigne a este equipo el número de caja que usará en el mostrador.") }}
      </p>
      <div>
        <label class="mb-1.5 block text-xs font-bold text-secondary">{{ $tv("Número de caja") }}</label>
        <input
          v-model="bindCode"
          type="text"
          class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary outline-none focus:border-accent"
          placeholder="caja1"
          @keyup.enter="submitBind"
        />
        <div v-if="suggestedCodes.length" class="mt-2 flex flex-wrap gap-1.5">
          <button
            v-for="code in suggestedCodes"
            :key="code"
            type="button"
            class="rounded-md border border-line px-2 py-1 text-[11px] font-bold text-secondary hover:border-accent hover:text-accent"
            @click="bindCode = code"
          >
            {{ code }}
          </button>
        </div>
      </div>
      <p v-if="bindError" class="text-xs font-bold text-danger">{{ bindError }}</p>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="closeBind">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="md" :disabled="saving" @click="submitBind">
            {{ saving ? $tv("Guardando...") : $tv("Vincular") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { AlertTriangle, Monitor, RefreshCw } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import BaseModal from "./ui/BaseModal.vue";
import PageHeader from "./ui/PageHeader.vue";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const { showToast } = useNotifications();

const devices = ref([]);
const boundCodes = ref([]);
const loading = ref(false);
const saving = ref(false);
const bindModalVisible = ref(false);
const bindTarget = ref(null);
const bindCode = ref("");
const bindError = ref("");

const pendingCount = computed(
  () => devices.value.filter((row) => row.status === "PENDING").length,
);
const suggestedCodes = computed(() => {
  const used = new Set(boundCodes.value);
  return Array.from({ length: 8 }, (_, i) => `caja${i + 1}`).filter(
    (code) => !used.has(code) && code !== bindCode.value,
  );
});

const statusLabel = (status) => {
  if (status === "BOUND") return localize("Vinculado");
  if (status === "DISABLED") return localize("Deshabilitado");
  return localize("Pendiente");
};
const statusClass = (status) => {
  if (status === "BOUND") return "bg-success/10 text-success";
  if (status === "DISABLED") return "bg-danger/10 text-danger";
  return "bg-warning/10 text-warning";
};

const load = async () => {
  loading.value = true;
  try {
    const res = await apiFetch("/api/pos/devices");
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    devices.value = data.devices || [];
    boundCodes.value = data.bound_codes || [];
  } catch (e) {
    showToast(localize("No se pudo cargar la lista de equipos"), "error");
  } finally {
    loading.value = false;
  }
};

const openBind = (row) => {
  bindTarget.value = row;
  bindCode.value = row.register_code || suggestedCodes.value[0] || "caja1";
  bindError.value = "";
  bindModalVisible.value = true;
};

const closeBind = () => {
  bindModalVisible.value = false;
  bindTarget.value = null;
  bindCode.value = "";
  bindError.value = "";
};

const submitBind = async () => {
  if (!bindTarget.value) return;
  const code = String(bindCode.value || "").trim();
  if (!code) {
    bindError.value = localize("Indique el número de caja");
    return;
  }
  saving.value = true;
  bindError.value = "";
  try {
    const res = await apiFetch(
      `/api/pos/devices/${encodeURIComponent(bindTarget.value.device_id)}/bind`,
      { method: "POST", body: JSON.stringify({ register_code: code }) },
    );
    if (!res.ok) {
      bindError.value = await readApiError(res);
      return;
    }
    closeBind();
    await load();
    showToast(localize("Equipo vinculado"), "success");
  } catch (e) {
    bindError.value = localize("No se pudo vincular el equipo");
  } finally {
    saving.value = false;
  }
};

const release = async (row) => {
  if (!window.confirm(localize("¿Liberar esta caja? El equipo quedará pendiente."))) return;
  const res = await apiFetch(
    `/api/pos/devices/${encodeURIComponent(row.device_id)}/release`,
    { method: "POST" },
  );
  if (!res.ok) {
    showToast(await readApiError(res), "error");
    return;
  }
  await load();
  showToast(localize("Equipo liberado"), "success");
};

const disable = async (row) => {
  if (!window.confirm(localize("¿Deshabilitar este equipo? No podrá operar hasta volver a vincularlo."))) return;
  const res = await apiFetch(
    `/api/pos/devices/${encodeURIComponent(row.device_id)}/disable`,
    { method: "POST" },
  );
  if (!res.ok) {
    showToast(await readApiError(res), "error");
    return;
  }
  await load();
  showToast(localize("Equipo deshabilitado"), "success");
};

onMounted(load);
</script>
