<script setup>
import { nextTick, ref, watch } from "vue";
import BaseModal from "./BaseModal.vue";
import AppButton from "./AppButton.vue";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  label: { type: String, default: "" },
  placeholder: { type: String, default: "" },
  confirmText: { type: String, default: "Confirmar" },
  requireValue: { type: Boolean, default: true },
});
const emit = defineEmits(["cancel", "confirm"]);
const value = ref("");
const inputEl = ref(null);

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    value.value = "";
    nextTick(() => inputEl.value?.focus());
  },
);

function submit() {
  const text = value.value.trim();
  if (props.requireValue && !text) return;
  emit("confirm", text);
}
</script>

<template>
  <BaseModal :visible="visible" :title="$tv(title)" size="sm" @close="$emit('cancel')">
    <div class="space-y-3 px-6 py-4">
      <label v-if="label" class="block text-xs font-semibold text-secondary">{{ $tv(label) }}</label>
      <textarea
        ref="inputEl"
        v-model="value"
        rows="3"
        class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-primary outline-none focus:border-accent"
        :placeholder="$tv(placeholder)"
        @keydown.ctrl.enter="submit"
        @keydown.meta.enter="submit"
      ></textarea>
    </div>
    <template #footer>
      <div class="flex w-full justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="$emit('cancel')">{{ $tv("Cancelar") }}</AppButton>
        <AppButton variant="primary" size="md" :disabled="requireValue && !value.trim()" @click="submit">{{ $tv(confirmText) }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>
