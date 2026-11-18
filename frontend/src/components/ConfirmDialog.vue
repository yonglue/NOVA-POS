<!-- src/components/ConfirmDialog.vue -->
<script setup>
import { AlertTriangle } from "lucide-vue-next";

import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";

defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "Confirm" },
  message: { type: String, default: "Are you sure?" },
  icon: { type: String, default: "" },
  cancelText: { type: String, default: "Cancel" },
  confirmText: { type: String, default: "Confirm" },
  // 保留原 API 以兼容旧调用，但在 BaseModal 中由统一 token 驱动，故忽略
  overlayClass: { type: String, default: "" },
  isDanger: { type: Boolean, default: true },
});
defineEmits(["cancel", "confirm"]);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="title"
    size="sm"
    :closable="false"
    :overlay-class="overlayClass"
    @close="$emit('cancel')"
  >
    <div class="px-6 py-8 flex flex-col items-center text-center gap-4">
      <span v-if="icon" class="text-4xl">{{ icon }}</span>
      <p
        class="text-primary font-medium text-sm leading-relaxed whitespace-pre-wrap"
      >
        {{ message }}
      </p>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3 w-full">
        <AppButton variant="secondary" size="md" @click="$emit('cancel')">{{ cancelText }}</AppButton>
        <AppButton :variant="isDanger ? 'danger' : 'primary'" size="md" @click="$emit('confirm')">{{ confirmText }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
