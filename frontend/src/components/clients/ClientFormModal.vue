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
    <div class="space-y-7 p-6 sm:p-8" @input="dirty = true" @change="dirty = true">
      <section class="space-y-4">
        <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
          <User :size="16" class="text-accent" />
          {{ $tv('Identificación') }}
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <BaseInput v-model="form.name" :label="t.clients.colName + ' *'" :placeholder="$tv('Ej: María Pérez')" />
          <BaseInput v-model="form.client_code" :label="$tv('Código Cliente')" :placeholder="$tv('Ej: CLI-001')" />
          <div class="sm:col-span-2">
            <BaseInput v-model="form.store_name" :label="$tv('Tienda')" :placeholder="$tv('Ej: Abastos El Sol')" />
          </div>
        </div>
      </section>

      <section class="space-y-4 border-t border-line/60 pt-6">
        <div class="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted">
          <ShieldCheck :size="16" class="text-accent" />
          {{ $tv('Identidad fiscal') }}
        </div>
        <div class="grid gap-4 sm:grid-cols-[7rem_1fr]">
          <BaseSelect
            v-model="form.rif_type"
            :label="$tv('Tipo de RIF')"
            :options="rifTypeOptions"
          />
          <BaseInput
            v-model="form.rif_number"
            :label="t.clients.colRif"
            placeholder="12345678-9"
          />
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <BaseSelect
            v-model="form.tax_agent_type"
            :label="$tv('Condición fiscal')"
            :options="taxAgentOptions"
          />
          <BaseInput
            v-if="form.tax_agent_type === 'SPE'"
            v-model="form.spe_valid_until"
            type="date"
            :label="$tv('Vigencia SPE')"
          />
        </div>
        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv('La condición fiscal se usa para la retención de IVA y el IGTF. En presupuestos no es obligatoria.') }}
        </p>
        <p v-if="formError" class="text-xs font-semibold text-danger">{{ formError }}</p>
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
import { computed, ref, watch } from "vue";
import { DollarSign, Phone, ShieldCheck, User } from "lucide-vue-next";
import { localize, useI18n } from "../../composables/useI18n";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseSelect from "../ui/BaseSelect.vue";

const props = defineProps({
  visible: Boolean,
  mode: { type: String, default: "create" },
  initial: { type: Object, default: () => ({}) },
  saving: Boolean,
  requireTaxIdentity: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "request-close", "save"]);

const { t } = useI18n();
const dirty = ref(false);
const formError = ref("");

const TAX_AGENT_TYPES = new Set(["NONE", "SPE", "STATE", "PRECIOUS_METALS"]);
const RIF_TYPES = ["V", "E", "J", "G"];

const rifTypeOptions = RIF_TYPES.map((value) => ({ label: value, value }));

const taxAgentOptions = computed(() => [
  { value: "NONE", label: localize("No agente / Consumidor final") },
  { value: "SPE", label: localize("Especial (SPE)") },
  { value: "STATE", label: localize("Ente público") },
  { value: "PRECIOUS_METALS", label: localize("Metales preciosos") },
]);

const blank = () => ({
  name: "",
  client_code: "",
  store_name: "",
  client_type: "Normal",
  phone: "",
  address: "",
  rif_type: "V",
  rif_number: "",
  rif_or_cedula: "",
  notes: "",
  credit_limit: 500,
  discount_percent: 0,
  payment_terms: 30,
  tax_agent_type: "NONE",
  spe_valid_until: "",
  is_special_taxpayer: false,
});

const normalizeTaxAgentType = (value, legacySpecial = false) => {
  const raw = String(value || "").trim().toUpperCase().replace(/ /g, "_");
  if (TAX_AGENT_TYPES.has(raw)) return raw;
  if (raw === "ORDINARY" || raw === "ORDINARIO") return "NONE";
  return legacySpecial ? "SPE" : "NONE";
};

const splitRif = (value, initial = {}) => {
  if (initial.rif_type || initial.rif_number) {
    const initialType = String(initial.rif_type || "").toUpperCase();
    return {
      rif_type: RIF_TYPES.includes(initialType) ? initialType : "V",
      rif_number: String(initial.rif_number || ""),
    };
  }
  const raw = String(value || "").trim().toUpperCase();
  const match = raw.match(/^([VEJG])-?(\d{8,9})(?:-(\d))?$/);
  if (match) {
    return {
      rif_type: match[1],
      rif_number: match[3] ? `${match[2]}-${match[3]}` : match[2],
    };
  }
  return {
    rif_type: "V",
    rif_number: raw.replace(/^[VEJG]?[-\s]*/, "").replace(/[^\d-]/g, ""),
  };
};

const normalizeRifNumber = () => {
  const value = String(form.value.rif_number || "")
    .toUpperCase()
    .replace(/[^\d-]/g, "")
    .replace(/-+/g, "-")
    .replace(/^-/, "")
    .slice(0, 10);
  form.value.rif_number = value;
};

const form = ref(blank());

watch(() => form.value.rif_number, normalizeRifNumber);
watch(
  () => form.value.tax_agent_type,
  (type) => {
    if (type !== "SPE") form.value.spe_valid_until = "";
  },
);

watch(
  () => props.visible,
  (open) => {
    if (open) {
      const initial = props.initial || {};
      const rif = splitRif(initial.rif_or_cedula || initial.rif || "", initial);
      const taxAgentType = normalizeTaxAgentType(
        initial.tax_agent_type,
        Boolean(initial.is_special_taxpayer),
      );
      form.value = {
        ...blank(),
        ...initial,
        ...rif,
        tax_agent_type: taxAgentType,
        spe_valid_until: initial.spe_valid_until || "",
      };
      formError.value = "";
      dirty.value = false;
    }
  },
  { immediate: true },
);

const requestClose = () => emit("request-close", dirty.value);

const submit = () => {
  formError.value = "";
  const rifNumber = String(form.value.rif_number || "").trim();
  const rif = rifNumber ? `${form.value.rif_type}-${rifNumber}` : "";

  if (props.requireTaxIdentity && form.value.tax_agent_type !== "NONE" && !rif) {
    formError.value = localize("Indique el RIF del cliente para facturación fiscal.");
    return;
  }
  if (rifNumber && !/^\d{8,9}(-\d)?$/.test(rifNumber)) {
    formError.value = localize("Formato de RIF inválido: 8-9 dígitos, con guion de verificación opcional.");
    return;
  }

  const { rif_type, rif_number, ...rest } = form.value;
  emit("save", {
    ...rest,
    rif_or_cedula: rif,
    is_special_taxpayer: form.value.tax_agent_type !== "NONE",
    spe_valid_until:
      form.value.tax_agent_type === "SPE" ? form.value.spe_valid_until || null : null,
  });
  dirty.value = false;
};
</script>
