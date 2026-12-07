<!-- src/components/clients/ClientFormModal.vue -->
<!-- 新建 / 编辑客户：只放表单，提交由父组件统一处理。 -->
<template>
  <BaseModal
    :visible="visible"
    :title="mode === 'create' ? $tv('Nuevo cliente') : $tv('Editar Cliente')"
    size="xl"
    body-class="p-0"
    @close="requestClose"
  >
    <div class="space-y-7 p-6 sm:p-8" @input="dirty = true">
      <section class="space-y-4">
        <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
          <User :size="16" class="text-accent" />
          {{ $tv('Identificación') }}
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <BaseInput v-model="form.name" :label="t.clients.colName + ' *'" :placeholder="$tv('Ej: María Pérez')" />
          <BaseInput v-model="form.client_code" :label="$tv('Código Cliente')" :placeholder="$tv('Ej: CLI-001')" />
          <BaseInput v-model="form.store_name" :label="$tv('Tienda')" :placeholder="$tv('Ej: Abastos El Sol')" />
          <BaseInput v-model="form.rif_or_cedula" :label="t.clients.colRif" placeholder="J-12345678-9" />
        </div>
      </section>

      <section class="space-y-4 border-t border-line/60 pt-6">
        <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
          <Phone :size="16" class="text-accent" />
          {{ $tv('Contacto') }}
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <BaseInput v-model="form.phone" :label="t.clients.colPhone" placeholder="+58 412-0000000" />
          <div class="sm:col-span-2">
            <BaseInput v-model="form.address" :label="t.clients.colAddress" :placeholder="$tv('Calle / Sector / Ciudad')" />
          </div>
          <div class="sm:col-span-2">
            <BaseInput v-model="form.notes" :label="$tv('Notas')" :placeholder="$tv('Opcional')" />
          </div>
        </div>
      </section>

      <section class="space-y-4 border-t border-line/60 pt-6">
        <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
          <DollarSign :size="16" class="text-accent" />
          {{ $tv('Crédito') }}
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <BaseInput
            v-model.number="form.credit_limit"
            type="number"
            :label="$tv('Límite de Crédito ($)')"
            placeholder="0.00"
          />
          <BaseInput
            v-model.number="form.discount_percent"
            type="number"
            min="0"
            max="100"
            step="0.01"
            :label="$tv('Descuento Cliente (%)')"
            placeholder="0.00"
          />
          <BaseInput
            v-model.number="form.payment_terms"
            type="number"
            :label="$tv('Plazo (Días)')"
            placeholder="30"
          />
          <BaseSelect
            v-model="form.client_type"
            :label="t.clients.colType"
            :options="[
              { label: $tv('Normal'), value: 'Normal' },
              { label: $tv('Mayor 1'), value: 'Mayor 1' },
              { label: $tv('Mayor 2'), value: 'Mayor 2' },
              { label: $tv('Mayor 3'), value: 'Mayor 3' },
            ]"
          />
        </div>
      </section>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="requestClose">
          {{ t.common.cancel }}
        </AppButton>
        <AppButton variant="primary" size="md" write-action :loading="saving" @click="submit">
          {{ mode === 'create' ? $tv('Crear Cliente') : $tv('Guardar cambios') }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref, watch } from "vue";
import { User, Phone, DollarSign } from "lucide-vue-next";
import { useI18n } from "../../composables/useI18n";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";

const props = defineProps({
  visible: Boolean,
  mode: { type: String, default: "create" },
  initial: { type: Object, default: () => ({}) },
  saving: Boolean,
});
const emit = defineEmits(["close", "request-close", "save"]);

const { t } = useI18n();
const dirty = ref(false);

const blank = () => ({
  name: "",
  client_code: "",
  store_name: "",
  client_type: "Normal",
  phone: "",
  address: "",
  rif_or_cedula: "",
  notes: "",
  credit_limit: 500,
  discount_percent: 0,
  payment_terms: 30,
  is_special_taxpayer: false,
});

const form = ref(blank());

watch(
  () => props.visible,
  (open) => {
    if (open) {
      form.value = { ...blank(), ...(props.initial || {}) };
      dirty.value = false;
    }
  },
  { immediate: true },
);

const requestClose = () => emit("request-close", dirty.value);

const submit = () => {
  emit("save", { ...form.value });
  dirty.value = false;
};
</script>
