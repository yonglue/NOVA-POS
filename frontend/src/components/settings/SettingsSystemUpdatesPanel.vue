<template>
<div class="grid gap-6 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
  <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5">
    <div class="flex items-center gap-3 border-b border-line pb-4">
      <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
        <Laptop :size="20" />
      </div>
      <div>
        <h3 class="font-bold text-primary text-base">{{ $tv("Información del Sistema") }}</h3>
        <p class="text-xs text-muted mt-0.5">{{ $tv("Versión instalada y actualización disponible") }}</p>
      </div>
    </div>

    <div class="grid gap-4 sm:grid-cols-2">
      <div class="bg-surface-raised p-5 rounded-xl border border-line">
        <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Versión Actual") }}</p>
        <p data-testid="system-version" class="font-mono text-2xl font-black text-primary">v{{ sysVersion.version || $tv('Desconocida') }}</p>
      </div>
      <div class="bg-surface-raised p-5 rounded-xl border border-line">
        <p class="text-xs text-muted font-bold uppercase mb-1">{{ $tv("Fecha de Compilación") }}</p>
        <p data-testid="system-build-date" class="font-mono text-base font-bold text-primary">{{ sysVersion.build_date || 'N/A' }}</p>
      </div>
    </div>

    <p class="text-[11px] text-muted">
      {{ $tv("Desarrollado por") }} Elias Liang ·
      <a class="text-accent hover:underline" href="mailto:l19928921314@gmail.com">l19928921314@gmail.com</a>
    </p>

  </div>

  <div class="bg-surface p-6 rounded-xl border border-line shadow-sm flex flex-col gap-4">
    <h3 class="font-bold text-primary text-base">{{ $tv("Actualizaciones") }}</h3>
    <AppButton variant="secondary" size="md" block :loading="isCheckingUpdates" :disabled="isCheckingUpdates" :icon="RefreshCw" data-testid="system-check-updates" @click="$emit('check-updates')">
      {{ isCheckingUpdates ? $tv('Buscando actualizaciones...') : $tv('Buscar Actualizaciones') }}
    </AppButton>
    <div
      v-if="updateResult && !isCheckingUpdates"
      data-testid="system-update-result"
      class="rounded-lg border px-3 py-2 text-xs leading-relaxed"
      :class="updateResult.has_update
        ? 'border-accent/30 bg-accent/10 text-accent'
        : ((updateResult.error || updateResult.enabled === false) ? 'border-warning/30 bg-warning/10 text-warning' : 'border-success/30 bg-success/10 text-success')"
    >
      <p class="font-bold">{{ updateResultLabel }}</p>
      <a
        v-if="updateResult.has_update && updateResult.release_url"
        :href="updateResult.release_url"
        target="_blank"
        rel="noopener"
        class="mt-1 inline-flex items-center gap-1 font-bold underline underline-offset-2"
      >{{ $tv("Ir a la descarga") }}</a>
    </div>
    <div v-if="showAutoUpdate" class="space-y-2" data-testid="system-auto-update">
      <template v-if="autoUpdatePhase === 'downloading' || autoUpdatePhase === 'verifying'">
        <p class="text-xs font-bold text-primary" data-testid="system-update-progress-label">
          {{ autoUpdatePhase === 'verifying'
            ? $tv("Verificando archivo...")
            : localizeTemplate("Descargando actualización... {percent}%", { percent: autoUpdatePercent }) }}
        </p>
        <div class="h-2 rounded-full bg-surface-raised border border-line overflow-hidden">
          <div class="h-full bg-accent transition-all duration-300" :style="{ width: autoUpdatePercent + '%' }"></div>
        </div>
      </template>
      <p v-else-if="autoUpdatePhase === 'ready'" class="text-[11px] text-muted leading-relaxed">
        {{ $tv("La actualización está lista. Al instalar se reiniciará el servicio y la ventana se cerrará unos minutos; los datos no se pierden.") }}
      </p>
      <input
        v-if="autoUpdatePhase === 'ready' && !autoUpdatePgSaved"
        v-model="updatePgPassword"
        type="password"
        autocomplete="off"
        data-testid="system-update-pg-password"
        :placeholder="$tv('Contraseña de PostgreSQL (superusuario)')"
        class="w-full rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs text-primary"
      />
      <AppButton
        v-if="autoUpdatePhase === 'idle' || autoUpdatePhase === 'error'"
        variant="primary"
        size="md"
        block
        :loading="autoUpdateLoading"
        :disabled="autoUpdateLoading"
        :icon="Download"
        data-testid="system-update-download"
        @click="$emit('download-update')"
      >{{ $tv("Descargar actualización") }}</AppButton>
      <AppButton
        v-else-if="autoUpdatePhase === 'ready'"
        variant="primary"
        size="md"
        block
        :loading="autoUpdateLoading"
        :disabled="autoUpdateLoading || (!autoUpdatePgSaved && !updatePgPassword.trim())"
        :icon="Rocket"
        data-testid="system-update-install"
        @click="$emit('ask-install')"
      >{{ $tv("Instalar actualización") }}</AppButton>
      <p v-else-if="autoUpdatePhase === 'installing'" class="text-xs font-bold text-accent" data-testid="system-update-installing">
        {{ $tv("Instalando actualización... no apague esta computadora") }}
      </p>
      <p v-if="autoUpdateErrorLabel" class="text-[11px] text-danger font-bold" data-testid="system-update-error">{{ autoUpdateErrorLabel }}</p>
    </div>
    <p class="mt-auto text-[11px] text-muted">{{ $tv("Las actualizaciones se instalan desde el paquete del sistema.") }}</p>
  </div>
</div>
</template>

<script setup>
import { Laptop, RefreshCw, Download, Rocket } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import { localizeTemplate } from "../../composables/useI18n";

const updatePgPassword = defineModel("updatePgPassword", { type: String, default: "" });

defineProps({
  sysVersion: { type: Object, default: () => ({}) },
  isCheckingUpdates: { type: Boolean, default: false },
  updateResult: { type: Object, default: null },
  updateResultLabel: { type: String, default: "" },
  showAutoUpdate: { type: Boolean, default: false },
  autoUpdatePhase: { type: String, default: "idle" },
  autoUpdatePercent: { type: Number, default: 0 },
  autoUpdatePgSaved: { type: Boolean, default: false },
  autoUpdateLoading: { type: Boolean, default: false },
  autoUpdateErrorLabel: { type: String, default: "" },
});

defineEmits(["check-updates", "download-update", "ask-install"]);
</script>
