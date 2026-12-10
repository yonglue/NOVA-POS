<!-- 首次开机设备分配：现场登录用户给本机领一个空闲 caja，或申请恢复旧 caja。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="modalTitle"
    size="md"
    :closable="false"
    :escape-closes="false"
    body-class="p-6 space-y-4"
  >
    <template v-if="isPending">
      <div v-if="view !== 'recoveryPending'" class="flex items-start gap-3">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <Monitor :size="20" />
        </div>
        <div class="min-w-0">
          <h3 class="text-base font-black text-primary">{{ panelTitle }}</h3>
          <p class="mt-1 text-sm leading-relaxed text-secondary">{{ panelDetail }}</p>
        </div>
      </div>

      <div class="rounded-xl border border-line bg-surface-raised px-4 py-3 text-xs">
        <p class="font-bold text-primary">{{ displayName || $tv("Sin nombre") }}</p>
        <p class="mt-1 font-mono text-[11px] text-muted">{{ deviceId || "—" }}</p>
      </div>

      <label v-if="view !== 'recoveryPending'" class="block">
        <span class="mb-1.5 block text-[11px] font-black uppercase tracking-wide text-muted">
          {{ $tv("Nombre del equipo (opcional)") }}
        </span>
        <input
          v-model="aliasInput"
          type="text"
          autocomplete="off"
          data-testid="device-setup-alias"
          class="h-11 w-full rounded-lg border border-line bg-surface px-3 text-sm font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
          :placeholder="$tv('Ej. Mostrador principal')"
          @keydown.enter.prevent="view === 'claim' ? submitClaim() : submitRecovery()"
        />
      </label>

      <div v-if="loadingOptions" class="py-6 text-center text-sm text-muted">
        {{ $tv("Buscando cajas disponibles...") }}
      </div>

      <template v-else-if="view === 'recoveryPending'">
        <div class="rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 text-sm leading-relaxed text-warning">
          <p class="font-black">{{ $tv("Solicitud de recuperación enviada") }}</p>
          <p class="mt-1">
            {{ $tv("El administrador debe aprobar que este equipo tome la caja") }}
            <span class="font-mono font-black">{{ recoveryCode }}</span>.
            {{ $tv("Cuando la apruebe, esta ventana se cerrará sola.") }}
          </p>
          <p v-if="recoveryRequestedBy" class="mt-1 text-xs opacity-80">
            {{ $tv("Solicitado por") }}: {{ recoveryRequestedBy }}
          </p>
        </div>
        <p class="text-xs leading-relaxed text-muted">
          {{ $tv("Si prefiere no esperar, puede elegir una caja libre; la solicitud se cancelará.") }}
        </p>
      </template>

      <template v-else-if="view === 'recovery'">
        <div>
          <p class="mb-2 text-[11px] font-black uppercase tracking-wide text-muted">
            {{ $tv("Cajas ya vinculadas") }}
          </p>
          <div v-if="boundRegisters.length" class="grid grid-cols-2 gap-2">
            <button
              v-for="reg in boundRegisters"
              :key="reg.register_code"
              type="button"
              class="rounded-lg border px-3 py-2.5 text-left transition"
              :class="
                selectedRecoveryCode === reg.register_code
                  ? 'border-accent bg-accent/10 text-accent'
                  : 'border-line bg-surface text-secondary hover:border-accent/60 hover:text-accent'
              "
              @click="selectRecovery(reg.register_code)"
            >
              <span class="block font-mono text-sm font-black">{{ reg.register_code }}</span>
              <span class="mt-0.5 block truncate text-[11px] text-muted">{{ reg.display_name }}</span>
            </button>
          </div>
          <p v-else class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs text-muted">
            {{ $tv("No hay cajas vinculadas para recuperar.") }}
          </p>
        </div>

        <div
          v-if="selectedRecoveryCode"
          class="rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 text-xs leading-relaxed text-warning"
        >
          {{
            $tv(
              "Al aprobar, el equipo anterior quedará deshabilitado y este equipo tomará la caja seleccionada.",
            )
          }}
        </div>
      </template>

      <template v-else>
        <div>
          <div class="mb-2 flex items-center justify-between gap-2">
            <p class="text-[11px] font-black uppercase tracking-wide text-muted">
              {{ $tv("Cajas disponibles") }}
            </p>
            <button
              v-if="availableCodes.length > 6"
              type="button"
              class="-my-1 text-[11px] font-bold text-accent hover:underline"
              @click="showAllCodes = !showAllCodes"
            >
              {{ showAllCodes ? $tv("Ver menos") : $tv("Ver más cajas") }}
            </button>
          </div>
          <div v-if="visibleAvailableCodes.length" class="grid grid-cols-3 gap-2">
            <button
              v-for="code in visibleAvailableCodes"
              :key="code"
              type="button"
              class="rounded-lg border px-2 py-2.5 text-sm font-mono font-bold transition"
              :class="
                selectedCode === code
                  ? 'border-accent bg-accent/10 text-accent'
                  : 'border-line bg-surface text-secondary hover:border-accent/60 hover:text-accent'
              "
              @click="selectCode(code)"
            >
              {{ code }}
            </button>
          </div>
          <p v-else class="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
            {{ $tv("No hay cajas libres. Escriba un número nuevo.") }}
          </p>
        </div>

        <label class="block">
          <span class="mb-1.5 block text-[11px] font-black uppercase tracking-wide text-muted">
            {{ $tv("Otro número") }}
          </span>
          <input
            v-model="customCode"
            type="text"
            autocomplete="off"
            data-testid="device-setup-custom-code"
            class="h-11 w-full rounded-lg border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent focus:ring-2 focus:ring-accent/10"
            placeholder="caja11"
            @input="selectedCode = ''"
            @keydown.enter.prevent="submitClaim"
          />
        </label>

        <button
          v-if="boundRegisters.length"
          type="button"
          class="inline-flex items-center gap-1.5 text-xs font-bold text-accent hover:underline"
          @click="openRecovery"
        >
          <RotateCcw :size="14" />
          {{ $tv("¿Este equipo ya tenía una caja? Recuperarla") }}
        </button>
      </template>
    </template>

    <template v-else>
      <div class="space-y-2">
        <h3 class="text-base font-black text-primary">{{ statusTitle }}</h3>
        <p class="text-sm leading-relaxed text-secondary">{{ statusDetail }}</p>
      </div>
    </template>

    <p v-if="errorText" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-bold text-danger">
      {{ errorText }}
    </p>

    <template #footer>
      <div class="flex flex-wrap justify-end gap-2">
        <AppButton variant="secondary" size="md" :disabled="claiming || requestingRecovery" @click="retry">
          {{ $tv("Reintentar") }}
        </AppButton>
        <template v-if="isPending">
          <AppButton
            v-if="view === 'recovery'"
            variant="secondary"
            size="md"
            :disabled="requestingRecovery"
            @click="view = 'claim'"
          >
            {{ $tv("Volver") }}
          </AppButton>
          <AppButton
            v-if="view === 'recoveryPending'"
            variant="secondary"
            size="md"
            :disabled="claiming"
            @click="view = 'claim'"
          >
            {{ $tv("Elegir una caja libre") }}
          </AppButton>
          <AppButton
            v-else-if="view === 'recovery'"
            variant="primary"
            size="md"
            :disabled="requestingRecovery || !selectedRecoveryCode"
            @click="submitRecovery"
          >
            {{ requestingRecovery ? $tv("Enviando...") : $tv("Solicitar recuperación") }}
          </AppButton>
          <AppButton
            v-else
            variant="primary"
            size="md"
            :disabled="claiming || !selectedCodeValue"
            @click="submitClaim"
          >
            {{ claiming ? $tv("Guardando...") : $tv("Vincular") }}
          </AppButton>
        </template>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { Monitor, RotateCcw } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { localize } from "../../composables/useI18n";
