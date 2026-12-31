<template>
  <MobileDetailSheet
    :open="open"
    :title="sheetTitle"
    body-class="p-4"
    :before-close="guardClose"
    @close="emit('close')"
  >
    <div v-if="loading" class="space-y-3 animate-pulse" data-testid="client-edit-loading">
      <div class="h-40 rounded-2xl border border-line bg-surface"></div>
      <div class="h-40 rounded-2xl border border-line bg-surface"></div>
      <div class="h-28 rounded-2xl border border-line bg-surface"></div>
    </div>

    <div v-else-if="loadError" class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-center" data-testid="client-edit-load-error">
      <p class="break-words text-xs font-semibold leading-relaxed text-danger">{{ loadError }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadProfile">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <form v-else id="mobile-client-edit-form" class="space-y-3" @submit.prevent="submit">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning"
        data-testid="client-edit-offline-note"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span class="min-w-0">{{ offlineNote }}</span>
      </p>

      <!-- Identificación -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="$tv('Identificación')" />
        <div>
          <label for="mobile-client-name" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Cliente") }} *</label>
          <input
            id="mobile-client-name"
            v-model="form.name"
            type="text"
            autocomplete="name"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            :placeholder="$tv('Ej: María Pérez')"
            data-testid="client-edit-name"
          />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label for="mobile-client-code" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Código Cliente") }}</label>
            <input
              id="mobile-client-code"
              v-model="form.client_code"
              type="text"
              autocomplete="off"
              autocapitalize="characters"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
              :placeholder="$tv('Ej: CLI-001')"
            />
          </div>
          <div>
            <label for="mobile-client-type" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Tipo") }}</label>
            <select
              id="mobile-client-type"
              v-model="form.client_type"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none focus:border-accent"
            >
              <option v-for="option in clientTypeOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
            </select>
          </div>
        </div>
        <div>
          <label for="mobile-client-store" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Tienda") }}</label>
          <input
            id="mobile-client-store"
            v-model="form.store_name"
            type="text"
            autocomplete="organization"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent"
            :placeholder="$tv('Ej: Abastos El Sol')"
          />
        </div>
      </section>

      <!-- Identidad fiscal -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="$tv('Identidad fiscal')" />
        <div class="grid grid-cols-[5.5rem_1fr] gap-2">
          <div>
            <label for="mobile-client-rif-type" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Tipo de RIF") }}</label>
            <select
              id="mobile-client-rif-type"
              v-model="form.rif_type"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none focus:border-accent"
            >
              <option v-for="type in rifTypeOptions" :key="type" :value="type">{{ type }}</option>
            </select>
          </div>
          <div>
            <label for="mobile-client-rif-number" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("RIF / Cédula") }}</label>
            <input
              id="mobile-client-rif-number"
              v-model="form.rif_number"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
              placeholder="12345678-9"
              data-testid="client-edit-rif-number"
            />
          </div>
        </div>
        <div>
          <label for="mobile-client-tax-agent" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Condición fiscal") }}</label>
          <select
            id="mobile-client-tax-agent"
            v-model="form.tax_agent_type"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-2 text-sm font-semibold text-primary outline-none focus:border-accent"
          >
            <option v-for="option in taxAgentOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
          </select>
        </div>
        <div v-if="form.tax_agent_type === 'SPE'">
          <label for="mobile-client-spe-until" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Vigencia SPE") }}</label>
          <input
            id="mobile-client-spe-until"
            v-model="form.spe_valid_until"
            type="date"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
          />
        </div>
        <p class="text-[11px] leading-relaxed text-muted">
          {{ $tv("La condición fiscal se usa para la retención de IVA y el IGTF. En presupuestos no es obligatoria.") }}
        </p>
      </section>

      <!-- Contacto -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="$tv('Contacto')" />
        <div>
          <label for="mobile-client-phone" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Teléfono") }}</label>
          <input
            id="mobile-client-phone"
            v-model="form.phone"
            type="tel"
            autocomplete="tel"
            inputmode="tel"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent"
            placeholder="+58 412-0000000"
            data-testid="client-edit-phone"
          />
        </div>
        <div>
          <label for="mobile-client-notes" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Notas") }}</label>
          <input
            id="mobile-client-notes"
            v-model="form.notes"
            type="text"
            autocomplete="off"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent"
            :placeholder="$tv('Opcional')"
          />
        </div>
        <div>
          <label for="mobile-client-address" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Dirección") }}</label>
          <input
            id="mobile-client-address"
            v-model="form.address"
            type="text"
            autocomplete="street-address"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 text-sm text-primary outline-none focus:border-accent"
            :placeholder="$tv('Calle / Sector / Ciudad')"
          />
        </div>
      </section>

      <!-- Crédito -->
      <section class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm">
        <MobileSectionTitle :title="$tv('Crédito')" />
        <div v-if="clientCreditControlEnabled" class="grid grid-cols-2 gap-3">
          <div>
            <label for="mobile-client-credit-limit" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Límite de Crédito ($)") }}</label>
            <input
              id="mobile-client-credit-limit"
              v-model.number="form.credit_limit"
              type="number"
              min="0"
              step="0.01"
              inputmode="decimal"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              placeholder="0.00"
            />
          </div>
          <div>
            <label for="mobile-client-payment-terms" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Plazo (Días)") }}</label>
            <input
              id="mobile-client-payment-terms"
              v-model.number="form.payment_terms"
              type="number"
              min="0"
              step="1"
              inputmode="numeric"
              class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
              placeholder="0"
            />
          </div>
        </div>
        <div>
          <label for="mobile-client-discount" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Descuento Cliente (%)") }}</label>
          <input
            id="mobile-client-discount"
            v-model.number="form.discount_percent"
            type="number"
            min="0"
            max="100"
            step="0.01"
            inputmode="decimal"
            class="mt-1 h-11 w-full rounded-xl border border-line bg-surface px-3 font-mono text-sm font-bold tabular-nums text-primary outline-none focus:border-accent"
            placeholder="0.00"
          />
        </div>
      </section>

      <p v-if="formError" class="break-words rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-xs font-bold leading-relaxed text-danger" data-testid="client-edit-error">
        {{ formError }}
      </p>
    </form>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block :disabled="saving" data-testid="btn-mobile-client-cancel" @click="requestClose">
          {{ $tv("Cancelar") }}
        </MobileButton>
        <MobileButton
          type="submit"
          form="mobile-client-edit-form"
          block
          :disabled="loading || saving || !isMobileOnline || Boolean(loadError)"
          data-testid="btn-mobile-client-save"
        >
          <Loader2 v-if="saving" :size="16" class="animate-spin" />
          <Check v-else :size="16" />
          {{ saveLabel }}
        </MobileButton>
      </div>
    </template>

    <MobileConfirmDialog
      :visible="confirmDiscard"
      :title="labels.discardTitle"
      :message="labels.discardMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="labels.discardConfirm"
      @cancel="confirmDiscard = false"
      @confirm="confirmDiscardClose"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, onMounted, ref, watch } from "vue";
