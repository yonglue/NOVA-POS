<!-- 手工改价审批：整单一次管理员确认，展示目录价与提交价差额 -->
<script setup>
import { nextTick, ref, watch } from "vue";
import { ShieldCheck, TrendingDown, TrendingUp } from "lucide-vue-next";

import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import { formatMoney } from "../../utils/money";

const props = defineProps({
  visible: { type: Boolean, default: false },
  items: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
});

const emit = defineEmits(["cancel", "confirm"]);
const password = ref("");
const reason = ref("");
const inputRef = ref(null);

const reset = () => {
  password.value = "";
  reason.value = "";
};

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return;
    reset();
    await nextTick();
    inputRef.value?.focus();
  },
);

const submit = () => {
  if (props.loading || !password.value.trim()) return;
  emit("confirm", {
    pin: password.value,
    reason: reason.value.trim(),
  });
};

const deltaClass = (value) => (Number(value) >= 0 ? "text-success" : "text-danger");
const deltaIcon = (value) => (Number(value) >= 0 ? TrendingUp : TrendingDown);
const signed = (value) => {
  const amount = Number(value) || 0;
  return `${amount >= 0 ? "+" : "-"}$${formatMoney(Math.abs(amount), { withSymbol: false })}`;
};
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Autorizar cambio de precio')"
    size="md"
    :closable="!loading"
    @close="$emit('cancel')"
  >
    <div class="space-y-4 px-6 py-5">
      <div class="flex items-start gap-3">
        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-warning/10 text-warning">
          <ShieldCheck :size="18" />
        </span>
        <div class="min-w-0">
          <p class="text-sm font-semibold text-primary">
            {{ $tv("Esta venta contiene precios modificados manualmente.") }}
          </p>
          <p class="mt-1 text-xs leading-relaxed text-muted">
            {{ $tv("Ingrese la contraseña de un administrador o gerente autorizado para continuar.") }}
          </p>
        </div>
      </div>

      <div class="max-h-52 overflow-y-auto rounded-xl border border-line bg-surface-raised">
        <div
          v-for="line in items"
          :key="`${line.oem}-${line.unit_code}-${line.catalog_price}-${line.submitted_price}`"
          class="grid grid-cols-[1fr_auto] gap-3 border-b border-line/60 px-3 py-2.5 last:border-b-0"
        >
          <div class="min-w-0">
            <p class="truncate text-xs font-bold text-primary">{{ line.name || line.oem }}</p>
            <p class="mt-0.5 truncate font-mono text-[10px] text-muted">
              {{ line.oem }} · {{ line.unit_code === "base" ? $tv("Unidad") : $tv("Empaque") }}
            </p>
            <p class="mt-1 font-mono text-[11px] text-muted">
              {{ $tv("Lista") }} ${{ formatMoney(Number(line.catalog_price), { withSymbol: false }) }}
              →
              <span class="font-bold text-primary">${{ formatMoney(Number(line.submitted_price), { withSymbol: false }) }}</span>
            </p>
          </div>
          <div class="flex flex-col items-end justify-center">
            <component :is="deltaIcon(line.difference)" :size="14" :class="deltaClass(line.difference)" />
            <span class="mt-1 font-mono text-xs font-bold" :class="deltaClass(line.difference)">
              {{ signed(line.difference) }}
            </span>
          </div>
        </div>
      </div>

      <div class="space-y-2">
        <label class="block text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Contraseña de administrador / gerente") }}
        </label>
        <input
          ref="inputRef"
          v-model="password"
          type="password"
          autocomplete="off"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none transition-colors focus:border-accent"
          :placeholder="$tv('Ingrese la contraseña')"
          @keydown.enter.prevent="submit"
        />
      </div>

      <div class="space-y-2">
        <label class="block text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Motivo (opcional)") }}
        </label>
        <textarea
          v-model="reason"
          rows="2"
          maxlength="300"
          class="w-full resize-none rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm text-primary outline-none transition-colors focus:border-accent"
          :placeholder="$tv('Ej.: precio acordado con el cliente')"
        />
      </div>

      <p v-if="error" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">
        {{ error }}
      </p>
    </div>

    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="loading" @click="$emit('cancel')">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          write-action
          :loading="loading"
          :disabled="!password.trim()"
          @click="submit"
        >
          {{ $tv("Autorizar y cobrar") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
