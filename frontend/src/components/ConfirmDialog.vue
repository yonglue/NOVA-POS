<!-- src/components/ConfirmDialog.vue -->
<script setup>
import { onBeforeUnmount, onMounted } from "vue";
import { AlertTriangle } from "lucide-vue-next";

import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "Confirm" },
  message: { type: String, default: "¿Está seguro?" },
  icon: { type: String, default: "" },
  cancelText: { type: String, default: "Cancel" },
  confirmText: { type: String, default: "Confirm" },
  // 保留原 API 以兼容旧调用，但在 BaseModal 中由统一 token 驱动，故忽略
  overlayClass: { type: String, default: "" },
  isDanger: { type: Boolean, default: true },
  // 仅删除/恢复/作废等写操作传 true；退出 POS、普通确认不要传。
  writeAction: { type: Boolean, default: false },
});
const emit = defineEmits(["cancel", "confirm"]);

// 所有确认框统一支持回车确认；捕获阶段先于 POS 全局快捷键，避免被弹窗守卫吞掉。
const handleConfirmKeydown = (event) => {
  if (!props.visible) return;
  if (event.key !== "Enter" || event.repeat) return;
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  event.stopPropagation();
  emit("confirm");
};
onMounted(() => document.addEventListener("keydown", handleConfirmKeydown, true));
onBeforeUnmount(() =>
  document.removeEventListener("keydown", handleConfirmKeydown, true),
);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv(title)"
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
        {{ $tv(message) }}
      </p>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3 w-full">
        <AppButton variant="secondary" size="md" @click="$emit('cancel')">{{ $tv(cancelText) }}</AppButton>
        <AppButton :variant="isDanger ? 'danger' : 'primary'" size="md" :write-action="writeAction" @click="$emit('confirm')">{{ $tv(confirmText) }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
