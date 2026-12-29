<template>
  <div
    v-if="error"
    class="flex min-h-screen items-center justify-center bg-surface-raised p-6"
    role="alert"
    data-testid="app-error-boundary"
  >
    <div class="w-full max-w-md rounded-2xl border border-line bg-surface p-6 text-center shadow">
      <h1 class="text-lg font-bold text-primary">{{ localize("Algo salió mal") }}</h1>
      <p class="mt-2 text-sm text-secondary">
        {{ localize("Esta pantalla encontró un error. Puede recargar o volver al inicio.") }}
      </p>
      <pre v-if="error" class="mt-3 max-h-32 overflow-auto rounded bg-surface-raised p-2 text-left text-xs">{{ error }}</pre>
      <div class="mt-5 flex justify-center gap-3">
        <button
          type="button"
          class="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white"
          @click="reload"
        >{{ localize("Recargar") }}</button>
        <button
          type="button"
          class="rounded-lg border border-line px-4 py-2 text-sm font-semibold"
          @click="goHome"
        >{{ localize("Ir al inicio") }}</button>
      </div>
    </div>
  </div>
  <slot v-else />
</template>

<script setup>
import { onErrorCaptured, ref } from "vue";
import { localize } from "../composables/useI18n";

const error = ref("");

// 拦截子树渲染/生命周期异常，避免白屏且无恢复入口。
onErrorCaptured((err, _instance, info) => {
  console.error("[AppErrorBoundary]", info, err);
  error.value = (err && err.message) || String(err);
  return false;
});

const reload = () => window.location.reload();
const goHome = () => {
  window.location.href = "/";
};
</script>