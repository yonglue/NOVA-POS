<template>
  <BaseModal
    :visible="Boolean(review)"
    :title="$tv('Revisar importación')"
    size="md"
    :z-index="230"
    @update:visible="(v) => { if (!v) $emit('cancel'); }"
  >
    <div v-if="review" class="space-y-4" data-testid="print-import-review">
      <div class="min-w-0">
        <p class="truncate text-sm font-bold text-primary" data-testid="print-import-review-title">{{ review.title }}</p>
        <p v-if="review.fileName" class="mt-0.5 truncate text-[11px] text-muted">{{ review.fileName }}</p>
        <p class="mt-1.5 text-xs leading-relaxed text-muted">{{ $tv(review.subtitleKey) }}</p>
      </div>
      <div class="grid gap-2 sm:grid-cols-2">
        <div v-for="stat in review.stats" :key="stat.key" class="rounded-xl border border-line bg-surface-raised px-3 py-2" data-testid="print-import-review-stat">
          <p class="text-[10px] font-bold text-muted">{{ $tv(stat.key) }}</p>
          <p class="mt-0.5 text-lg font-black text-primary">{{ stat.value }}</p>
        </div>
      </div>
      <div v-if="review.fixes?.length" class="rounded-xl border border-warning/25 bg-warning/5 p-3" data-testid="print-import-review-fixes">
        <p class="flex items-center gap-1.5 text-[11px] font-bold text-warning"><AlertTriangle class="h-3.5 w-3.5 shrink-0" />{{ $tv("Correcciones automáticas") }}</p>
        <ul class="mt-1.5 space-y-1">
          <li v-for="(fix, idx) in review.fixes" :key="`${fix.key}-${idx}`" class="flex items-start justify-between gap-3 text-[11px] leading-relaxed text-muted">
            <span>{{ $tv(fix.key) }}</span>
            <span v-if="fix.count" class="shrink-0 rounded-full bg-warning/15 px-1.5 py-0.5 text-[10px] font-bold text-warning">{{ fix.count }}</span>
          </li>
        </ul>
      </div>
      <div v-if="review.warnings?.length" class="rounded-xl border border-line bg-surface-raised p-3" data-testid="print-import-review-warnings">
        <p class="text-[11px] font-bold text-muted">{{ $tv("Avisos") }}</p>
        <ul class="mt-1.5 space-y-1">
          <li v-for="(warning, idx) in review.warnings" :key="`${warning.key}-${idx}`" class="flex items-start justify-between gap-3 text-[11px] leading-relaxed text-muted">
            <span>{{ $tv(warning.key) }}</span>
            <span v-if="warning.count" class="shrink-0 rounded-full bg-surface px-1.5 py-0.5 text-[10px] font-bold text-muted">{{ warning.count }}</span>
          </li>
        </ul>
      </div>
      <div v-if="review.items?.length" class="rounded-xl border border-line bg-surface-raised p-3" data-testid="print-import-review-items">
        <p class="text-[11px] font-bold text-muted">{{ $tv("Detalle por formato") }}</p>
        <ul class="mt-1.5 max-h-52 space-y-1 overflow-auto">
          <li
            v-for="(item, idx) in review.items"
            :key="`${item.doc_type}-${item.paper}-${item.renderer}-${item.status}-${idx}`"
            class="flex items-center justify-between gap-2 text-[11px] leading-relaxed"
            data-testid="print-import-review-item"
          >
            <span class="min-w-0 truncate text-primary" :title="itemLabel(item)">{{ itemLabel(item) }}</span>
            <span class="shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-bold" :class="actionClass(item.action)">{{ actionLabel(item.action) }}</span>
          </li>
        </ul>
      </div>
      <div class="flex justify-end gap-2 pt-1">
        <AppButton variant="secondary" size="sm" :disabled="busy" data-testid="print-import-review-cancel" @click="$emit('cancel')">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="sm" :loading="busy" :disabled="busy" data-testid="print-import-review-confirm" @click="$emit('confirm')">{{ review.kind === "template" ? $tv("Aplicar al borrador") : $tv("Importar") }}</AppButton>
      </div>
    </div>
  </BaseModal>
</template>

<script setup>
import { AlertTriangle } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";

defineProps({
  review: { type: Object, default: null },
  busy: { type: Boolean, default: false },
  itemLabel: { type: Function, required: true },
  actionLabel: { type: Function, required: true },
  actionClass: { type: Function, required: true },
});

defineEmits(["cancel", "confirm"]);
</script>
