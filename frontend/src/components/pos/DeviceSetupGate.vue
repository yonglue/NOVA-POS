<!-- 首次开机设备分配：现场登录用户给本机领一个空闲 caja。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Vincular equipo')"
    size="md"
    :closable="false"
    :escape-closes="false"
    body-class="p-6 space-y-4"
  >
    <template v-if="isPending">
      <div class="flex items-start gap-3">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <Monitor :size="20" />
        </div>
        <div class="min-w-0">
          <h3 class="text-base font-black text-primary">{{ $tv("Asignar caja a este equipo") }}</h3>
          <p class="mt-1 text-sm leading-relaxed text-secondary">
            {{ $tv("Asigne a este equipo el número de caja que usará en el mostrador.") }}
          </p>
        </div>
      </div>

      <div class="rounded-xl border border-line bg-surface-raised px-4 py-3 text-xs">
        <p class="font-bold text-primary">{{ hostname || $tv("Sin nombre") }}</p>
        <p class="mt-1 font-mono text-[11px] text-muted">{{ deviceId || "—" }}</p>
      </div>

      <div v-if="loadingOptions" class="py-6 text-center text-sm text-muted">
        {{ $tv("Buscando cajas disponibles...") }}
      </div>
      <template v-else>
        <div>
          <p class="mb-2 text-[11px] font-black uppercase tracking-wide text-muted">
            {{ $tv("Cajas disponibles") }}
          </p>
          <div v-if="availableCodes.length" class="grid grid-cols-3 gap-2">
            <button
              v-for="code in availableCodes"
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
      <div class="flex justify-end gap-2">
        <AppButton variant="secondary" size="md" :disabled="claiming" @click="retry">
          {{ $tv("Reintentar") }}
        </AppButton>
        <AppButton
          v-if="isPending"
          variant="primary"
          size="md"
          :disabled="claiming || !selectedCodeValue"
          @click="submitClaim"
        >
          {{ claiming ? $tv("Guardando...") : $tv("Vincular") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Monitor } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import { localize } from "../../composables/useI18n";
import { useDeviceIdentity } from "../../composables/useDeviceIdentity";
import { apiFetch, readApiError } from "../../utils/api";

const emit = defineEmits(["claimed"]);

const {
  deviceId,
  hostname,
  status,
  error,
  devicePending,
  ensureDevice,
} = useDeviceIdentity();

const availableCodes = ref([]);
const selectedCode = ref("");
const customCode = ref("");
const loadingOptions = ref(false);
const claiming = ref(false);
const errorText = ref("");

const visible = computed(() => devicePending.value);
const isPending = computed(() => status.value === "PENDING");
const selectedCodeValue = computed(() =>
  String(customCode.value || selectedCode.value || "").trim(),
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
  } catch (e) {
    errorText.value = localize("No se pudo cargar la lista de cajas");
  } finally {
    loadingOptions.value = false;
  }
};

const retry = async () => {
  errorText.value = "";
  await ensureDevice({ force: true });
  if (isPending.value) await loadOptions();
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
        body: JSON.stringify({ register_code: code }),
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
    emit("claimed");
  } catch (e) {
    errorText.value = localize("No se pudo vincular el equipo");
  } finally {
    claiming.value = false;
  }
};

watch(
  () => [status.value, visible.value],
  () => {
    if (visible.value && isPending.value) loadOptions();
  },
);

onMounted(async () => {
  if (!status.value) await ensureDevice();
  if (visible.value && isPending.value) await loadOptions();
});
</script>
