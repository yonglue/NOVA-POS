<template>
  <BaseModal
    :visible="visible"
    :title="title"
    size="xl"
    body-class="p-3 sm:p-4"
    panel-class="max-h-[96vh]"
    @close="$emit('close')"
  >
    <div class="space-y-3">
      <div class="flex flex-wrap items-center gap-2">
        <input
          v-model="search"
          type="search"
          :placeholder="$tv('Buscar por código, código interno o nombre...')"
          class="min-w-[200px] flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent"
          @keyup.enter="loadPrices"
        />
        <AppButton variant="secondary" size="sm" :loading="loading" @click="loadPrices">{{ $tv("Buscar") }}</AppButton>
      </div>

      <div class="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface-raised px-3 py-2.5 text-xs">
        <span class="font-semibold text-secondary">{{ $tv("Copiar precios desde") }}</span>
        <select v-model="copySourceId" class="rounded-lg border border-line bg-surface px-2 py-1.5 text-xs outline-none focus:border-accent">
          <option :value="null" disabled>{{ $tv("Seleccione una tienda...") }}</option>
          <option v-for="s in otherStores" :key="s.id" :value="s.id">{{ s.code }} · {{ s.name }}</option>
        </select>
        <label class="flex items-center gap-1.5 text-muted">
          <input v-model="copyOnlyMissing" type="checkbox" />
          {{ $tv("Solo productos sin precio propio") }}
        </label>
        <AppButton variant="secondary" size="sm" :disabled="!copySourceId" :loading="copying" @click="copyPrices">
          {{ $tv("Copiar") }}
        </AppButton>
      </div>

      <p v-if="errorMessage" class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs font-semibold text-danger">{{ errorMessage }}</p>
      <p v-if="successMessage" class="rounded-lg border border-success/30 bg-success/10 px-3 py-2 text-xs font-semibold text-success">{{ successMessage }}</p>

      <div class="max-h-[58vh] overflow-auto rounded-xl border border-line">
        <table class="w-full min-w-[760px] text-left text-xs">
          <thead class="sticky top-0 z-10 border-b border-line bg-surface-raised text-[11px] font-bold uppercase tracking-wide text-muted">
            <tr>
              <th class="px-3 py-2">{{ $tv("Producto") }}</th>
              <th class="px-2 py-2">{{ $tv("Normal") }}</th>
              <th class="px-2 py-2">{{ $tv("Mayor 1") }}</th>
              <th class="px-2 py-2">{{ $tv("Mayor 2") }}</th>
              <th class="px-2 py-2">{{ $tv("Mayor 3") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!loading && rows.length === 0">
              <td colspan="5" class="px-3 py-6 text-center text-muted">{{ $tv("Sin productos") }}</td>
            </tr>
            <tr v-for="row in rows" :key="row.product_id" class="border-b border-line/60 last:border-0" :class="isDirty(row.product_id) ? 'bg-accent/5' : ''">
              <td class="px-3 py-2">
                <p class="font-mono font-bold text-primary">{{ row.code }} <span v-if="row.brand && row.brand !== 'GENERAL'" class="font-normal text-muted">· {{ row.brand }}</span></p>
                <p class="text-[11px] text-muted">{{ row.name }}</p>
                <span v-if="!row.is_custom" class="mt-0.5 inline-block rounded bg-surface-raised px-1.5 py-0.5 text-[10px] text-muted">{{ $tv("Precio base") }}</span>
              </td>
              <td v-for="field in priceFields" :key="field" class="px-2 py-2">
                <input
                  v-model="row[field]"
                  type="number"
                  min="0"
                  step="0.01"
                  class="w-24 rounded-md border border-line bg-surface px-2 py-1.5 text-right font-mono text-xs outline-none focus:border-accent"
                  @input="markDirty(row.product_id)"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between gap-3 w-full">
        <span class="text-[11px] text-muted">{{ $tv("Los cambios solo afectan a esta tienda.") }}</span>
        <div class="flex items-center gap-2 ml-auto">
          <AppButton variant="secondary" size="md" @click="$emit('close')">{{ $tv("Cerrar") }}</AppButton>
          <AppButton variant="primary" size="md" :loading="saving" :disabled="dirtyCount === 0" @click="savePrices">
            {{ $tv("Guardar cambios") }}<span v-if="dirtyCount"> ({{ dirtyCount }})</span>
          </AppButton>
        </div>
      </div>
    </template>
  </BaseModal>
  <ConfirmDialog
    :visible="copyConfirmOpen"
    :title="'Copiar precios'"
    :message="'¿Copiar los precios de la tienda seleccionada a esta tienda?'"
    :is-danger="false"
    :confirm-text="'Copiar'"
    @cancel="copyConfirmOpen = false"
    @confirm="doCopyPrices"
  />
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import BaseModal from "../ui/BaseModal.vue";
import ConfirmDialog from "../ConfirmDialog.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";

const props = defineProps({
  visible: { type: Boolean, default: false },
  store: { type: Object, default: null },
  stores: { type: Array, default: () => [] },
});
defineEmits(["close"]);

const priceFields = ["price", "mayorista_price", "mayor2_price", "mayor3_price"];
const rows = ref([]);
const search = ref("");
const loading = ref(false);
const saving = ref(false);
const copying = ref(false);
const copyConfirmOpen = ref(false);
const dirty = reactive({});
const errorMessage = ref("");
const successMessage = ref("");
const copySourceId = ref(null);
const copyOnlyMissing = ref(false);

const title = computed(() => {
  if (!props.store) return "";
  return `Precios · ${props.store.code} · ${props.store.name}`;
});
const otherStores = computed(() => (props.stores || []).filter((s) => s.id !== props.store?.id && s.is_active));
const dirtyCount = computed(() => Object.keys(dirty).length);
const isDirty = (id) => Boolean(dirty[id]);

const extractError = async (res) => {
  try {
    const data = await res.json();
    if (data?.detail && typeof data.detail === "object" && data.detail.message) return data.detail.message;
    if (typeof data?.detail === "string") return data.detail;
  } catch {
    /* ignore */
  }
  return readApiError(res);
};

const clearDirty = () => {
  Object.keys(dirty).forEach((key) => delete dirty[key]);
};

const loadPrices = async () => {
  if (!props.store?.id) return;
  loading.value = true;
  errorMessage.value = "";
  successMessage.value = "";
  try {
    const qs = new URLSearchParams({ limit: "500" });
    if (search.value.trim()) qs.set("search", search.value.trim());
    const res = await apiFetch(`/api/stores/${props.store.id}/prices?${qs.toString()}`, { silent: true });
    if (!res.ok) throw new Error(await extractError(res));
    const data = await res.json();
    rows.value = data.items || [];
    clearDirty();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    loading.value = false;
  }
};

const markDirty = (productId) => {
  dirty[productId] = true;
  successMessage.value = "";
};

const savePrices = async () => {
  if (!props.store?.id || saving.value) return;
  saving.value = true;
  errorMessage.value = "";
  successMessage.value = "";
  try {
    const items = rows.value
      .filter((row) => dirty[row.product_id])
      .map((row) => ({
        product_id: row.product_id,
        price: Number(row.price) || 0,
        mayorista_price: Number(row.mayorista_price) || 0,
        mayor2_price: Number(row.mayor2_price) || 0,
        mayor3_price: Number(row.mayor3_price) || 0,
      }));
    const res = await apiFetch(`/api/stores/${props.store.id}/prices`, {
      method: "PUT",
      body: JSON.stringify({ items }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    successMessage.value = `Precios guardados (${items.length}).`;
    await loadPrices();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    saving.value = false;
  }
};

const copyPrices = () => {
  if (!props.store?.id || !copySourceId.value || copying.value) return;
  copyConfirmOpen.value = true;
};

const doCopyPrices = async () => {
  copyConfirmOpen.value = false;
  if (!props.store?.id || !copySourceId.value || copying.value) return;
  copying.value = true;
  errorMessage.value = "";
  successMessage.value = "";
  try {
    const res = await apiFetch(`/api/stores/${props.store.id}/prices/copy`, {
      method: "POST",
      body: JSON.stringify({ source_store_id: copySourceId.value, only_missing: copyOnlyMissing.value }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    const data = await res.json();
    successMessage.value = `Precios copiados: ${data.copied}.`;
    await loadPrices();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    copying.value = false;
  }
};

watch(
  () => [props.visible, props.store?.id],
  ([visible]) => {
    if (!visible) return;
    search.value = "";
    copySourceId.value = null;
    copyOnlyMissing.value = false;
    errorMessage.value = "";
    successMessage.value = "";
    loadPrices();
  },
);
</script>
