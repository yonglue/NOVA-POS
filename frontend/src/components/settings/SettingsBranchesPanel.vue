<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface-raised px-4 py-3 text-xs text-muted">
      <Building2 :size="16" class="shrink-0 text-accent" />
      <span>{{ $tv("Cada tienda tiene su propio almacén de venta y libro contable. Los almacenes centrales o regionales se usan para abastecer a las tiendas.") }}</span>
      <span v-if="storeLimit !== null || terminalLimit !== null" class="ml-auto shrink-0 rounded-md bg-surface px-2 py-1 font-bold text-primary">
        <template v-if="storeLimit !== null">{{ $tv("Tiendas") }}: {{ stores.length }}/{{ storeLimit }}</template>
        <template v-if="storeLimit !== null && terminalLimit !== null"> · </template>
        <template v-if="terminalLimit !== null">{{ $tv("Terminales") }}: máx. {{ terminalLimit }}</template>
      </span>
    </div>

    <p v-if="errorMessage" class="rounded-xl border border-danger/30 bg-danger/10 px-4 py-2.5 text-xs font-semibold text-danger">{{ errorMessage }}</p>
    <p v-if="successMessage" class="rounded-xl border border-success/30 bg-success/10 px-4 py-2.5 text-xs font-semibold text-success">{{ successMessage }}</p>

    <!-- Tiendas -->
    <section class="rounded-xl border border-line bg-surface p-5 shadow-sm space-y-4">
      <div class="flex flex-wrap items-center gap-3 border-b border-line pb-4">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent"><Store :size="20" /></div>
        <div class="min-w-0">
          <h3 class="text-base font-bold text-primary">{{ $tv("Tiendas") }}</h3>
          <p class="mt-0.5 text-xs text-muted">{{ $tv("Sucursales y puntos de venta: RIF, dirección, almacén vinculado y libro contable.") }}</p>
        </div>
        <AppButton class="ml-auto" variant="primary" size="sm" :disabled="!canCreateStore" @click="showStoreForm = !showStoreForm">
          {{ showStoreForm ? $tv("Cancelar") : $tv("Nueva tienda") }}
        </AppButton>
      </div>

      <form v-if="showStoreForm" class="grid grid-cols-1 gap-3 rounded-xl border border-line bg-surface-raised p-4 sm:grid-cols-2" @submit.prevent="createStore">
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Código") }} *</label>
          <input v-model="storeForm.code" required maxlength="24" placeholder="S02" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm uppercase outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Nombre") }} *</label>
          <input v-model="storeForm.name" required maxlength="160" :placeholder="$tv('Ej: Sucursal Este')" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">RIF</label>
          <input v-model="storeForm.rif" maxlength="40" placeholder="J-31234567-8" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Teléfono") }}</label>
          <input v-model="storeForm.phone" maxlength="40" placeholder="+58 212-0000000" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm outline-none focus:border-accent" />
        </div>
        <div class="sm:col-span-2">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Dirección") }}</label>
          <input v-model="storeForm.address" maxlength="300" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <p class="sm:col-span-2 text-[11px] text-muted">{{ $tv("Se creará automáticamente un almacén de venta y un libro contable propios para esta tienda.") }}</p>
        <div class="flex justify-end gap-2 sm:col-span-2">
          <AppButton variant="secondary" size="sm" type="button" @click="showStoreForm = false">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" type="submit" :loading="saving">{{ $tv("Guardar tienda") }}</AppButton>
        </div>
      </form>
      <p v-if="!canCreateStore" class="rounded-lg bg-surface-raised px-3 py-2 text-xs text-muted">
        {{ storeLimitBlocked ? $tv("Su licencia alcanzó el límite de tiendas. Actualice para agregar más.") : $tv("Su licencia no incluye multi-tienda.") }}
      </p>

      <form v-if="editingStoreId" class="grid grid-cols-1 gap-3 rounded-xl border border-line bg-surface-raised p-4 sm:grid-cols-2" @submit.prevent="saveEditStore">
        <div class="sm:col-span-2">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Nombre") }} *</label>
          <input v-model="editStoreForm.name" required maxlength="160" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">RIF</label>
          <input v-model="editStoreForm.rif" maxlength="40" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Teléfono") }}</label>
          <input v-model="editStoreForm.phone" maxlength="40" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm outline-none focus:border-accent" />
        </div>
        <div class="sm:col-span-2">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Dirección") }}</label>
          <input v-model="editStoreForm.address" maxlength="300" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <div class="flex justify-end gap-2 sm:col-span-2">
          <AppButton variant="secondary" size="sm" type="button" @click="editingStoreId = null">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" type="submit" :loading="saving">{{ $tv("Guardar cambios") }}</AppButton>
        </div>
      </form>

      <div class="overflow-x-auto">
        <table class="w-full min-w-[640px] text-left text-sm">
          <thead class="border-b border-line text-[11px] font-bold uppercase tracking-wide text-muted">
            <tr>
              <th class="py-2 pr-3">{{ $tv("Código") }}</th>
              <th class="py-2 pr-3">{{ $tv("Tienda") }}</th>
              <th class="py-2 pr-3">{{ $tv("Almacén de venta") }}</th>
              <th class="py-2 pr-3">{{ $tv("Libro contable") }}</th>
              <th class="py-2 pr-3">{{ $tv("Estado") }}</th>
              <th class="py-2 text-right">{{ $tv("Acciones") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="store in stores" :key="store.id" class="border-b border-line/60 last:border-0">
              <td class="py-2.5 pr-3 font-mono font-bold text-primary">{{ store.code }}</td>
              <td class="py-2.5 pr-3">
                <p class="font-semibold text-primary">{{ store.name }}</p>
                <p class="text-[11px] text-muted">{{ store.rif || "—" }} · {{ store.address || "—" }}</p>
              </td>
              <td class="py-2.5 pr-3 font-mono text-xs">{{ store.default_warehouse_code || "—" }}</td>
              <td class="py-2.5 pr-3 font-mono text-xs">{{ store.ledger_code || "—" }}</td>
              <td class="py-2.5 pr-3">
                <span class="rounded-md px-2 py-0.5 text-[11px] font-bold" :class="store.is_active ? 'bg-success/10 text-success' : 'bg-surface-raised text-muted'">
                  {{ store.is_active ? $tv("Activa") : $tv("Inactiva") }}
                </span>
              </td>
              <td class="py-2.5 text-right">
                <div class="flex items-center justify-end gap-1">
                  <AppButton variant="secondary" size="sm" @click="openEditStore(store)">{{ $tv("Editar") }}</AppButton>
                  <AppButton variant="secondary" size="sm" @click="openPrices(store)">{{ $tv("Precios") }}</AppButton>
                  <span v-if="activeStoreId === String(store.id)" class="rounded-md bg-accent/10 px-2 py-0.5 text-[11px] font-bold text-accent">{{ $tv("En uso") }}</span>
                  <AppButton v-else-if="store.is_active" variant="ghost" size="sm" @click="useStore(store)">{{ $tv("Usar tienda") }}</AppButton>
                  <AppButton v-if="activeStoreId !== String(store.id)" variant="ghost" size="sm" :loading="togglingId === `store-${store.id}`" @click="toggleStore(store)">
                    {{ store.is_active ? $tv("Desactivar") : $tv("Activar") }}
                  </AppButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Almacenes -->
    <section class="rounded-xl border border-line bg-surface p-5 shadow-sm space-y-4">
      <div class="flex flex-wrap items-center gap-3 border-b border-line pb-4">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-warning/10 text-warning"><Warehouse :size="20" /></div>
        <div class="min-w-0">
          <h3 class="text-base font-bold text-primary">{{ $tv("Almacenes") }}</h3>
          <p class="mt-0.5 text-xs text-muted">{{ $tv("Los almacenes pertenecen a la empresa. Tipos: tienda, casa matriz, regional y en tránsito.") }}</p>
        </div>
        <AppButton class="ml-auto" variant="primary" size="sm" :disabled="!canCreateWarehouse" @click="showWarehouseForm = !showWarehouseForm">
          {{ showWarehouseForm ? $tv("Cancelar") : $tv("Nuevo almacén") }}
        </AppButton>
      </div>

      <form v-if="showWarehouseForm" class="grid grid-cols-1 gap-3 rounded-xl border border-line bg-surface-raised p-4 sm:grid-cols-2" @submit.prevent="createWarehouse">
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Código") }} *</label>
          <input v-model="warehouseForm.code" required maxlength="24" placeholder="W-HQ" class="w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-sm uppercase outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Nombre") }} *</label>
          <input v-model="warehouseForm.name" required maxlength="160" :placeholder="$tv('Ej: Almacén Central')" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Tipo") }}</label>
          <select v-model="warehouseForm.kind" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent">
            <option value="HQ">{{ $tv("Casa matriz") }}</option>
            <option value="REGION">{{ $tv("Regional") }}</option>
            <option value="STORE">{{ $tv("Tienda") }}</option>
            <option value="TRANSIT">{{ $tv("En tránsito") }}</option>
          </select>
        </div>
        <div v-if="warehouseForm.kind === 'TRANSIT'">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Almacén destino") }} *</label>
          <select v-model="warehouseForm.transit_target_warehouse_id" required class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent">
            <option :value="null" disabled>{{ $tv("Seleccione...") }}</option>
            <option v-for="w in targetWarehouses" :key="w.id" :value="w.id">{{ w.code }} · {{ w.name }}</option>
          </select>
        </div>
        <div class="flex justify-end gap-2 sm:col-span-2">
          <AppButton variant="secondary" size="sm" type="button" @click="showWarehouseForm = false">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" type="submit" :loading="saving">{{ $tv("Guardar almacén") }}</AppButton>
        </div>
      </form>
      <p v-if="!canCreateWarehouse" class="rounded-lg bg-surface-raised px-3 py-2 text-xs text-muted">
        {{ $tv("Su licencia no permite agregar más almacenes.") }}
      </p>

      <form v-if="editingWarehouseId" class="grid grid-cols-1 gap-3 rounded-xl border border-line bg-surface-raised p-4 sm:grid-cols-2" @submit.prevent="saveEditWarehouse">
        <div>
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Nombre") }} *</label>
          <input v-model="editWarehouseForm.name" required maxlength="160" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent" />
        </div>
        <div v-if="warehouses.find((w) => w.id === editingWarehouseId)?.kind === 'TRANSIT'">
          <label class="mb-1 block text-xs font-bold text-muted">{{ $tv("Almacén destino") }}</label>
          <select v-model="editWarehouseForm.transit_target_warehouse_id" class="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm outline-none focus:border-accent">
            <option v-for="w in targetWarehouses" :key="w.id" :value="w.id">{{ w.code }} · {{ w.name }}</option>
          </select>
        </div>
        <div class="flex justify-end gap-2 sm:col-span-2">
          <AppButton variant="secondary" size="sm" type="button" @click="editingWarehouseId = null">{{ $tv("Cancelar") }}</AppButton>
          <AppButton variant="primary" size="sm" type="submit" :loading="saving">{{ $tv("Guardar cambios") }}</AppButton>
        </div>
      </form>
      <div class="overflow-x-auto">
        <table class="w-full min-w-[640px] text-left text-sm">
          <thead class="border-b border-line text-[11px] font-bold uppercase tracking-wide text-muted">
            <tr>
              <th class="py-2 pr-3">{{ $tv("Código") }}</th>
              <th class="py-2 pr-3">{{ $tv("Almacén") }}</th>
              <th class="py-2 pr-3">{{ $tv("Tipo") }}</th>
              <th class="py-2 pr-3">{{ $tv("Vinculado a") }}</th>
              <th class="py-2 pr-3 text-right">SKU</th>
              <th class="py-2 pr-3 text-right">{{ $tv("Valor") }}</th>
              <th class="py-2 pr-3">{{ $tv("Estado") }}</th>
              <th class="py-2 text-right">{{ $tv("Acciones") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="w in warehouses" :key="w.id" class="border-b border-line/60 last:border-0">
              <td class="py-2.5 pr-3 font-mono font-bold text-primary">{{ w.code }}</td>
              <td class="py-2.5 pr-3 font-semibold text-primary">{{ w.name }}</td>
              <td class="py-2.5 pr-3 text-xs">{{ kindLabel(w.kind) }}</td>
              <td class="py-2.5 pr-3 text-xs">
                <span v-if="w.bound_store_code">{{ w.bound_store_code }} · {{ w.bound_store_name }}</span>
                <span v-else-if="w.kind === 'TRANSIT' && w.transit_target_code">{{ $tv("Destino") }}: {{ w.transit_target_code }}</span>
                <span v-else class="text-muted">—</span>
              </td>
              <td class="py-2.5 pr-3 text-right font-mono text-xs">{{ overviewFor(w.id).sku_count }}</td>
              <td class="py-2.5 pr-3 text-right font-mono text-xs">{{ formatMoney(overviewFor(w.id).value_usd) }}</td>
              <td class="py-2.5 pr-3">
                <span class="rounded-md px-2 py-0.5 text-[11px] font-bold" :class="w.is_active ? 'bg-success/10 text-success' : 'bg-surface-raised text-muted'">
                  {{ w.is_active ? $tv("Activo") : $tv("Inactivo") }}
                </span>
              </td>
              <td class="py-2.5 text-right">
                <div class="flex items-center justify-end gap-1">
                  <AppButton variant="secondary" size="sm" @click="openEditWarehouse(w)">{{ $tv("Editar") }}</AppButton>
                  <AppButton variant="ghost" size="sm" :loading="togglingId === w.id" @click="toggleWarehouse(w)">
                    {{ w.is_active ? $tv("Desactivar") : $tv("Activar") }}
                  </AppButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <StorePricesModal
      :visible="priceModalVisible"
      :store="priceStore"
      :stores="stores"
      @close="priceModalVisible = false"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { Building2, Store, Warehouse } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import StorePricesModal from "./StorePricesModal.vue";
import { apiFetch, readApiError, getActiveStoreSelection } from "../../utils/api";
import { applyStoreSelection, refreshStoreContext } from "../../composables/useStoreContext";
import { useLicense } from "../../composables/useLicense";
import { formatMoney } from "../../utils/money";

const { limitOf, hasFeature } = useLicense();
const stores = ref([]);
const warehouses = ref([]);
const saving = ref(false);
const togglingId = ref(null);
const errorMessage = ref("");
const successMessage = ref("");
const showStoreForm = ref(false);
const activeStoreId = ref(getActiveStoreSelection());
const priceModalVisible = ref(false);
const priceStore = ref(null);
const showWarehouseForm = ref(false);
const storeForm = reactive({ code: "", name: "", rif: "", address: "", phone: "" });
const warehouseForm = reactive({ code: "", name: "", kind: "HQ", transit_target_warehouse_id: null });
const warehouseOverview = ref({});
const editingStoreId = ref(null);
const editStoreForm = reactive({ name: "", rif: "", address: "", phone: "" });
const editingWarehouseId = ref(null);
const editWarehouseForm = reactive({ name: "", transit_target_warehouse_id: null });

const storeLimit = computed(() => limitOf("stores"));
const terminalLimit = computed(() => limitOf("terminals"));
const warehouseLimit = computed(() => limitOf("warehouses"));
const storeLimitBlocked = computed(() => storeLimit.value !== null && stores.value.length >= storeLimit.value);
const warehouseLimitBlocked = computed(() => warehouseLimit.value !== null && warehouses.value.length >= warehouseLimit.value);

const hasMultiStore = computed(() => hasFeature("multi_store"));
const canCreateStore = computed(() => hasMultiStore.value && !storeLimitBlocked.value);
const canCreateWarehouse = computed(() => hasMultiStore.value && !warehouseLimitBlocked.value);
const targetWarehouses = computed(() => warehouses.value.filter((w) => w.kind !== "TRANSIT"));

const kindLabel = (kind) => {
  if (kind === "HQ") return "Casa matriz";
  if (kind === "REGION") return "Regional";
  if (kind === "STORE") return "Tienda";
  if (kind === "TRANSIT") return "En tránsito";
  return kind;
};

const extractError = async (res) => {
  try {
    const data = await res.json();
    if (data?.detail && typeof data.detail === "object" && data.detail.message) return data.detail.message;
  } catch {
    /* ignore */
  }
  return readApiError(res);
};

const clearMessages = () => {
  errorMessage.value = "";
  successMessage.value = "";
};

const loadAll = async () => {
  clearMessages();
  try {
    const [storesRes, warehousesRes, overviewRes] = await Promise.all([
      apiFetch("/api/stores?include_inactive=true", { silent: true }),
      apiFetch("/api/warehouses?include_inactive=true", { silent: true }),
      apiFetch("/api/warehouses/overview", { silent: true }),
    ]);
    if (!storesRes.ok) throw new Error(await extractError(storesRes));
    if (!warehousesRes.ok) throw new Error(await extractError(warehousesRes));
    stores.value = (await storesRes.json()).items || [];
    warehouses.value = (await warehousesRes.json()).items || [];
    warehouseOverview.value = overviewRes.ok ? (await overviewRes.json()).items || {} : {};
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  }
};

const openPrices = (store) => {
  priceStore.value = store;
  priceModalVisible.value = true;
};

const useStore = (store) => {
  applyStoreSelection(store.id);
  activeStoreId.value = String(store.id);
  refreshStoreContext(true);
  successMessage.value = `Tienda activa: ${store.code} · ${store.name}.`;
  errorMessage.value = "";
};

const createStore = async () => {
  clearMessages();
  saving.value = true;
  try {
    const res = await apiFetch("/api/stores", {
      method: "POST",
      body: JSON.stringify({
        code: storeForm.code.trim(),
        name: storeForm.name.trim(),
        rif: storeForm.rif.trim(),
        phone: storeForm.phone.trim(),
        address: storeForm.address.trim(),
      }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    const created = await res.json();
    Object.assign(storeForm, { code: "", name: "", rif: "", address: "", phone: "" });
    showStoreForm.value = false;
    successMessage.value = `Tienda ${created.code} creada con almacén ${created.default_warehouse_code}.`;
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    saving.value = false;
  }
};

const createWarehouse = async () => {
  clearMessages();
  saving.value = true;
  try {
    const body = {
      code: warehouseForm.code.trim(),
      name: warehouseForm.name.trim(),
      kind: warehouseForm.kind,
    };
    if (warehouseForm.kind === "TRANSIT") body.transit_target_warehouse_id = warehouseForm.transit_target_warehouse_id;
    const res = await apiFetch("/api/warehouses", { method: "POST", body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await extractError(res));
    const created = await res.json();
    Object.assign(warehouseForm, { code: "", name: "", kind: "HQ", transit_target_warehouse_id: null });
    showWarehouseForm.value = false;
    successMessage.value = `Almacén ${created.code} creado.`;
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    saving.value = false;
  }
};

const toggleWarehouse = async (w) => {
  clearMessages();
  togglingId.value = w.id;
  try {
    const res = await apiFetch(`/api/warehouses/${w.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !w.is_active }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    togglingId.value = null;
  }
};

const overviewFor = (id) => warehouseOverview.value[String(id)] || warehouseOverview.value[id] || { sku_count: 0, units: 0, value_usd: 0 };

const openEditStore = (store) => {
  clearMessages();
  editingStoreId.value = store.id;
  Object.assign(editStoreForm, { name: store.name || "", rif: store.rif || "", address: store.address || "", phone: store.phone || "" });
};

const saveEditStore = async () => {
  if (!editingStoreId.value) return;
  clearMessages();
  saving.value = true;
  try {
    const res = await apiFetch(`/api/stores/${editingStoreId.value}`, {
      method: "PATCH",
      body: JSON.stringify({
        name: editStoreForm.name.trim(),
        rif: editStoreForm.rif.trim(),
        address: editStoreForm.address.trim(),
        phone: editStoreForm.phone.trim(),
      }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    editingStoreId.value = null;
    successMessage.value = "Tienda actualizada.";
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    saving.value = false;
  }
};

const toggleStore = async (store) => {
  clearMessages();
  togglingId.value = `store-${store.id}`;
  try {
    const res = await apiFetch(`/api/stores/${store.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !store.is_active }),
    });
    if (!res.ok) throw new Error(await extractError(res));
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    togglingId.value = null;
  }
};

const openEditWarehouse = (w) => {
  clearMessages();
  editingWarehouseId.value = w.id;
  Object.assign(editWarehouseForm, { name: w.name || "", transit_target_warehouse_id: w.transit_target_warehouse_id || null });
};

const saveEditWarehouse = async () => {
  if (!editingWarehouseId.value) return;
  clearMessages();
  saving.value = true;
  try {
    const body = { name: editWarehouseForm.name.trim() };
    if (editWarehouseForm.transit_target_warehouse_id) body.transit_target_warehouse_id = editWarehouseForm.transit_target_warehouse_id;
    const res = await apiFetch(`/api/warehouses/${editingWarehouseId.value}`, { method: "PATCH", body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await extractError(res));
    editingWarehouseId.value = null;
    successMessage.value = "Almacén actualizado.";
    await loadAll();
  } catch (error) {
    errorMessage.value = error?.message || String(error);
  } finally {
    saving.value = false;
  }
};

onMounted(loadAll);
</script>
