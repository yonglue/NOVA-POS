<!-- 授权弹窗：低于成本价 / 高风险操作时使用，可复用现有登录密码体系 -->
<script setup>
import { nextTick, ref, watch } from "vue";
import { ShieldCheck } from "lucide-vue-next";

import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "Autorización requerida" },
  message: { type: String, default: "" },
  requirePassword: { type: Boolean, default: true },
  confirmText: { type: String, default: "Autorizar" },
  cancelText: { type: String, default: "Cancelar" },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
  size: { type: String, default: "sm" },
  confirmDisabled: { type: Boolean, default: false },
});

const emit = defineEmits(["cancel", "confirm"]);
const password = ref("");
const inputRef = ref(null);

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return;
    password.value = "";
    await nextTick();
    inputRef.value?.focus();
  },
);

function submit() {
  if (props.loading) return;
  if (props.requirePassword && !password.value.trim()) return;
  emit("confirm", props.requirePassword ? password.value : null);
}
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="title"
    :size="size"
    :closable="!loading"
    @close="$emit('cancel')"
  >
    <div class="px-6 py-6 space-y-4">
      <div class="flex items-start gap-3">
        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-warning/10 text-warning">
          <ShieldCheck :size="18" />
        </span>
        <p class="text-primary text-sm font-medium leading-relaxed whitespace-pre-wrap">
          {{ message }}
        </p>
      </div>

      <div v-if="requirePassword" class="space-y-2">
        <label class="block text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Contraseña de gerente / administrador") }}
        </label>
        <input
          ref="inputRef"
          v-model="password"
          type="password"
          autocomplete="off"
          class="w-full rounded-xl border border-line bg-surface-raised px-4 py-2.5 text-sm font-semibold text-primary outline-none transition-colors focus:border-accent"
          :placeholder="$tv('Ingrese la contraseña')"
          @keydown.enter.prevent="submit"
        />
      </div>

      <slot />

      <p v-if="error" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">
        {{ error }}
      </p>
    </div>

    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="loading" @click="$emit('cancel')">
          {{ cancelText }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          write-action
          :loading="loading"
          :disabled="confirmDisabled || (requirePassword && !password.trim())"
          @click="submit"
        >
          {{ confirmText }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
