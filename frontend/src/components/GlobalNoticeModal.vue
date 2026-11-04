<!-- src/components/GlobalNoticeModal.vue -->
<script setup>
import BaseModal from "./ui/BaseModal.vue";
import { useI18n } from "../composables/useI18n";

const { t } = useI18n();

defineProps({
  visible: { type: Boolean, default: false },
  message: { type: String, default: "" },
  isError: { type: Boolean, default: false }, // 修复点1：属性名改为 isError，与 App.vue 匹配
});
defineEmits(["close"]);
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="isError ? t.common.operationError : t.common.operationSuccess"
    size="sm"
    :closable="false"
    @close="$emit('close')"
  >
    <div class="px-6 py-10 flex flex-col items-center text-center gap-5">
      <div
        :class="[
          'w-16 h-16 rounded-xl flex items-center justify-center text-3xl',
          isError
            ? 'bg-rose-50 dark:bg-rose-950/30 dark:bg-rose-950/30 /30 text-rose-500 dark:text-rose-400 dark:text-rose-400'
            : 'bg-blue-50 /30 text-blue-500',
        ]"
      >
        <span v-if="isError">×</span>
        <span v-else>✓</span>
      </div>
      <div>
        <h3
          class="font-extrabold text-lg mb-2"
          :class="isError ? 'text-rose-500 dark:text-rose-400 dark:text-rose-400' : 'text-primary'"
        >
          {{
            isError ? t.common.operationErrorTitle : t.common.operationSuccess
          }}
        </h3>
        <p class="text-secondary text-sm leading-relaxed whitespace-pre-wrap">
          {{ message }}
        </p>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-center w-full pb-2">
        <button
          @click="$emit('close')"
          :class="[
            'w-full py-3 rounded-xl text-sm font-bold text-white transition-colors cursor-pointer',
            isError
              ? 'bg-danger hover:bg-red-600'
              : 'bg-accent hover:bg-accent-hover',
          ]"
        >
          {{ t.common.confirm }}
        </button>
      </div>
    </template>
  </BaseModal>
</template>
