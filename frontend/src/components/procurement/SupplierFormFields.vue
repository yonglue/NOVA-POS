<!-- src/components/procurement/SupplierFormFields.vue -->
<!-- 供应商新建/编辑共用字段：详情弹窗与采购单快速新建都复用这一套，避免两处字段和样式漂移。 -->
<script setup>
import { nextTick, onMounted, ref } from "vue";
import { Building2 } from "lucide-vue-next";
import BaseInput from "../ui/BaseInput.vue";
import FormSection from "../ui/FormSection.vue";

const form = defineModel({ type: Object, required: true });
const nameRef = ref(null);

onMounted(async () => {
  await nextTick();
  nameRef.value?.focus();
});
</script>

<template>
  <FormSection :icon="Building2" :title="$tv('Datos del proveedor')">
    <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
      <div class="sm:col-span-2">
        <BaseInput
          ref="nameRef"
          v-model="form.name"
          data-autofocus
          :label="$tv('Nombre') + ' *'"
          :placeholder="$tv('Ej: Distribuidora CA')"
        />
      </div>
      <BaseInput
        v-model="form.rif_or_cedula"
        :label="$tv('RIF / Cédula')"
        placeholder="J-12345678-9"
      />
      <BaseInput
        v-model="form.contact_person"
        :label="$tv('Contacto')"
        :placeholder="$tv('Ej: Juan')"
      />
      <BaseInput
        v-model="form.phone"
        :label="$tv('Teléfono')"
        :placeholder="$tv('Ej: +58 412...')"
      />
      <BaseInput
        v-model="form.address"
        :label="$tv('Dirección')"
        :placeholder="$tv('Opcional')"
      />
      <BaseInput
        v-model.number="form.payment_terms"
        type="number"
        min="0"
        step="1"
        :label="$tv('Días de crédito')"
        placeholder="30"
      />
      <BaseInput
        v-model.number="form.credit_limit"
        type="number"
        min="0"
        step="0.01"
        :label="$tv('Límite de crédito (USD)')"
        placeholder="5000.00"
      />
    </div>
  </FormSection>
</template>