import { useDeviceIdentity } from "../../composables/useDeviceIdentity";
import { apiFetch, readApiError } from "../../utils/api";

const emit = defineEmits(["claimed"]);

const {
  deviceId,
  alias,
  displayName,
  status,
  error,
  devicePending,
  recoveryCode,
  recoveryRequestedBy,
  ensureDevice,
} = useDeviceIdentity();

const availableCodes = ref([]);
const boundRegisters = ref([]);
const showAllCodes = ref(false);
const selectedCode = ref("");
const customCode = ref("");
const aliasInput = ref("");
const view = ref("claim");
const selectedRecoveryCode = ref("");
const loadingOptions = ref(false);
const claiming = ref(false);
const requestingRecovery = ref(false);
const errorText = ref("");
let pollTimer = null;

const visible = computed(() => devicePending.value);
const isPending = computed(() => status.value === "PENDING");
const selectedCodeValue = computed(() =>
  String(customCode.value || selectedCode.value || "").trim(),
);
const visibleAvailableCodes = computed(() =>
  showAllCodes.value ? availableCodes.value : availableCodes.value.slice(0, 6),
);
const modalTitle = computed(() => {
  if (view.value === "recoveryPending") return localize("Recuperación en espera");
  if (view.value === "recovery") return localize("Recuperar caja");
  return localize("Vincular equipo");
});
const panelTitle = computed(() =>
  view.value === "recovery"
    ? localize("Recuperar una caja existente")
    : localize("Asignar caja a este equipo"),
);
const panelDetail = computed(() =>
  view.value === "recovery"
    ? localize("Elija una caja ya vinculada. El administrador debe aprobar el cambio.")
    : localize("Asigne a este equipo el número de caja que usará en el mostrador."),
);

