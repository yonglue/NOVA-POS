<!-- src/components/clients/ClientFormModal.vue -->
<!-- 新建 / 编辑客户：只放表单，提交由父组件统一处理。 -->
<template>
  <BaseModal
    :visible="visible"
    :z-index="300"
    :title="mode === 'create' ? $tv('Nuevo cliente') : $tv('Editar Cliente')"
    size="2xl"
    body-class="p-0"
    panel-class="max-h-[96vh]"
    @close="requestClose"
  >
    <div class="grid grid-cols-1 items-start gap-3 p-3 sm:p-4 xl:grid-cols-2" @input="dirty = true" @change="dirty = true">
      <!-- Identificación -->
      <section class="rounded-xl border border-line bg-surface-raised p-4">
        <div class="mb-3 flex items-center gap-2.5">
          <User :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Identificación') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>
        <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
          <div class="sm:col-span-2">
            <BaseInput
              v-model="form.name"
              :data-autofocus="mode === 'create' ? 'true' : undefined"
              :label="t.clients.colName + ' *'"
              :placeholder="$tv('Ej: María Pérez')"
            />
          </div>
          <BaseInput v-model="form.client_code" :label="$tv('Código Cliente')" :placeholder="$tv('Ej: CLI-001')" />
          <BaseSelect
            v-model="form.client_type"
            data-testid="client-type-select"
            :label="t.clients.colType"
            :options="[
              { label: $tv('Normal'), value: 'Normal' },
              { label: $tv('Mayor 1'), value: 'Mayor 1' },
              { label: $tv('Mayor 2'), value: 'Mayor 2' },
              { label: $tv('Mayor 3'), value: 'Mayor 3' },
            ]"
          />
          <div class="sm:col-span-2">
            <BaseInput v-model="form.store_name" :label="$tv('Tienda')" :placeholder="$tv('Ej: Abastos El Sol')" />
          </div>
        </div>
      </section>

      <!-- Identidad fiscal -->
      <section class="rounded-xl border border-line bg-surface-raised p-4">
        <div class="mb-3 flex items-center gap-2.5">
          <ShieldCheck :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Identidad fiscal') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>
        <div class="grid grid-cols-[7rem_1fr] gap-3">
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
        <div class="mt-2.5 grid grid-cols-1 gap-3 sm:grid-cols-2">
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
        <p class="mt-2.5 text-[11px] leading-relaxed text-muted">
          {{ $tv('La condición fiscal se usa para la retención de IVA y el IGTF. En presupuestos no es obligatoria.') }}
        </p>
        <p v-if="formError" class="mt-2 text-xs font-semibold text-danger">{{ formError }}</p>
      </section>

      <!-- Contacto -->
      <section class="rounded-xl border border-line bg-surface-raised p-4">
        <div class="mb-3 flex items-center gap-2.5">
          <Phone :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Contacto') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>
        <div class="grid grid-cols-1 gap-x-3 gap-y-2.5 sm:grid-cols-2">
          <BaseInput v-model="form.phone" :label="t.clients.colPhone" placeholder="+58 412-0000000" />
          <BaseInput v-model="form.notes" :label="$tv('Notas')" :placeholder="$tv('Opcional')" />
          <div class="sm:col-span-2">
            <BaseInput v-model="form.address" :label="t.clients.colAddress" :placeholder="$tv('Calle / Sector / Ciudad')" />
          </div>
        </div>
      </section>

      <!-- Crédito -->
      <section class="rounded-xl border border-line bg-surface-raised p-4">
        <div class="mb-3 flex items-center gap-2.5">
          <DollarSign :size="15" class="shrink-0 text-muted" />
          <span class="text-[15px] font-extrabold uppercase tracking-wider text-primary">{{ $tv('Crédito') }}</span>
          <span class="h-px flex-1 bg-line"></span>
        </div>
        <div
          class="grid grid-cols-1 gap-x-3 gap-y-2.5"
          :class="clientCreditControlEnabled ? 'sm:grid-cols-3' : 'sm:grid-cols-1'"
        >
          <BaseInput
            v-if="clientCreditControlEnabled"
            v-model.number="form.credit_limit"
            type="number"
            min="0"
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
            v-if="clientCreditControlEnabled"
            v-model.number="form.payment_terms"
            type="number"
            min="0"
            :label="$tv('Plazo (Días)')"
            placeholder="0"
          />
        </div>
      </section>
    </div>

    <template #footer>
      <div class="flex justify-end gap-3">
        <AppButton variant="secondary" size="md" @click="requestClose">
          {{ t.common.cancel }}
        </AppButton>
        <AppButton
          variant="primary"
          size="md"
          write-action
          data-kb-submit
          data-testid="client-save-btn"
          :loading="saving"
          @click="submit"
        >
          {{ mode === 'create' ? $tv('Crear Cliente') : $tv('Guardar cambios') }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { DollarSign, Phone, ShieldCheck, User } from "lucide-vue-next";
import { localize, useI18n } from "../../composables/useI18n";
import { useClientCreditControl } from "../../composables/useClientCreditControl";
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
const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();
onMounted(() => { loadClientCreditControl(); });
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
  credit_limit: 0,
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
