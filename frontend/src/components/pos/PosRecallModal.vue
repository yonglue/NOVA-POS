<!-- src/components/pos/PosRecallModal.vue -->
<script setup>
import { computed, ref, watch } from "vue";
import { PackageX, Search } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import AppEmptyState from "../ui/AppEmptyState.vue";
import BaseModal from "../ui/BaseModal.vue";
import { filterBySmartSearch } from "../../utils/searchUtils";
import { formatMoney } from "../../utils/money";

const props = defineProps({
  visible: { type: Boolean, default: false },
  heldOrders: { type: Array, default: () => [] },
  t: { type: Object, required: true },
  tExt: { type: Object, required: true },
});
defineEmits(["update:visible", "recall", "delete"]);

const searchQuery = ref("");

const filteredOrders = computed(() => {
  if (!searchQuery.value.trim()) return props.heldOrders || [];
  return filterBySmartSearch(
    props.heldOrders,
    searchQuery.value,
    ["hold_no", "client_name", "total_amount"],
    200,
  );
});

watch(
  () => props.visible,
  (visible) => {
    if (visible) searchQuery.value = "";
  },
);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="tExt.recallTitle + ' (' + heldOrders.length + ')'"
    size="standard"
    body-class="p-0"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="flex min-h-[280px] flex-col">
      <div class="shrink-0 border-b border-line px-6 py-4">
        <div class="relative">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="tExt.recallSearch"
            class="w-full rounded-xl border border-line bg-surface py-2.5 pl-10 pr-3 text-xs font-bold text-primary outline-none transition-colors placeholder:text-muted focus:border-accent"
          />
        </div>
      </div>

      <div class="max-h-[52vh] flex-1 space-y-3 overflow-y-auto p-6 custom-scrollbar">
        <div
          v-for="order in filteredOrders"
          :key="order.id"
          class="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised p-4 shadow-sm transition-all hover:bg-surface-muted"
        >
          <div class="min-w-0 space-y-1">
            <div class="flex items-center gap-2 text-sm font-bold text-primary">
              <span class="font-mono font-black text-accent">{{ order.hold_no }}</span>
              <span class="truncate text-secondary">
                {{ order.client_name === 'Cliente General' ? $tv('Consumidor final') : (order.client_name || $tv('Consumidor final')) }}
              </span>
            </div>
            <div class="font-mono text-xs text-muted">
              {{ tExt.recallTime }} {{ order.timestamp }}
            </div>
          </div>
          <div class="flex shrink-0 items-center gap-3">
            <span class="font-mono text-base font-black text-primary">
              ${{ formatMoney(order.total_amount, { withSymbol: false }) }}
            </span>
            <AppButton variant="primary" size="sm" @click="$emit('recall', order)">
              {{ tExt.recallBtn }}
            </AppButton>
            <AppButton variant="danger-soft" size="sm" @click="$emit('delete', order.id)">
              {{ tExt.recallVoid }}
            </AppButton>
          </div>
        </div>

        <AppEmptyState
          v-if="filteredOrders.length === 0"
          :icon="heldOrders.length === 0 ? PackageX : Search"
          :title="heldOrders.length === 0 ? tExt.recallEmpty : tExt.recallNoMatch"
        />
      </div>
    </div>

    <template #footer-meta>
      <span class="font-mono text-xs font-bold text-secondary">
        {{ tExt.recallFound }}:
        <strong class="text-primary">{{ filteredOrders.length }}</strong>
        <span v-if="searchQuery.trim()" class="text-muted"> / {{ heldOrders.length }}</span>
      </span>
    </template>

    <template #footer>
      <AppButton variant="secondary" size="lg" @click="$emit('update:visible', false)">
        {{ $tv('Cerrar') }}
      </AppButton>
    </template>
  </BaseModal>
</template>
