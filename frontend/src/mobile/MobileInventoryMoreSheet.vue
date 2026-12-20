<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.title"
    body-class="px-4 py-4"
    @close="$emit('close')"
  >
    <div v-if="groups.length > 0" class="space-y-4" data-testid="inventory-more-sheet">
      <section v-for="group in groups" :key="group.key" class="space-y-2">
        <h3 class="px-1 text-[11px] font-black uppercase tracking-wider text-muted">
          {{ group.title }}
        </h3>
        <div class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
          <button
            v-for="(item, index) in group.items"
            :key="item.key"
            type="button"
            class="flex min-h-14 w-full items-center gap-3 px-3 py-2.5 text-left transition-colors active:bg-surface-muted"
            :class="index > 0 ? 'border-t border-line/70' : ''"
            :data-testid="`inventory-more-${item.key}`"
            @click="$emit('select', item.key)"
          >
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
              <component :is="item.icon" :size="17" />
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-bold text-primary">{{ item.label }}</span>
              <span class="mt-0.5 block text-[11px] leading-snug text-muted">{{ item.description }}</span>
            </span>
            <ChevronRight :size="16" class="shrink-0 text-muted" />
          </button>
        </div>
      </section>
    </div>
    <MobileEmpty v-else :text="$tv('No hay herramientas disponibles.')" />
  </MobileBottomSheet>
</template>

<script setup>
import { ChevronRight } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import { localizeReactive } from "../composables/useI18n";

defineProps({
  open: { type: Boolean, default: false },
  // [{ key, title, items: [{ key, label, description, icon }] }]
  groups: { type: Array, default: () => [] },
});
defineEmits(["close", "select"]);

const labels = localizeReactive({
  title: "Herramientas de inventario",
});
</script>