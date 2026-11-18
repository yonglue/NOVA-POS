<!-- src/components/pos/PosRecallModal.vue -->
<script setup>
import { PackageX } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";

defineProps({
  visible: { type: Boolean, default: false },
  heldOrders: { type: Array, default: () => [] },
  t: { type: Object, required: true },
  tExt: { type: Object, required: true },
});
defineEmits(["update:visible", "recall", "delete"]);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="tExt.recallTitle + ' (' + heldOrders.length + ')'"
    size="lg"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="p-5 space-y-3 flex flex-col min-h-[400px]">
      <div
        v-for="order in heldOrders"
        :key="order.id"
        class="p-4 rounded-xl border border-line bg-surface-raised hover:bg-surface-muted transition-all flex items-center justify-between shadow-sm"
      >
        <div class="space-y-1">
          <div class="font-bold text-sm text-primary flex items-center gap-2">
            <span class="font-mono text-accent dark:text-accent font-black">{{
              order.hold_no
            }}</span>
            <span class="text-secondary">{{
              order.client_name || $tv('Cliente General')
            }}</span>
          </div>
          <div class="text-xs text-muted font-mono">
            {{ tExt.recallTime }} {{ order.timestamp }}
          </div>
        </div>
        <div class="flex items-center gap-4">
          <span class="text-base font-mono font-black text-primary"
            >${{ (order.total_amount || 0).toFixed(2) }}</span
          >
          <AppButton variant="primary" size="sm" @click="$emit('recall', order)">{{ tExt.recallBtn }}</AppButton>
          <AppButton
            variant="ghost"
            size="sm"
            class="text-danger hover:bg-danger/10"
            @click="$emit('delete', order.id)"
          >{{ tExt.recallVoid }}</AppButton>
        </div>
      </div>

      <div
        v-if="heldOrders.length === 0"
        class="flex-1 flex flex-col items-center justify-center py-20 text-muted text-xs font-bold"
      >
        <PackageX :size="40" class="mb-2 text-white/70" />
        <span>{{ tExt.recallEmpty }}</span>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between w-full">
        <span class="text-xs text-secondary font-mono font-bold">
          {{ tExt.recallFound }}:
          <strong class="text-primary">{{ heldOrders.length }}</strong>
        </span>
        <AppButton variant="secondary" size="md" @click="$emit('update:visible', false)">{{ t.common.cancel }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
