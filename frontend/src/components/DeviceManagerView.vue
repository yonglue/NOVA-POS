<template>
  <div class="space-y-6">
    <PageHeader
      :icon="Monitor"
      :title="$tv('Dispositivos')"
      :subtitle="$tv('Equipos registrados y su caja asignada.')"
    >
      <template #actions>
        <AppButton
          variant="secondary"
          size="md"
          :icon="RefreshCw"
          :loading="loading"
          @click="load"
        >
          {{ $tv("Actualizar") }}
        </AppButton>
      </template>
    </PageHeader>

    <div class="grid grid-cols-1 items-start gap-4 2xl:grid-cols-[minmax(0,1fr)_22rem]">
      <div class="min-w-0 space-y-6">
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
          <BaseTable
            v-else
            embedded
            :columns="deviceColumns"
            :data="devices"
            row-key="device_id"
            min-width="min-w-[920px]"
            :empty-text="$tv('Todavía no hay equipos registrados.')"
          >
            <template #cell-device="{ row }">
              <div class="flex items-center gap-1.5">
                <p class="font-bold text-primary">{{ displayName(row) }}</p>
                <AppButton
                  variant="ghost"
                  size="xs"
                  icon-only
                  :icon="Pencil"
                  :tooltip="$tv('Renombrar')"
                  class="text-muted hover:bg-accent/10 hover:text-accent"
                  @click.stop="openRename(row)"
                />
              </div>
              <p v-if="row.alias && row.hostname" class="mt-0.5 text-[11px] text-secondary">
                {{ row.hostname }}
              </p>
              <p class="mt-0.5 font-mono text-[11px] text-muted">{{ row.device_id }}</p>
            </template>
            <template #cell-status="{ row }">
              <span
                class="inline-flex rounded-full px-2.5 py-1 text-[10px] font-black uppercase tracking-wide"
                :class="statusClass(row.status)"
              >
                {{ statusLabel(row.status) }}
              </span>
              <p v-if="row.recovery_code" class="mt-1.5 text-[11px] font-bold text-warning">
                {{ $tv("Solicita recuperar") }} {{ row.recovery_code }}
              </p>
            </template>
            <template #cell-register_code="{ row }">
              <span v-if="row.register_code" class="font-mono font-bold text-primary">
                {{ row.register_code }}
              </span>
              <span v-else class="text-muted">—</span>
            </template>
            <template #cell-last_seen_at="{ row }">
              <span class="text-xs text-secondary">{{ row.last_seen_at || "—" }}</span>
            </template>
            <template #cell-actions="{ row }">
              <div class="flex flex-wrap items-center justify-end gap-1">
                <AppButton
                  v-if="row.status === 'PENDING' && row.recovery_code"
                  variant="ghost"
                  size="xs"
                  class="text-success hover:bg-success/10"
                  @click.stop="approveRecovery(row)"
                >
                  {{ $tv("Aprobar recuperación") }}
                </AppButton>
                <AppButton
                  v-if="row.status === 'PENDING' && row.recovery_code"
                  variant="ghost"
                  size="xs"
                  @click.stop="cancelRecovery(row)"
                >
                  {{ $tv("Rechazar") }}
                </AppButton>
                <AppButton
                  v-if="row.status !== 'DISABLED'"
                  variant="ghost"
                  size="xs"
                  class="text-accent hover:bg-accent/10"
                  @click.stop="openBind(row)"
                >
                  {{ row.register_code ? $tv("Cambiar caja") : $tv("Vincular") }}
                </AppButton>
                <AppButton
                  v-else
                  variant="ghost"
                  size="xs"
                  class="text-success hover:bg-success/10"
                  @click.stop="openBind(row)"
                >
                  {{ $tv("Volver a vincular") }}
                </AppButton>
                <AppButton
                  v-if="row.status === 'BOUND'"
                  variant="ghost"
                  size="xs"
                  class="text-accent hover:bg-accent/10"
                  @click.stop="openReplace(row)"
                >
                  {{ $tv("Reemplazar") }}
                </AppButton>
                <AppButton
                  v-if="row.status === 'BOUND'"
                  variant="ghost"
                  size="xs"
                  @click.stop="release(row)"
                >
                  {{ $tv("Liberar") }}
                </AppButton>
                <AppButton
                  v-if="row.status !== 'DISABLED'"
                  variant="ghost"
                  size="xs"
                  class="text-danger hover:bg-danger/10"
                  @click.stop="disable(row)"
                >
                  {{ $tv("Deshabilitar") }}
                </AppButton>
              </div>
            </template>
          </BaseTable>
        </div>
      </div>

      <aside class="min-w-0 space-y-4 2xl:sticky 2xl:top-4" data-testid="devices-guide">
        <AppDisclosure default-open surface :summary="$tv('Guía rápida: registrar → vincular → operar')">
          <ol class="space-y-3 text-xs leading-relaxed text-muted">
            <li class="flex gap-3">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span>
              <span>{{ $tv("Abra NOVA POS en la caja nueva; el equipo se registra solo y aparece como Pendiente.") }}</span>
            </li>
            <li class="flex gap-3">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span>
              <span>{{ $tv("Desde el POS, el cajero puede elegir una caja libre y ponerle un nombre al equipo la primera vez.") }}</span>
            </li>
            <li class="flex gap-3">
              <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span>
              <span>{{ $tv("Al elegir la caja, el POS se actualiza solo. Si no, pulse Reintentar.") }}</span>
            </li>
          </ol>

          <div class="mt-4 border-t border-line/60 pt-3">
            <p class="text-xs font-bold text-primary">{{ $tv("Qué puedes hacer") }}</p>
            <ul class="mt-2 space-y-2 text-xs leading-relaxed text-muted">
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Poner un nombre legible a cada equipo para no confundir dos computadoras iguales.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Cambiar de caja o liberar un equipo cuando se reemplaza una máquina.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Reemplazar un equipo y pasar su caja al nuevo en un solo paso.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Aprobar la recuperación cuando alguien borró el caché o reinstaló NOVA POS.") }}</span></li>
              <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Deshabilitar un equipo perdido o fuera de servicio.") }}</span></li>
            </ul>
          </div>
        </AppDisclosure>

        <div class="rounded-xl border border-line bg-surface p-4 text-xs leading-relaxed text-muted shadow-sm">
          <p class="font-bold text-primary">{{ $tv("Cómo identificar el equipo") }}</p>
          <p class="mt-2">{{ $tv("Use el nombre del equipo y el código DEV-xxxx de la fila para saber qué máquina está vinculando.") }}</p>
        </div>

        <div class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs leading-relaxed text-warning">
          {{ $tv("Si libera o reemplaza una caja, el equipo anterior deja de operar. Si dos equipos usan el mismo número, el segundo será rechazado.") }}
        </div>
      </aside>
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

    <BaseModal
      :visible="renameModalVisible"
      :title="$tv('Renombrar equipo')"
      size="sm"
      body-class="p-6 space-y-4"
      @update:visible="(value) => { if (!value) closeRename() }"
    >
      <p class="text-sm text-secondary">
        {{ $tv("Ponga un nombre que el personal reconozca en el mostrador.") }}
      </p>
      <label class="block">
        <span class="mb-1.5 block text-xs font-bold text-secondary">{{ $tv("Nombre del equipo") }}</span>
        <input
          v-model="renameAlias"
          type="text"
          maxlength="80"
          data-testid="device-rename-input"
          class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary outline-none focus:border-accent"
          :placeholder="renameTarget?.hostname || $tv('Ej. Mostrador principal')"
          @keyup.enter="submitRename"
        />
      </label>
      <p class="text-[11px] leading-relaxed text-muted">
        {{ $tv("Si lo deja vacío, se usará el nombre del navegador.") }}
      </p>
      <p v-if="renameError" class="text-xs font-bold text-danger">{{ renameError }}</p>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="closeRename">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="md" :disabled="renaming" @click="submitRename">
            {{ renaming ? $tv("Guardando...") : $tv("Guardar nombre") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <BaseModal
      :visible="replaceModalVisible"
      :title="$tv('Reemplazar equipo')"
      size="md"
      body-class="p-6 space-y-4"
      @update:visible="(value) => { if (!value) closeReplace() }"
    >
      <p v-if="replaceSource" class="text-sm leading-relaxed text-secondary">
        {{ $tv("La caja") }}
        <span class="font-mono font-black text-primary">{{ replaceSource.register_code }}</span>
        {{ $tv("pasará al equipo nuevo. El equipo anterior quedará deshabilitado y no podrá operar.") }}
      </p>

      <div>
        <p class="mb-2 text-[11px] font-black uppercase tracking-wide text-muted">
          {{ $tv("Equipo nuevo") }}
        </p>
        <div v-if="pendingDevices.length" class="max-h-64 space-y-2 overflow-y-auto pr-1">
          <button
            v-for="row in pendingDevices"
            :key="row.device_id"
            type="button"
            class="w-full rounded-lg border px-3 py-2.5 text-left transition"
            :class="
              replaceTargetId === row.device_id
                ? 'border-accent bg-accent/10'
                : 'border-line bg-surface hover:border-accent/60'
            "
            @click="replaceTargetId = row.device_id"
          >
            <div class="flex items-center justify-between gap-2">
              <p class="truncate text-sm font-bold text-primary">{{ displayName(row) }}</p>
              <span
                v-if="row.recovery_code"
                class="shrink-0 rounded-full bg-warning/10 px-2 py-0.5 text-[10px] font-bold text-warning"
              >
                {{ $tv("Solicita") }} {{ row.recovery_code }}
              </span>
            </div>
            <p class="mt-0.5 font-mono text-[11px] text-muted">{{ row.device_id }}</p>
          </button>
        </div>
        <p v-else class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs text-muted">
          {{ $tv("No hay equipos pendientes para recibir esta caja.") }}
        </p>
      </div>
      <p v-if="replaceError" class="text-xs font-bold text-danger">{{ replaceError }}</p>
      <template #footer>
        <div class="flex justify-end gap-2">
          <AppButton variant="secondary" size="md" @click="closeReplace">{{ $tv("Cancelar") }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            :disabled="replacing || !replaceTargetId"
            @click="submitReplace"
          >
            {{ replacing ? $tv("Guardando...") : $tv("Transferir caja") }}
          </AppButton>
        </div>
      </template>
    </BaseModal>

    <ConfirmDialog
      :visible="confirmState.visible"
      :title="confirmState.title"
      :message="confirmState.message"
      :confirm-text="confirmState.confirmText"
      cancel-text="Cancelar"
      :is-danger="confirmState.isDanger"
      write-action
      @cancel="closeConfirm"
      @confirm="runConfirm"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { AlertTriangle, Monitor, Pencil, RefreshCw } from "lucide-vue-next";
import ConfirmDialog from "./ConfirmDialog.vue";
import AppButton from "./ui/AppButton.vue";
import AppDisclosure from "./ui/AppDisclosure.vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import PageHeader from "./ui/PageHeader.vue";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { apiFetch, readApiError } from "../utils/api";

const deviceColumns = computed(() => [
  { key: "device", label: localize("Equipo"), headerClass: "px-5", cellClass: "px-5" },
  { key: "status", label: localize("Estado"), headerClass: "px-5", cellClass: "px-5" },
  { key: "register_code", label: localize("Caja"), headerClass: "px-5", cellClass: "px-5" },
  { key: "last_seen_at", label: localize("Última conexión"), headerClass: "px-5", cellClass: "px-5" },
  { key: "actions", label: localize("Acciones"), align: "right", headerClass: "px-5", cellClass: "px-5" },
]);

const { showToast } = useNotifications();

const devices = ref([]);
const boundCodes = ref([]);
const loading = ref(false);
const saving = ref(false);
const bindModalVisible = ref(false);
const bindTarget = ref(null);
const bindCode = ref("");
const bindError = ref("");

const renameModalVisible = ref(false);
const renameTarget = ref(null);
const renameAlias = ref("");
const renameError = ref("");
const renaming = ref(false);

const replaceModalVisible = ref(false);
const replaceSource = ref(null);
const replaceTargetId = ref("");
const replaceError = ref("");
const replacing = ref(false);

const pendingCount = computed(
  () => devices.value.filter((row) => row.status === "PENDING").length,
);
const pendingDevices = computed(() =>
  devices.value.filter((row) => row.status === "PENDING" && !row.recovery_code),
);
const suggestedCodes = computed(() => {
  const used = new Set(boundCodes.value);
  return Array.from({ length: 8 }, (_, i) => `caja${i + 1}`).filter(
    (code) => !used.has(code) && code !== bindCode.value,
  );
});

const displayName = (row) =>
  row.display_name || row.alias || row.hostname || row.device_id;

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

const openRename = (row) => {
  renameTarget.value = row;
  renameAlias.value = row.alias || "";
  renameError.value = "";
  renameModalVisible.value = true;
};

const closeRename = () => {
  renameModalVisible.value = false;
  renameTarget.value = null;
  renameAlias.value = "";
  renameError.value = "";
};

const submitRename = async () => {
  if (!renameTarget.value) return;
  renaming.value = true;
  renameError.value = "";
  try {
    const res = await apiFetch(
      `/api/pos/devices/${encodeURIComponent(renameTarget.value.device_id)}`,
      {
        method: "PATCH",
        body: JSON.stringify({ alias: String(renameAlias.value || "").trim() }),
      },
    );
    if (!res.ok) {
      renameError.value = await readApiError(res);
      return;
    }
    closeRename();
    await load();
    showToast(localize("Nombre del equipo actualizado"), "success");
  } catch (e) {
    renameError.value = localize("No se pudo guardar el nombre del equipo");
  } finally {
    renaming.value = false;
  }
};

const openReplace = (row) => {
  if (row.status !== "BOUND" || !row.register_code) return;
  replaceSource.value = row;
  replaceTargetId.value = pendingDevices.value[0]?.device_id || "";
  replaceError.value = "";
  replaceModalVisible.value = true;
};

const closeReplace = () => {
  replaceModalVisible.value = false;
  replaceSource.value = null;
  replaceTargetId.value = "";
  replaceError.value = "";
};

const submitReplace = async () => {
  if (!replaceSource.value || !replaceTargetId.value) return;
  replacing.value = true;
  replaceError.value = "";
  try {
    const res = await apiFetch(
      `/api/pos/devices/${encodeURIComponent(replaceSource.value.device_id)}/replace`,
      {
        method: "POST",
        body: JSON.stringify({ new_device_id: replaceTargetId.value }),
      },
    );
    if (!res.ok) {
      replaceError.value = await readApiError(res);
      return;
    }
    closeReplace();
    await load();
    showToast(localize("Equipo reemplazado"), "success");
  } catch (e) {
    replaceError.value = localize("No se pudo reemplazar el equipo");
  } finally {
    replacing.value = false;
  }
};

const confirmState = ref({
  visible: false,
  title: "",
  message: "",
  confirmText: "Confirmar",
  isDanger: true,
  onConfirm: null,
});

const openConfirm = ({ title, message, confirmText = "Confirmar", isDanger = true, onConfirm }) => {
  confirmState.value = {
    visible: true,
    title,
    message,
    confirmText,
    isDanger,
    onConfirm,
  };
};

const closeConfirm = () => {
  confirmState.value = {
    ...confirmState.value,
    visible: false,
    onConfirm: null,
  };
};

const runConfirm = async () => {
  const action = confirmState.value.onConfirm;
  closeConfirm();
  if (typeof action === "function") await action();
};

const approveRecovery = (row) => {
  openConfirm({
    title: "Aprobar recuperación",
    message: "¿Aprobar la recuperación? El equipo anterior quedará deshabilitado.",
    confirmText: "Aprobar",
    isDanger: false,
    onConfirm: async () => {
      const res = await apiFetch(
        `/api/pos/devices/${encodeURIComponent(row.device_id)}/recovery-approve`,
        { method: "POST" },
      );
      if (!res.ok) {
        showToast(await readApiError(res), "error");
        return;
      }
      await load();
      showToast(localize("Recuperación aprobada"), "success");
    },
  });
};

const cancelRecovery = (row) => {
  openConfirm({
    title: "Rechazar recuperación",
    message: "¿Rechazar esta solicitud de recuperación?",
    confirmText: "Rechazar",
    isDanger: true,
    onConfirm: async () => {
      const res = await apiFetch(
        `/api/pos/devices/${encodeURIComponent(row.device_id)}/recovery-cancel`,
        { method: "POST" },
      );
      if (!res.ok) {
        showToast(await readApiError(res), "error");
        return;
      }
      await load();
      showToast(localize("Solicitud rechazada"), "success");
    },
  });
};

const release = (row) => {
  openConfirm({
    title: "Liberar caja",
    message: "¿Liberar esta caja? El equipo quedará pendiente.",
    confirmText: "Liberar",
    isDanger: true,
    onConfirm: async () => {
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
    },
  });
};

const disable = (row) => {
  openConfirm({
    title: "Deshabilitar equipo",
    message: "¿Deshabilitar este equipo? No podrá operar hasta volver a vincularlo.",
    confirmText: "Deshabilitar",
    isDanger: true,
    onConfirm: async () => {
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
    },
  });
};

onMounted(load);
</script>
