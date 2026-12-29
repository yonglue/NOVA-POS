<template>
  <MobileBottomSheet :open="open" :title="$tv('Tiendas y almacenes')" body-class="px-4 py-3" @close="$emit('close')">
    <div class="space-y-3" data-testid="mobile-stores-sheet">
      <div v-if="error" class="rounded-xl border border-danger/30 bg-danger/5 p-3 text-xs font-semibold text-danger">
        {{ error }}
        <MobileButton variant="ghost" size="sm" class="mt-1" @click="load">{{ $tv("Reintentar") }}</MobileButton>
      </div>

      <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="flex items-center justify-between border-b border-line/60 px-3 py-2">
          <h3 class="text-[13px] font-black text-primary">{{ $tv("Tiendas") }}</h3>
          <MobileButton variant="ghost" size="sm" :icon="Plus" @click="storeFormOpen = !storeFormOpen">
            {{ $tv("Nueva tienda") }}
          </MobileButton>
        </div>
        <div v-if="storeFormOpen" class="space-y-2 border-b border-line/60 p-3">
          <div class="grid grid-cols-2 gap-2">
            <input v-model.trim="storeForm.code" class="h-10 rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Código')" />
            <input v-model.trim="storeForm.name" class="h-10 rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Nombre')" />
          </div>
          <input v-model.trim="storeForm.rif" class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs" placeholder="RIF" />
          <input v-model.trim="storeForm.address" class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Dirección')" />
          <input v-model.trim="storeForm.phone" class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Teléfono')" />
          <MobileButton variant="primary" size="sm" block :loading="saving" :disabled="!storeForm.code || !storeForm.name" @click="createStore">
            {{ $tv("Guardar") }}
          </MobileButton>
        </div>
        <MobileEmpty v-if="!stores.length" :text="$tv('Sin datos')" class="!py-6" />
        <div v-for="store in stores" :key="store.id" class="border-b border-line/50 px-3 py-2.5 last:border-0">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0 flex-1">
              <p class="truncate text-xs font-bold text-primary"><span class="font-mono text-accent">{{ store.code }}</span> · {{ store.name }}</p>
              <p class="mt-0.5 truncate font-mono text-[10px] text-muted">
                {{ store.rif || "—" }} · {{ store.default_warehouse_code || "—" }} · {{ store.ledger_code || "—" }}
              </p>
            </div>
            <MobileButton
              v-if="String(store.id) !== String(activeStoreId)"
              variant="secondary"
              size="sm"
              @click="switchStore(store)"
            >
              {{ $tv("Usar") }}
            </MobileButton>
            <MobileBadge v-else tone="success">{{ $tv("En uso") }}</MobileBadge>
          </div>
        </div>
      </section>

      <section class="overflow-hidden rounded-xl border border-line bg-surface shadow-sm">
        <div class="flex items-center justify-between border-b border-line/60 px-3 py-2">
          <h3 class="text-[13px] font-black text-primary">{{ $tv("Almacenes") }}</h3>
          <MobileButton variant="ghost" size="sm" :icon="Plus" @click="warehouseFormOpen = !warehouseFormOpen">
            {{ $tv("Nuevo almacén") }}
          </MobileButton>
        </div>
        <div v-if="warehouseFormOpen" class="space-y-2 border-b border-line/60 p-3">
          <div class="grid grid-cols-2 gap-2">
            <input v-model.trim="warehouseForm.code" class="h-10 rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Código')" />
            <select v-model="warehouseForm.kind" class="h-10 rounded-xl border border-line bg-surface px-2 text-xs">
              <option value="STORE">{{ $tv("Tienda") }}</option>
              <option value="HQ">{{ $tv("Casa matriz") }}</option>
              <option value="REGION">{{ $tv("Región") }}</option>
            </select>
          </div>
          <input v-model.trim="warehouseForm.name" class="h-10 w-full rounded-xl border border-line bg-surface px-3 text-xs" :placeholder="$tv('Nombre')" />
          <MobileButton variant="primary" size="sm" block :loading="saving" :disabled="!warehouseForm.code || !warehouseForm.name" @click="createWarehouse">
            {{ $tv("Guardar") }}
          </MobileButton>
        </div>
        <MobileEmpty v-if="!warehouses.length" :text="$tv('Sin datos')" class="!py-6" />
        <div v-for="w in warehouses" :key="w.id" class="flex items-center justify-between gap-2 border-b border-line/50 px-3 py-2 last:border-0">
          <div class="min-w-0">
            <p class="truncate text-xs font-bold text-primary"><span class="font-mono text-accent">{{ w.code }}</span> · {{ w.name }}</p>
            <p class="text-[10px] text-muted">{{ kindLabel(w.kind) }}<template v-if="w.bound_store_code"> · {{ w.bound_store_code }}</template></p>
          </div>
          <MobileBadge :tone="w.is_active ? 'success' : 'neutral'">{{ w.is_active ? $tv("Activo") : $tv("Inactivo") }}</MobileBadge>
        </div>
      </section>
    </div>
  </MobileBottomSheet>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Plus } from "lucide-vue-next";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import { apiFetch, getActiveStoreSelection, readApiError } from "../utils/api";
