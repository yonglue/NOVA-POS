<template>
  <MobileBottomSheet :open="open" :title="$tv(title)" body-class="px-4 py-3" @close="$emit('close')">
    <div class="space-y-3">
      <p v-if="hint" class="text-xs text-muted">{{ $tv(hint) }}</p>
      <textarea
        ref="inputEl"
        v-model="value"
        rows="3"
        class="w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-primary outline-none focus:border-accent"
        :placeholder="$tv(placeholder)"
      ></textarea>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block @click="$emit('close')">{{ $tv("Cancelar") }}</MobileButton>
        <MobileButton variant="primary" block :disabled="requireValue && !value.trim()" @click="submit">{{ $tv(confirmText) }}</MobileButton>
      </div>
    </div>
  </MobileBottomSheet>
</template>

<script setup>
import { nextTick, ref, watch } from "vue";
import MobileBottomSheet from "./MobileBottomSheet.vue";
import MobileButton from "./MobileButton.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  hint: { type: String, default: "" },
  placeholder: { type: String, default: "" },
  confirmText: { type: String, default: "Confirmar" },
  requireValue: { type: Boolean, default: true },
});
const emit = defineEmits(["confirm", "close"]);
const value = ref("");
const inputEl = ref(null);
watch(
  () => props.open,
  (open) => {
    if (!open) return;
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
