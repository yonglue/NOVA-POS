<!-- 通用「交叉参考」输入：一个商品可对应多个外部编码（Código 号、供应商号、旧编码等），不绑定任何行业 -->
<script setup>
import { ref, watch } from "vue";
import { X, Plus } from "lucide-vue-next";
import BaseLabel from "../ui/BaseLabel.vue";

const props = defineProps({
  modelValue: { type: String, default: "" },
  label: { type: String, default: "Referencias cruzadas" },
  hint: { type: String, default: "" },
  placeholder: { type: String, default: "Escriba un código y presione Enter" },
});
const emit = defineEmits(["update:modelValue"]);

const split = (raw) =>
  String(raw || "")
    .split(/[,;\n]/)
    .map((v) => v.trim())
    .filter(Boolean);

const chips = ref(split(props.modelValue));
const draft = ref("");

watch(
  () => props.modelValue,
  (val) => {
    const next = split(val);
    if (next.join("|") !== chips.value.join("|")) chips.value = next;
  },
);

const commit = () => {
  const incoming = split(draft.value);
  if (incoming.length) {
    for (const code of incoming) {
      if (!chips.value.includes(code)) chips.value.push(code);
    }
  }
  draft.value = "";
  emit("update:modelValue", chips.value.join(", "));
};

const remove = (idx) => {
  chips.value.splice(idx, 1);
  emit("update:modelValue", chips.value.join(", "));
};

const onBackspace = (e) => {
  if (!draft.value && chips.value.length) {
    e.preventDefault();
    remove(chips.value.length - 1);
  }
};
</script>

<template>
  <div>
    <BaseLabel>{{ label }}</BaseLabel>
    <div
      class="flex flex-wrap items-center gap-1.5 min-h-[34px] px-2 py-1.5 rounded-md border border-line bg-surface focus-within:border-accent transition-colors"
    >
      <span
        v-for="(code, idx) in chips"
        :key="code + idx"
        class="inline-flex items-center gap-1 max-w-full bg-accent/10 text-accent text-[11px] font-bold px-1.5 py-0.5 rounded-sm"
      >
        <span class="truncate font-mono">{{ code }}</span>
        <button
          type="button"
          class="shrink-0 opacity-70 hover:opacity-100"
          :aria-label="'Quitar ' + code"
          @click="remove(idx)"
        >
          <X :size="11" />
        </button>
      </span>
      <input
        v-model="draft"
        data-testid="part-input-refs"
        type="text"
        :placeholder="chips.length ? '' : placeholder"
        class="flex-1 min-w-[140px] bg-transparent border-0 outline-none text-sm text-primary placeholder:text-muted/60 py-0.5"
        style="border: 0; background: transparent; box-shadow: none; min-height: 0; padding: 0"
        @keydown.enter.prevent="commit"
        @keydown.,.prevent="commit"
        @keydown.esc="draft = ''"
        @keydown.backspace="onBackspace"
        @blur="commit"
      />
      <button
        v-if="draft.trim()"
        type="button"
        class="shrink-0 inline-flex items-center gap-1 text-[11px] font-bold text-accent px-1.5 py-0.5 rounded-sm hover:bg-accent/10"
        @mousedown.prevent
        @click="commit"
      >
        <Plus :size="11" /> {{ $tv("Añadir") }}
      </button>
    </div>
    <p v-if="hint" class="text-[11px] text-muted mt-1">{{ hint }}</p>
  </div>
</template>
