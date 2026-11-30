<!-- 手工改价审批：整单一次管理员确认，展示目录价与提交价差额 -->
<script setup>
import { nextTick, ref, watch } from "vue";
import { ShieldCheck } from "lucide-vue-next";

import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  error: { type: String, default: "" },
});

const emit = defineEmits(["cancel", "confirm"]);
const password = ref("");
const inputRef = ref(null);

const reset = () => {
  password.value = "";
};

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) return;
    reset();
    await nextTick();
    inputRef.value?.focus();
  },
);

const submit = () => {
  if (props.loading || !password.value.trim()) return;
  emit("confirm", {
    pin: password.value,
    reason: "",
  });
};

</script>

<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Autorizar cambio de precio')"
    size="md"
    :closable="!loading"
    @close="$emit('cancel')"
  >
    <div class="space-y-4 px-6 py-5">
      <div class="flex items-start gap-3">
        <span class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-warning/10 text-warning">
          <ShieldCheck :size="18" />
        </span>
        <p class="text-sm font-semibold leading-relaxed text-primary">
          {{ $tv("Ingrese la contraseña de un administrador o gerente.") }}
        </p>
      </div>

      <div class="space-y-2">
        <label class="block text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Contraseña de administrador") }}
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

      <p v-if="error" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">
        {{ error }}
      </p>
    </div>

    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" :disabled="loading" @click="$emit('cancel')">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          write-action
          :loading="loading"
          :disabled="!password.trim()"
          @click="submit"
        >
          {{ $tv("Autorizar") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>