const statusTitle = computed(() => {
  if (status.value === "DISABLED") return localize("Equipo deshabilitado");
  if (status.value === "MISMATCH") return localize("Identidad del equipo no coincide");
  if (status.value === "UNKNOWN") return localize("Equipo no registrado");
  return localize("Equipo pendiente de vincular");
});

const statusDetail = computed(() => {
  if (error.value) return error.value;
  if (status.value === "DISABLED") {
    return localize("Pida al administrador que lo reactive o lo vuelva a vincular.");
  }
  if (status.value === "MISMATCH") {
    return localize("Cierre y vuelva a abrir NOVA POS para registrarlo de nuevo.");
  }
  if (status.value === "UNKNOWN") {
    return localize("Cierre y vuelva a abrir NOVA POS para registrarlo de nuevo.");
  }
  return localize("No se pudo cargar la lista de cajas.");
});

const selectCode = (code) => {
  selectedCode.value = code;
  customCode.value = "";
  errorText.value = "";
};

const selectRecovery = (code) => {
  selectedRecoveryCode.value = code;
  errorText.value = "";
};

const openRecovery = () => {
  view.value = "recovery";
  errorText.value = "";
  if (!selectedRecoveryCode.value && boundRegisters.value.length) {
    selectedRecoveryCode.value = boundRegisters.value[0].register_code;
  }
};

const loadOptions = async () => {
  if (!isPending.value) return;
  loadingOptions.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch("/api/pos/devices/options");
    if (!res.ok) {
      errorText.value = await readApiError(res);
      return;
    }
    const data = await res.json();
    availableCodes.value = Array.isArray(data.available_codes)
      ? data.available_codes
      : [];
    boundRegisters.value = Array.isArray(data.bound_registers)
      ? data.bound_registers
      : [];
    const serverAlias = data.device?.alias || "";
    if (!aliasInput.value && serverAlias) aliasInput.value = serverAlias;
    if (data.device?.recovery_code) view.value = "recoveryPending";

    // 其它收银机可能刚好抢走了刚才选中的号；自动落到第一个仍可用的号。
    if (
      selectedCode.value &&
      !availableCodes.value.includes(selectedCode.value)
    ) {
      selectedCode.value = "";
    }
    if (!selectedCodeValue.value && availableCodes.value.length) {
      selectedCode.value = availableCodes.value[0];
    }
    if (
      selectedRecoveryCode.value &&
      !boundRegisters.value.some(
        (reg) => reg.register_code === selectedRecoveryCode.value,
      )
    ) {
      selectedRecoveryCode.value = "";
    }
    if (!selectedRecoveryCode.value && boundRegisters.value.length) {
      selectedRecoveryCode.value = boundRegisters.value[0].register_code;
    }
  } catch (e) {
    errorText.value = localize("No se pudo cargar la lista de cajas");
  } finally {
    loadingOptions.value = false;
  }
};

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
};