import { Check, Loader2, WifiOff } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { localize, localizeReactive } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { useClientCreditControl } from "../composables/useClientCreditControl";
import {
  CLIENT_RIF_TYPES,
  buildClientFormFromProfile,
  buildClientPayload,
  createBlankClientForm,
  normalizeClientRifNumber,
} from "../utils/clientForm";
import { isMobileOnline } from "./offline";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  clientId: { type: [Number, String], default: null },
});
const emit = defineEmits(["close", "saved"]);

const labels = localizeReactive({
  title: "Editar Cliente",
  createTitle: "Nuevo cliente",
  offlineNote: "Sin conexión: la edición de clientes requiere conexión.",
  offlineCreateNote: "Sin conexión: crear clientes requiere conexión.",
  save: "Guardar cambios",
  create: "Crear Cliente",
  saving: "Guardando...",
  creating: "Creando...",
  discardTitle: "Cambios sin guardar",
  discardMessage: "Hay cambios sin guardar. ¿Descartar?",
  discardConfirm: "Descartar",
});

const isCreate = computed(() => props.clientId === null || props.clientId === undefined || props.clientId === "");
const sheetTitle = computed(() => (isCreate.value ? labels.createTitle : labels.title));
const offlineNote = computed(() => (isCreate.value ? labels.offlineCreateNote : labels.offlineNote));
const saveLabel = computed(() => {
  if (saving.value) return isCreate.value ? labels.creating : labels.saving;
  return isCreate.value ? labels.create : labels.save;
});

const { showToast } = useNotifications();
const { clientCreditControlEnabled, loadClientCreditControl } = useClientCreditControl();
onMounted(() => {
  loadClientCreditControl();
});

const rifTypeOptions = CLIENT_RIF_TYPES;

const clientTypeOptions = computed(() =>
  ["Normal", "Mayor 1", "Mayor 2", "Mayor 3"].map((value) => ({
    value,
    label: localize(value),
  })),
);

