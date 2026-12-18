<template>
  <div
    v-if="readonly"
    data-testid="readonly-banner"
    class="shrink-0 border-b px-3 py-2 text-[11px] font-semibold leading-relaxed"
    :class="stale ? 'border-danger/30 bg-danger/10 text-danger' : 'border-warning/30 bg-warning/10 text-warning'"
  >
    <div class="mx-auto flex max-w-[1600px] items-start gap-2">
      <Lock :size="14" class="mt-0.5 shrink-0" />
      <div class="min-w-0">
        <p class="font-black">
          {{ stale ? "Solo lectura · datos desactualizados" : "Solo lectura" }}
        </p>
        <p class="mt-0.5 font-medium opacity-90">
          {{ dataAsOf ? `Datos al ${caracas} (Venezuela) / ${beijing} (Beijing)` : "Esperando la primera sincronización" }}
        </p>
        <p v-if="!stale" class="mt-0.5 text-[10px] font-medium opacity-75">
          Los cobros del propietario se registran aparte y se sincronizan con la tienda.
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { Lock } from "lucide-vue-next";
import { useCapabilities } from "../composables/useCapabilities";

const { readonly, stale, dataAsOf } = useCapabilities();

const fmt = (iso, timeZone) => {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("es-VE", {
    timeZone,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
};

const caracas = computed(() => fmt(dataAsOf.value, "America/Caracas"));
const beijing = computed(() => fmt(dataAsOf.value, "Asia/Shanghai"));
</script>
