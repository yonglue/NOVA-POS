<template>
  <MobileBottomSheet
    :open="open"
    :title="title"
    :close-disabled="submitting"
    body-class="px-4 py-4"
    @close="emit('close')"
  >
    <div class="space-y-3" data-testid="inventory-review-panel">
      <div class="rounded-xl border border-line bg-surface-raised p-3">
        <div class="flex items-center justify-between gap-2">
          <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.summary }}</p>
          <p class="text-xs font-black text-primary">{{ footerSummary }}</p>
        </div>
        <div class="mt-2 max-h-56 space-y-2 overflow-y-auto">
          <div
            v-for="line in lines"
            :key="line.key"
            class="flex items-start justify-between gap-2 rounded-lg bg-surface px-2.5 py-2 text-xs"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate font-bold text-primary">{{ line.name }}</p>
              <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ line.code }}</p>
              <p v-if="line.extra" class="mt-0.5 text-[10px] font-semibold" :class="line.extraClass">{{ line.extra }}</p>
            </div>
            <span class="shrink-0 font-mono text-xs font-black tabular-nums" :class="line.valueClass">{{ line.value }}</span>
          </div>
        </div>
      </div>

      <template v-if="opsMode === 'out'">
        <div>
          <label for="inventory-out-reason" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.reasonOut }}
          </label>
          <input
            id="inventory-out-reason"
            :value="reason"
            type="text"
            maxlength="120"
            :placeholder="$tv('Ej: Consumo interno')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            data-testid="inventory-out-reason"
            @input="emit('update:reason', $event.target.value)"
          />
        </div>
        <div>
          <label for="inventory-out-reference" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.reference }}
          </label>
          <input
            id="inventory-out-reference"
            :value="reference"
            type="text"
            maxlength="80"
            :placeholder="$tv('Opcional')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            @input="emit('update:reference', $event.target.value)"
          />
        </div>
        <p class="text-[10px] leading-relaxed text-muted">{{ labels.outHint }}</p>
      </template>

      <template v-if="opsMode === 'count'">
        <div>
          <label for="inventory-count-reason" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ hasAuditDiff ? labels.reasonRequired : labels.reasonOptional }}
          </label>
          <input
            id="inventory-count-reason"
            :value="reason"
            type="text"
            maxlength="120"
            :placeholder="$tv('Ej: Mercancía dañada, error de conteo')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            data-testid="inventory-count-reason"
            @input="emit('update:reason', $event.target.value)"
          />
        </div>
        <div>
          <label for="inventory-count-note" class="text-[10px] font-bold uppercase tracking-wider text-muted">
            {{ labels.note }}
          </label>
          <input
            id="inventory-count-note"
            :value="note"
            type="text"
            maxlength="160"
            :placeholder="$tv('Opcional')"
            class="mt-1.5 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none placeholder:text-muted/70 focus:border-accent focus:ring-2 focus:ring-accent/20"
            @input="emit('update:note', $event.target.value)"
          />
        </div>
      </template>

      <p v-if="opsMode === 'in'" class="text-[10px] leading-relaxed text-muted">{{ labels.inHint }}</p>

      <p
        v-if="error"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-danger"
        data-testid="inventory-review-error"
      >
        {{ error }}
      </p>
      <p
        v-if="!online"
        class="rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        {{ labels.offlineSubmitNote }}
      </p>
    </div>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="submitting" @click="emit('close')">
          {{ labels.cancel }}
        </MobileButton>
        <MobileButton block :disabled="submitting || !online" @click="emit('submit')">
          <Loader2 v-if="submitting" :size="16" class="animate-spin" />
          {{ submitting ? labels.saving : labels.confirm }}
        </MobileButton>
      </div>
    </template>
  </MobileBottomSheet>
</template>

<script setup>
import { Loader2 } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";

defineProps({
  open: { type: Boolean, default: false },
  opsMode: { type: String, required: true },
  title: { type: String, required: true },
  footerSummary: { type: String, required: true },
  lines: { type: Array, default: () => [] },
  hasAuditDiff: { type: Boolean, default: false },
  reason: { type: String, default: "" },
  reference: { type: String, default: "" },
  note: { type: String, default: "" },
  error: { type: String, default: "" },
  submitting: { type: Boolean, default: false },
  online: { type: Boolean, default: true },
  labels: { type: Object, required: true },
});

const emit = defineEmits(["close", "submit", "update:reason", "update:reference", "update:note"]);
</script>
