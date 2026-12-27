<template>
<!-- 补货详情弹窗 -->
<BaseModal
  :visible="isSuggestionModalVisible"
  :title="currentSuggestion?.name || tExt.suggestionDetailTitle"
  size="xl"
  body-class="p-3 sm:p-4"
  panel-class="max-h-[96vh]"
  @close="visible = false"
>
  <div v-if="currentSuggestion" class="space-y-4">
    <section class="rounded-xl border border-line bg-surface-raised/50 p-4">
      <div class="grid grid-cols-2 gap-x-6 gap-y-3 text-xs">
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ $tv('Código') }}</p>
          <p class="mt-1 font-mono font-bold text-accent">{{ currentSuggestion.code }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ $tv("Marca") }}</p>
          <p class="mt-1 font-bold text-primary">{{ currentSuggestion.brand || "GENERAL" }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ $tv("Categoría") }}</p>
          <p class="mt-1 text-secondary">{{ currentSuggestion.category || "—" }}</p>
        </div>
        <div>
          <p class="font-bold uppercase tracking-wider text-muted">{{ tExt.colStock }}</p>
          <p class="mt-1 font-mono tabular-nums font-black" :class="currentSuggestion.current_stock <= 5 ? 'text-danger' : 'text-warning'">
            {{ formatQty(currentSuggestion.current_stock) }}
          </p>
        </div>
      </div>
    </section>

    <section class="rounded-xl border border-line bg-surface p-4">
      <h4 class="mb-3 text-xs font-bold uppercase tracking-wider text-muted">{{ tExt.suggestionTitle }}</h4>
      <div class="space-y-3">
        <div class="flex items-center justify-between text-sm">
          <span class="text-secondary">{{ tExt.colSuggestQty }}</span>
          <span class="font-mono font-black text-success">+ {{ currentSuggestion.suggested_qty }}</span>
        </div>
        <div v-if="canViewCost" class="flex items-center justify-between text-sm">
          <span class="text-secondary">{{ tExt.colLastPrice }}</span>
          <span class="font-mono tabular-nums font-bold text-primary">{{ formatMoney(currentSuggestion.cost_price ?? currentSuggestion.unit_price) }}</span>
        </div>
        <div v-if="canViewCost" class="flex items-center justify-between border-t border-line pt-3 text-sm">
          <span class="font-bold text-secondary">{{ tExt.colEstCost }}</span>
          <span class="font-mono tabular-nums font-black text-accent">{{ formatMoney(currentSuggestion.estimated_cost) }}</span>
        </div>
      </div>
    </section>

    <p class="text-[11px] leading-5 text-muted">{{ tExt.suggestionSubtitle }}</p>
  </div>
  <template #footer>
    <div class="flex w-full items-center justify-end gap-3">
      <AppButton variant="secondary" size="md" @click="visible = false">{{ $tv('Cerrar') }}</AppButton>
      <AppButton variant="primary" size="md" :icon="Plus" write-action @click="$emit('add-to-cart')">
        {{ tExt.addToPo }}
      </AppButton>
    </div>
  </template>
</BaseModal>
</template>

<script setup>
import { Plus } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";

const visible = defineModel("visible", { type: Boolean, default: false });

defineProps({
  currentSuggestion: { type: Object, default: null },
  tExt: { type: Object, required: true },
  canViewCost: { type: Boolean, default: false },
  formatQty: { type: Function, required: true },
  formatMoney: { type: Function, required: true },
});

defineEmits(["add-to-cart"]);
</script>