import { applyStoreSelection, refreshStoreContext } from "../composables/useStoreContext";
import { localize } from "../composables/useI18n";

const props = defineProps({ open: { type: Boolean, default: false } });
defineEmits(["close"]);

const stores = ref([]);
const warehouses = ref([]);
const activeStoreId = ref(getActiveStoreSelection());
const error = ref("");
const saving = ref(false);
const storeFormOpen = ref(false);
const warehouseFormOpen = ref(false);
const storeForm = reactive({ code: "", name: "", rif: "", address: "", phone: "" });
const warehouseForm = reactive({ code: "", name: "", kind: "STORE" });
function kindLabel(kind) {
  const map = { HQ: "Casa matriz", REGION: "Región", STORE: "Tienda", TRANSIT: "En tránsito" };
  return localize(map[kind] || kind || "—");
}

async function load() {
  error.value = "";
  activeStoreId.value = getActiveStoreSelection();
  try {
    const [sr, wr] = await Promise.all([
      apiFetch("/api/stores?include_inactive=true"),
      apiFetch("/api/warehouses?include_inactive=true"),
    ]);
    if (!sr.ok) throw new Error(await readApiError(sr));
    if (!wr.ok) throw new Error(await readApiError(wr));
    const sd = await sr.json();
    const wd = await wr.json();
    stores.value = sd.items || sd || [];
    warehouses.value = wd.items || wd || [];
  } catch (e) {
    error.value = String(e?.message || e);
  }
}

async function createStore() {
  if (saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const res = await apiFetch("/api/stores", {
      method: "POST",
      body: JSON.stringify({
        code: storeForm.code,
        name: storeForm.name,
        rif: storeForm.rif,
        address: storeForm.address,
        phone: storeForm.phone,
      }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    storeForm.code = ""; storeForm.name = ""; storeForm.rif = ""; storeForm.address = ""; storeForm.phone = "";
    storeFormOpen.value = false;
    await load();
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

async function createWarehouse() {
  if (saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const res = await apiFetch("/api/warehouses", {
      method: "POST",
      body: JSON.stringify({ code: warehouseForm.code, name: warehouseForm.name, kind: warehouseForm.kind }),
    });
    if (!res.ok) throw new Error(await readApiError(res));
    warehouseForm.code = ""; warehouseForm.name = ""; warehouseForm.kind = "STORE";
    warehouseFormOpen.value = false;
    await load();
  } catch (e) {
    error.value = String(e?.message || e);
  } finally {
    saving.value = false;
  }
}

function switchStore(store) {
  applyStoreSelection(store.id);
  activeStoreId.value = String(store.id);
  refreshStoreContext(true);
}

watch(
  () => props.open,
  (open) => {
    if (open) load();
  },
);
</script>