const shouldPoll = computed(
  () => status.value === "DISABLED" || !!recoveryCode.value,
);

const startPolling = () => {
  if (pollTimer) return;
  pollTimer = setInterval(async () => {
    if (!visible.value || !shouldPoll.value) {
      stopPolling();
      return;
    }
    await ensureDevice({ force: true });
    if (status.value === "BOUND") {
      stopPolling();
      emit("claimed");
      return;
    }
    if (!shouldPoll.value) stopPolling();
  }, 5000);
};

const retry = async () => {
  errorText.value = "";
  await ensureDevice({ force: true });
  if (status.value === "BOUND") {
    stopPolling();
    emit("claimed");
    return;
  }
  if (isPending.value) {
    await loadOptions();
    return;
  }
  if (status.value === "DISABLED") {
    errorText.value = localize(
      "Este equipo sigue deshabilitado. Un administrador debe entrar en Sistema → Dispositivos y pulsar Volver a vincular.",
    );
    startPolling();
  }
};

const submitClaim = async () => {
  if (!isPending.value || claiming.value) return;
  const code = selectedCodeValue.value;
  if (!code) {
    errorText.value = localize("Indique el número de caja");
    return;
  }
  claiming.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch(
      `/api/pos/devices/${encodeURIComponent(deviceId.value)}/claim`,
      {
        method: "POST",
        body: JSON.stringify({
          register_code: code,
          alias: String(aliasInput.value || "").trim(),
        }),
      },
    );
    if (!res.ok) {
      errorText.value = await readApiError(res);
      return;
    }
    await ensureDevice({ force: true });
    if (status.value !== "BOUND") {
      errorText.value = localize("No se pudo vincular el equipo");
      return;
    }
    stopPolling();
    emit("claimed");
  } catch (e) {
    errorText.value = localize("No se pudo vincular el equipo");
  } finally {
    claiming.value = false;
  }
};

const submitRecovery = async () => {
  if (!isPending.value || requestingRecovery.value) return;
  const code = selectedRecoveryCode.value;
  if (!code) {
    errorText.value = localize("Seleccione la caja que desea recuperar");
    return;
  }
  requestingRecovery.value = true;
  errorText.value = "";
  try {
    const res = await apiFetch(
      `/api/pos/devices/${encodeURIComponent(deviceId.value)}/recovery-request`,
      {
        method: "POST",
        body: JSON.stringify({ register_code: code }),
      },
    );
    if (!res.ok) {
      errorText.value = await readApiError(res);
      return;
    }
    await ensureDevice({ force: true });
    view.value = "recoveryPending";
    startPolling();
  } catch (e) {
    errorText.value = localize("No se pudo enviar la solicitud de recuperación");
  } finally {
    requestingRecovery.value = false;
  }
};

watch(
  () => [status.value, visible.value, recoveryCode.value],
  () => {
    if (!visible.value) {
      stopPolling();
      return;
    }
    if (isPending.value) loadOptions();
    if (status.value === "DISABLED" || recoveryCode.value) startPolling();
    else stopPolling();
  },
);

onMounted(async () => {
  if (!status.value) await ensureDevice();
  if (alias.value && !aliasInput.value) aliasInput.value = alias.value;
  if (visible.value && isPending.value) await loadOptions();
  if (visible.value && (status.value === "DISABLED" || recoveryCode.value)) {
    startPolling();
  }
});

onUnmounted(stopPolling);
</script>
