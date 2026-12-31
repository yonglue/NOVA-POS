<!-- Pago Móvil 人工核验确认：收银员对照银行 App 核对参考号/金额/付款人后确认 -->
<script setup>
import { computed, ref, watch } from "vue";
import { ShieldCheck } from "lucide-vue-next";

import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import { formatMoney } from "../../utils/money";
import { normalizePagoMovilReference } from "../../utils/pagoMovil";

const props = defineProps({
  visible: { type: Boolean, default: false },
  reference: { type: String, default: "" },
  amountBs: { type: Number, default: 0 },
  amountUsd: { type: Number, default: 0 },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
});

const emit = defineEmits(["cancel", "confirm"]);
const checked = ref(false);

const normalizedReference = computed(() =>
  normalizePagoMovilReference(props.reference),
);

watch(
  () => [props.visible, props.reference],
  ([visible]) => {
    if (visible) checked.value = false;
  },
);

const confirm = () => {
  if (props.loading || !checked.value) return;
  emit("confirm");
};
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Verificar Pago Móvil')"
    size="md"
    :z-index="270"
    :closable="!loading"
    @close="$emit('cancel')"
  >
    <div class="space-y-4 px-6 py-5">
      <div class="flex items-start gap-3">
        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <ShieldCheck :size="18" />
        </span>
        <p class="text-sm font-semibold leading-relaxed text-primary">
          {{ $tv("Revise la referencia y el monto antes de confirmar.") }}
        </p>
      </div>

      <div class="space-y-2 rounded-xl border border-line bg-surface-raised p-4">
        <div class="flex items-center justify-between gap-3 text-xs">
          <span class="font-bold uppercase tracking-wider text-muted">{{ $tv("Referencia") }}</span>
          <span data-testid="pago-movil-verify-ref" class="font-mono text-base font-black text-primary">
            {{ normalizedReference }}
          </span>
        </div>
        <div class="flex items-center justify-between gap-3 text-xs">
          <span class="font-bold uppercase tracking-wider text-muted">{{ $tv("Monto por Pago Móvil") }}</span>
          <span data-testid="pago-movil-verify-amount" class="font-mono text-sm font-black text-primary">
            Bs {{ formatMoney(amountBs, { withSymbol: false }) }}
          </span>
        </div>
        <div class="flex items-center justify-between gap-3 text-xs">
          <span class="font-bold uppercase tracking-wider text-muted">{{ $tv("Equivalente en USD") }}</span>
          <span class="font-mono text-sm font-bold text-secondary">
            {{ formatMoney(amountUsd) }}
          </span>
        </div>
      </div>

      <label class="flex cursor-pointer items-start gap-3 rounded-xl border border-line bg-surface p-3.5">
        <input
          v-model="checked"
          type="checkbox"
          data-testid="pago-movil-verify-check"
          class="mt-0.5 h-5 w-5 shrink-0 cursor-pointer accent-[var(--color-accent)]"
        />
        <span class="text-sm font-semibold leading-snug text-primary">
          {{ $tv("Confirmo que verifiqué en la aplicación bancaria la referencia, el monto y los datos del pagador.") }}
        </span>
      </label>

      <p class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-xs font-semibold leading-relaxed text-muted">
        {{ $tv("NOVA POS no consulta al banco. Esta confirmación queda registrada con su usuario y hora.") }}
      </p>

      <p
        v-if="error"
        role="alert"
        class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger"
      >
        {{ error }}
      </p>
    </div>

    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="loading" @click="$emit('cancel')">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          data-testid="pago-movil-verify-confirm"
          variant="success"
          size="md"
          write-action
          :loading="loading"
          :disabled="!checked"
          @click="confirm"
        >
          {{ $tv("Confirmar cobro") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
