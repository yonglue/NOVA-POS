<!-- 通用报表记录明细：支出、审计等已含完整字段的行 -->
<template>
  <BaseModal
    :visible="visible"
    :title="title"
    size="lg"
    body-class="p-6"
    @close="$emit('close')"
  >
    <div v-if="row" class="space-y-4">
      <dl class="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
        <div
          v-for="col in columns"
          :key="col.key"
          class="min-w-0 border-b border-line/50 pb-2"
        >
          <dt class="text-[10px] font-semibold uppercase tracking-wide text-muted">
            {{ col.label }}
          </dt>
          <dd class="mt-1 break-words text-sm font-semibold text-primary">
            {{ displayValue(col) }}
          </dd>
        </div>
      </dl>
    </div>

    <template #footer>
      <div class="flex justify-end">
        <AppButton variant="secondary" size="md" @click="$emit('close')">
          {{ $tv("Cerrar ventana") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";
import { formatMoney } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  columns: { type: Array, default: () => [] },
  row: { type: Object, default: null },
});
defineEmits(["close"]);

function displayValue(col) {
  const value = props.row?.[col.key];
  if (value === null || value === undefined || value === "") return "—";
  if (col.kind === "money") return formatMoney(value, col.key);
  if (col.kind === "bool") return localize(value ? "Sí" : "No");
  if (col.value_labels && col.value_labels[value]) return col.value_labels[value];
  return String(value);
}
</script>
