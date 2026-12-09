<template>
  <div
    v-if="devicePending"
    class="shrink-0 border-b border-warning/30 bg-warning/10 px-4 py-2 text-xs text-primary"
  >
    <div class="mx-auto flex max-w-[1600px] items-center justify-between gap-3">
      <p class="min-w-0">
        <span class="font-bold">{{ statusLabel }}</span>
        <span class="ml-2 text-secondary">{{ detail }}</span>
      </p>
      <button
        type="button"
        class="shrink-0 rounded-md border border-warning/40 px-2.5 py-1 font-bold text-warning hover:bg-warning/10"
        @click="retry"
      >
        {{ $tv("Reintentar") }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { localize } from "../composables/useI18n";
import { useDeviceIdentity } from "../composables/useDeviceIdentity";

const { deviceId, status, error, devicePending, ensureDevice } = useDeviceIdentity();

const statusLabel = computed(() => {
  if (status.value === "DISABLED") return localize("Equipo deshabilitado");
  if (status.value === "MISMATCH") return localize("Identidad del equipo no coincide");
  if (status.value === "UNKNOWN") return localize("Equipo no registrado");
  return localize("Equipo pendiente de vincular");
});

const detail = computed(() => {
  if (error.value) return error.value;
  if (status.value === "DISABLED") {
    return localize("Pida al administrador que lo reactive o lo vuelva a vincular.");
  }
  if (status.value === "MISMATCH") {
    return localize("Cierre y vuelva a abrir NOVA POS para registrarlo de nuevo.");
  }
  return localize(
    "Pida al administrador que lo vincule en Configuración > Dispositivos.",
  );
});

const retry = () => ensureDevice({ force: true });
</script>