const taxAgentOptions = computed(() => [
  { value: "NONE", label: localize("No agente / Consumidor final") },
  { value: "SPE", label: localize("Especial (SPE)") },
  { value: "STATE", label: localize("Ente público") },
  { value: "PRECIOUS_METALS", label: localize("Metales preciosos") },
]);

const form = ref(createBlankClientForm());
const loading = ref(false);
const loadError = ref("");
const formError = ref("");
const saving = ref(false);
const confirmDiscard = ref(false);
const initialSnapshot = ref("");
let loadSeq = 0;

const snapshot = () => JSON.stringify(form.value);
const isDirty = computed(
  () => Boolean(initialSnapshot.value) && snapshot() !== initialSnapshot.value,
);

const resetState = () => {
  form.value = createBlankClientForm();
  loadError.value = "";
  formError.value = "";
  confirmDiscard.value = false;
  loading.value = false;
  initialSnapshot.value = isCreate.value ? snapshot() : "";
};

const loadProfile = async () => {
  if (isCreate.value) {
    loading.value = false;
    return;
  }
  const seq = ++loadSeq;
  loading.value = true;
  loadError.value = "";
  formError.value = "";
  try {
    const res = await apiFetch(`/api/clients/${props.clientId}/edit-profile`, { silent: true });
    if (seq !== loadSeq) return;
    if (!res.ok) {
      const detail = await readApiError(res);
      loadError.value = detail
        ? `${localize("No se pudieron cargar los datos.")}: ${detail}`
        : localize("No se pudieron cargar los datos.");
      return;
    }
    const data = await res.json();
    if (seq !== loadSeq) return;
    form.value = buildClientFormFromProfile(data || {});
    initialSnapshot.value = snapshot();
  } catch (error) {
    if (seq !== loadSeq) return;
    loadError.value = localize("No se pudieron cargar los datos.");
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
};

watch(
  () => [props.open, props.clientId],
  ([open]) => {
    if (open) {
      resetState();
      loadProfile();
    } else {
      loadSeq += 1;
      loading.value = false;
      confirmDiscard.value = false;
    }
  },
  { immediate: true },
);

watch(
  () => form.value.rif_number,
  (value) => {
    const normalized = normalizeClientRifNumber(value);
    if (normalized !== value) form.value.rif_number = normalized;
  },
);

watch(
  () => form.value.tax_agent_type,
  (type) => {
    if (type !== "SPE") form.value.spe_valid_until = "";
  },
);

const guardClose = () => {
  if (saving.value) return false;
  if (isDirty.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
};

const requestClose = () => {
  if (!guardClose()) return;
  emit("close");
};

const confirmDiscardClose = () => {
  confirmDiscard.value = false;
  initialSnapshot.value = "";
  emit("close");
};

const submit = async () => {
  if (saving.value || loading.value || loadError.value) return;
  if (!isMobileOnline.value) {
    showToast(
      localize(
        isCreate.value
          ? "Sin conexión: crear clientes requiere conexión."
          : "Sin conexión: la edición de clientes requiere conexión.",
      ),
      "error",
    );
    return;
  }
  formError.value = "";
  if (!String(form.value.name || "").trim()) {
    const message = localize("El nombre no puede estar vacío");
    formError.value = message;
    showToast(message, "error");
    return;
  }
  const result = buildClientPayload(form.value);
  if (result.error) {
    const message = localize(result.error);
    formError.value = message;
    showToast(message, "error");
    return;
  }
  saving.value = true;
  try {
    const res = await apiFetch(isCreate.value ? "/api/clients" : `/api/clients/${props.clientId}`, {
      method: isCreate.value ? "POST" : "PUT",
      body: JSON.stringify(result.payload),
    });
    if (!res.ok) {
      const message = `${localize(isCreate.value ? "Error al crear cliente" : "Error al modificar")}: ${await readApiError(res)}`;
      formError.value = message;
      showToast(message, "error");
      return;
    }
    const updated = await res.json().catch(() => ({}));
    initialSnapshot.value = snapshot();
    showToast(
      localize(isCreate.value ? "Cliente creado con éxito" : "Cliente actualizado"),
      "success",
    );
    emit("saved", updated);
    emit("close");
  } catch (error) {
    const message = localize(
      isCreate.value ? "No se pudo crear el cliente" : "No se pudo actualizar el cliente",
    );
    formError.value = message;
    showToast(message, "error");
  } finally {
    saving.value = false;
  }
};

onDeactivated(() => {
  if (!saving.value) emit("close");
});
</script>