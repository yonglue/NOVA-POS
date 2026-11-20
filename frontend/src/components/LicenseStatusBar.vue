<!-- src/components/LicenseStatusBar.vue -->
<template>
  <div
    v-if="shouldShowBanner"
    class="shrink-0 border-b px-4 py-2"
    :class="barClass"
  >
    <div class="mx-auto flex max-w-[1600px] items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2">
        <ShieldAlert v-if="expired" :size="15" class="shrink-0" />
        <ShieldCheck v-else :size="15" class="shrink-0" />
        <p class="truncate text-xs font-bold">{{ bannerText }}</p>
        <span
          v-if="readOnly && !expired"
          class="hidden rounded-full bg-black/10 px-2 py-0.5 text-[10px] font-black uppercase tracking-wider sm:inline"
        >
          {{ $tv("Solo lectura") }}
        </span>
      </div>
      <button
        type="button"
        class="shrink-0 rounded-lg border border-current/25 bg-white/10 px-2.5 py-1 text-[11px] font-black transition-all hover:bg-white/20 active:scale-95"
        @click="openActivation"
      >
        {{ $tv("Activar Licencia") }}
      </button>
    </div>
  </div>

  <LicenseActivationModal v-model="activationVisible" />

  <BaseModal
    :visible="readOnlyNoticeVisible"
    :title="$tv('Modo de solo lectura')"
    size="sm"
    body-class="p-6 space-y-4"
    @update:visible="readOnlyNoticeVisible = $event"
  >
    <div class="flex items-start gap-3">
      <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-danger/10 text-danger">
        <ShieldAlert :size="21" />
      </div>
      <div class="space-y-1">
        <p class="text-sm font-bold text-primary">{{ $tv("Licencia vencida") }}</p>
        <p class="text-xs leading-relaxed text-muted">{{ readOnlyMessage }}</p>
      </div>
    </div>
    <p class="rounded-xl border border-line bg-surface-raised px-3 py-2.5 text-[11px] leading-relaxed text-muted">
      {{ $tv("Puedes consultar, exportar e imprimir. Las operaciones que modifican datos están bloqueadas hasta activar una licencia válida.") }}
    </p>
    <template #footer>
      <div class="flex justify-end gap-2">
        <AppButton type="button" variant="secondary" size="sm" @click="closeReadOnlyNotice">
          {{ $tv("Entendido") }}
        </AppButton>
        <AppButton type="button" variant="primary" size="sm" @click="openActivationFromNotice">
          {{ $tv("Activar Licencia") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted } from "vue";
import { ShieldAlert, ShieldCheck } from "lucide-vue-next";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import LicenseActivationModal from "./LicenseActivationModal.vue";
import { useLicense } from "../composables/useLicense";
import { useI18n, localizeTemplate } from "../composables/useI18n";

const {
  status,
  readOnly,
  trial,
  expired,
  daysLeft,
  shouldShowBanner,
  activationVisible,
  readOnlyNoticeVisible,
  readOnlyMessage,
  fetchLicenseStatus,
  openActivation,
  closeReadOnlyNotice,
} = useLicense();

const { currentLang } = useI18n();

const bannerText = computed(() => {
  currentLang.value;
  if (!status.value) return "";

  if (expired.value) {
    return localizeTemplate("Licencia vencida · modo de solo lectura");
  }

  if (trial.value) {
    return localizeTemplate("Período de prueba: quedan {days} días", {
      days: daysLeft.value,
    });
  }

  return localizeTemplate("La licencia vence en {days} días", {
    days: daysLeft.value,
  });
});

const barClass = computed(() => {
  if (expired.value) return "border-danger/30 bg-danger/10 text-danger";
  if (trial.value && daysLeft.value <= 7) return "border-warning/40 bg-warning/10 text-warning";
  return "border-accent/25 bg-accent/10 text-accent";
});

const openActivationFromNotice = () => {
  readOnlyNoticeVisible.value = false;
  openActivation();
};

let licenseTimer = null;
const refreshOnVisible = () => {
  if (document.visibilityState === "visible") fetchLicenseStatus(true);
};

onMounted(() => {
  fetchLicenseStatus();
  // 试用/授权可能在应用常驻期间到期：每 15 分钟刷新一次；回到前台立即刷新。
  licenseTimer = setInterval(() => fetchLicenseStatus(true), 15 * 60 * 1000);
  document.addEventListener("visibilitychange", refreshOnVisible);
});

onBeforeUnmount(() => {
  if (licenseTimer) clearInterval(licenseTimer);
  licenseTimer = null;
  document.removeEventListener("visibilitychange", refreshOnVisible);
});
</script>
