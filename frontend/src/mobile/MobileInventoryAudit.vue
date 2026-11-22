<template>
  <div class="px-5 pt-4 pb-36">
    <!-- 流程说明 -->
    <div class="rounded-2xl border border-accent/20 bg-accent/5 p-4">
      <div class="flex items-start gap-3">
        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <ClipboardCheck :size="18" />
        </div>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-black text-primary">{{ $tv("Conteo por lote") }}</p>
          <p class="mt-1 text-[11px] leading-relaxed text-secondary">
            {{ $tv("Escanea o busca productos, registra la cantidad real y revisa las diferencias antes de enviar. El inventario no cambia hasta que confirmes.") }}
          </p>
        </div>
      </div>
      <div class="mt-3 grid grid-cols-3 gap-2">
        <div class="rounded-xl border border-line bg-surface px-3 py-2 text-center">
          <p class="font-mono text-lg font-black text-primary">{{ auditItems.length }}</p>
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ $tv("Productos") }}</p>
        </div>
        <div class="rounded-xl border border-line bg-surface px-3 py-2 text-center">
          <p class="font-mono text-lg font-black text-primary">{{ auditedCount }}</p>
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ $tv("Contados") }}</p>
        </div>
        <div class="rounded-xl border px-3 py-2 text-center" :class="differenceCount ? 'border-warning/30 bg-warning/5' : 'border-line bg-surface'">
          <p class="font-mono text-lg font-black" :class="differenceCount ? 'text-warning' : 'text-success'">{{ differenceCount }}</p>
          <p class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ $tv("Diferencias") }}</p>
        </div>
      </div>
    </div>

    <!-- 扫码 / 搜索 -->
    <div class="mt-4 flex items-center gap-2">
      <div class="relative min-w-0 flex-1">
        <Search :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          v-model="search"
          type="search"
          :placeholder="$tv('Escanea o busca por OEM o nombre...')"
          class="w-full rounded-xl border border-line bg-surface py-3 pl-10 pr-10 text-sm outline-none shadow-sm"
          @input="onSearchInput"
        />
        <button
          v-if="search"
          type="button"
          class="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-surface-muted p-1.5 text-muted active:scale-90"
          @click="clearSearch"
        >
          <X :size="14" />
        </button>
      </div>
      <button
        type="button"
        class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-accent text-white shadow-md shadow-accent/20 active:scale-95"
        :aria-label="$tv('Escanear producto')"
        @click="showScanner = true"
      >
        <ScanLine :size="22" />
      </button>
    </div>

    <!-- 搜索结果 -->
    <div v-if="isSearching" class="mt-4 flex items-center justify-center gap-2 py-6 text-xs text-muted">
      <div class="h-5 w-5 animate-spin rounded-full border-2 border-accent/30 border-t-accent"></div>
      {{ $tv("Buscando...") }}
    </div>
    <div v-else-if="search.trim() && searchResults.length === 0" class="mt-4 rounded-xl border border-line bg-surface p-5 text-center text-xs text-muted">
      {{ $tv("No encontramos productos para esa búsqueda.") }}
    </div>
    <div v-else-if="search.trim()" class="mt-4 space-y-2">
      <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Resultados") }}</p>
      <button
        v-for="part in searchResults.slice(0, 12)"
        :key="part.id"
        type="button"
        class="flex w-full items-center gap-3 rounded-xl border bg-surface p-3 text-left shadow-sm transition-all active:scale-[0.99]"
        :class="isInAudit(part.id) ? 'border-success/30' : 'border-line'"
        @click="addPart(part)"
      >
        <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
          <Package :size="16" />
        </div>
        <div class="min-w-0 flex-1">
          <p class="truncate text-sm font-bold text-primary">{{ part.name }}</p>
          <p class="truncate font-mono text-[10px] text-muted">{{ part.oem }} · {{ $tv("Sistema") }}: {{ part.stock }}</p>
        </div>
        <span
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg"
          :class="isInAudit(part.id) ? 'bg-success/10 text-success' : 'bg-accent/10 text-accent'"
        >
          <Check v-if="isInAudit(part.id)" :size="16" />
          <Plus v-else :size="16" />
        </span>
      </button>
    </div>

    <!-- 草稿列表 -->
    <div v-if="auditItems.length > 0" class="mt-5">
      <div class="mb-2 flex items-center justify-between">
        <div>
          <h3 class="text-sm font-black text-primary">{{ $tv("Productos en el conteo") }}</h3>
          <p class="mt-0.5 text-[10px] text-muted">{{ $tv("Se guarda como borrador en este dispositivo.") }}</p>
        </div>
        <button type="button" class="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[10px] font-bold text-muted active:scale-95" @click="clearAudit">
          {{ $tv("Limpiar") }}
        </button>
      </div>

      <div class="space-y-2">
        <article
          v-for="item in auditItems"
          :key="item.id"
          class="rounded-2xl border bg-surface p-3 shadow-sm"
          :class="diffOf(item) ? 'border-warning/30' : 'border-line'"
        >
          <div class="flex items-start gap-3">
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-bold text-primary">{{ item.name }}</p>
              <p class="truncate font-mono text-[10px] text-muted">{{ item.oem }}<span v-if="item.brand"> · {{ item.brand }}</span></p>
              <p class="mt-1 text-[10px] font-semibold text-secondary">
                {{ $tv("Existencia en sistema") }}: <span class="font-mono font-black text-primary">{{ item.stock }}</span>
              </p>
            </div>
            <button type="button" class="rounded-full p-1.5 text-muted active:bg-surface-muted" :aria-label="$tv('Quitar del conteo')" @click="removePart(item.id)">
              <Trash2 :size="15" />
            </button>
          </div>

          <div class="mt-3 flex items-center gap-2">
            <label class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Cantidad real") }}</label>
            <div class="ml-auto flex items-center gap-2">
              <input
                :value="item.actual"
                type="number"
                inputmode="numeric"
                min="0"
                step="1"
                :placeholder="$tv('Real')"
                class="w-24 rounded-xl border border-line bg-surface-raised px-3 py-2 text-center font-mono text-base font-black text-primary outline-none focus:border-accent"
                @input="setActual(item, $event.target.value)"
              />
              <span
                v-if="item.actual !== null && item.actual !== undefined && diffOf(item) !== null"
                class="min-w-[52px] rounded-lg px-2 py-1.5 text-center font-mono text-xs font-black"
                :class="diffOf(item) === 0 ? 'bg-success/10 text-success' : diffOf(item) > 0 ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'"
              >
                {{ diffOf(item) > 0 ? '+' : '' }}{{ diffOf(item) }}
              </span>
            </div>
          </div>
        </article>
      </div>
    </div>

    <!-- 空态 -->
    <div v-else-if="!search.trim() && !isSearching" class="mt-8 rounded-2xl border border-dashed border-line bg-surface p-8 text-center">
      <div class="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-accent/10 text-accent">
        <ScanLine :size="26" />
      </div>
      <p class="mt-3 text-sm font-bold text-primary">{{ $tv("Comienza escaneando un producto") }}</p>
      <p class="mt-1 text-xs leading-relaxed text-muted">{{ $tv("También puedes buscarlo por OEM o nombre. Revisa el conteo completo antes de enviarlo.") }}</p>
    </div>

    <!-- 底部提交条 -->
    <div
      v-if="auditItems.length > 0"
      class="fixed inset-x-0 bottom-[calc(68px+env(safe-area-inset-bottom))] z-30 border-t border-line bg-surface/95 px-5 py-3 shadow-[0_-8px_24px_rgba(15,23,42,0.08)] backdrop-blur-xl"
    >
      <div class="flex items-center gap-3">
        <div class="min-w-0 flex-1">
          <p class="text-[10px] font-bold text-muted">{{ $tv("Borrador del conteo") }}</p>
          <p class="mt-0.5 truncate text-xs font-black text-primary">
            {{ auditedCount }}/{{ auditItems.length }} {{ $tv("contados") }}
            <span v-if="differenceCount" class="text-warning">· {{ differenceCount }} {{ $tv("diferencias") }}</span>
            <span v-else-if="auditedCount === auditItems.length" class="text-success">· {{ $tv("sin diferencias") }}</span>
          </p>
        </div>
        <button
          type="button"
          class="flex shrink-0 items-center gap-1.5 rounded-xl bg-accent px-4 py-2.5 text-xs font-black text-white shadow-md shadow-accent/20 active:scale-95 disabled:opacity-40"
          :disabled="auditedCount === 0"
          @click="openReview"
        >
          {{ $tv("Revisar y enviar") }}
          <ChevronRight :size="15" />
        </button>
      </div>
    </div>

    <!-- 复核弹层 -->
    <Teleport to="body">
      <div v-if="showReview" class="fixed inset-0 z-[120] flex items-end bg-black/45 backdrop-blur-[2px]" @click.self="showReview = false">
        <div class="flex max-h-[88dvh] w-full flex-col rounded-t-3xl border-t border-line bg-surface-raised shadow-2xl">
          <div class="flex shrink-0 items-center justify-between border-b border-line px-5 py-4">
            <div>
              <h2 class="text-base font-black text-primary">{{ $tv("Revisar el conteo") }}</h2>
              <p class="mt-0.5 text-[10px] text-muted">{{ $tv("Solo se ajustarán los productos con diferencias.") }}</p>
            </div>
            <button type="button" class="rounded-full p-2 text-muted active:bg-surface-muted" @click="showReview = false">
              <X :size="18" />
            </button>
          </div>

          <div class="min-h-0 flex-1 overflow-y-auto px-5 py-4">
            <div v-if="differenceItems.length === 0" class="rounded-2xl border border-success/25 bg-success/5 p-4 text-center">
              <Check :size="26" class="mx-auto text-success" />
              <p class="mt-2 text-sm font-black text-success">{{ $tv("Todo coincide") }}</p>
              <p class="mt-1 text-[11px] text-secondary">{{ $tv("Puedes cerrar el conteo sin ajustar el inventario.") }}</p>
            </div>

            <div v-else class="space-y-2">
              <div
                v-for="item in differenceItems"
                :key="item.id"
                class="rounded-xl border border-line bg-surface p-3"
              >
                <div class="flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <p class="truncate text-xs font-bold text-primary">{{ item.name }}</p>
                    <p class="truncate font-mono text-[10px] text-muted">{{ item.oem }}</p>
                  </div>
                  <span class="shrink-0 rounded-lg px-2 py-1 font-mono text-xs font-black" :class="diffOf(item) > 0 ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'">
                    {{ diffOf(item) > 0 ? '+' : '' }}{{ diffOf(item) }}
                  </span>
                </div>
                <p class="mt-2 text-[10px] text-secondary">
                  {{ $tv("Sistema") }} <span class="font-mono font-black">{{ item.stock }}</span>
                  →
                  {{ $tv("Real") }} <span class="font-mono font-black">{{ item.actual }}</span>
                </p>
              </div>
            </div>

            <div class="mt-4">
              <label class="text-[11px] font-bold text-primary">
                {{ $tv("Motivo del conteo") }}
                <span v-if="differenceCount" class="text-danger">*</span>
              </label>
              <textarea
                v-model="reason"
                rows="3"
                :placeholder="$tv('Ej: mercancía dañada, error de recepción, diferencia detectada en estantería...')"
                class="mt-2 w-full resize-none rounded-xl border border-line bg-surface px-3 py-2.5 text-xs outline-none focus:border-accent"
              ></textarea>
              <p class="mt-1 text-[10px] leading-relaxed text-muted">
                {{ $tv("Quedará registrado en el historial de inventario junto a tu usuario.") }}
              </p>
            </div>
          </div>

          <div class="shrink-0 border-t border-line bg-surface px-5 pb-[calc(16px+env(safe-area-inset-bottom))] pt-3">
            <div class="flex gap-2">
              <button type="button" class="flex-1 rounded-xl border border-line bg-surface px-4 py-3 text-xs font-bold text-secondary active:scale-95" @click="showReview = false">
                {{ $tv("Seguir contando") }}
              </button>
              <button
                type="button"
                class="flex flex-[1.3] items-center justify-center gap-1.5 rounded-xl bg-accent px-4 py-3 text-xs font-black text-white shadow-md shadow-accent/20 active:scale-95 disabled:opacity-40"
                :disabled="isSubmitting"
                @click="submitAudit"
              >
                <div v-if="isSubmitting" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"></div>
                <ClipboardCheck v-else :size="15" />
                {{ isSubmitting ? $tv("Enviando...") : differenceCount ? $tv("Confirmar ajuste") : $tv("Cerrar conteo") }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <MobileScannerModal
      :visible="showScanner"
      mode="single"
      @close="showScanner = false"
      @scan-success="handleScan"
    />
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from "vue";
import { Check, ChevronRight, ClipboardCheck, Package, Plus, ScanLine, Search, Trash2, X } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { localize, localizeReactive } from "../composables/useI18n";
import { useAuth } from "../composables/useAuth";
import { useNotifications } from "../composables/useNotifications";
import MobileScannerModal from "./MobileScannerModal.vue";

const emit = defineEmits(["completed"]);

const labels = localizeReactive({
  noPermission: "No tienes permiso para ajustar inventario.",
  negative: "La cantidad real no puede ser negativa.",
  requiredReason: "Indica el motivo del conteo.",
  saved: "Conteo enviado",
  savedDetail: "Ajustados: {changed}. Sin diferencia: {unchanged}.",
  duplicate: "Este producto ya está en el conteo.",
  notFound: "No encontramos ese producto.",
  multiple: "Hay varios productos parecidos. Selecciona el correcto.",
  clearConfirm: "¿Vaciar el conteo en borrador?",
});

const { currentUserObj } = useAuth();
const { showToast } = useNotifications();

const search = ref("");
const searchResults = ref([]);
const isSearching = ref(false);
const showScanner = ref(false);
const auditItems = ref([]);
const reason = ref("");
const showReview = ref(false);
const isSubmitting = ref(false);
const draftReady = ref(false);
const draftKey = computed(() => `tos_mobile_inventory_audit_v1:${currentUserObj.value?.username || "anon"}`);

let searchTimer = null;

const auditedCount = computed(() =>
  auditItems.value.filter((item) => item.actual !== null && item.actual !== undefined).length
);
const differenceItems = computed(() =>
  auditItems.value.filter((item) => diffOf(item) !== null && diffOf(item) !== 0)
);
const differenceCount = computed(() => differenceItems.value.length);

const diffOf = (item) => {
  if (item.actual === null || item.actual === undefined) return null;
  return Number(item.actual) - Number(item.stock);
};

const isInAudit = (id) => auditItems.value.some((item) => item.id === id);

const persistDraft = () => {
  if (!draftReady.value) return;
  try {
    localStorage.setItem(
      draftKey.value,
      JSON.stringify({
        items: auditItems.value,
        reason: reason.value,
        updatedAt: new Date().toISOString(),
      }),
    );
  } catch {
    // 隐私模式下 localStorage 不可用，保留内存草稿即可。
  }
};

const loadDraft = () => {
  draftReady.value = false;
  auditItems.value = [];
  reason.value = "";
  try {
    const raw = localStorage.getItem(draftKey.value);
    const parsed = raw ? JSON.parse(raw) : null;
    if (Array.isArray(parsed?.items)) {
      auditItems.value = parsed.items
        .filter((item) => item && Number.isFinite(Number(item.id)) && Number.isFinite(Number(item.stock)))
        .map((item) => ({
          id: Number(item.id),
          oem: item.oem || "",
          name: item.name || "",
          brand: item.brand || "",
          stock: Number(item.stock),
          actual: item.actual === null || item.actual === undefined || item.actual === "" ? null : Math.max(0, Number(item.actual)),
        }));
    }
    reason.value = typeof parsed?.reason === "string" ? parsed.reason : "";
  } catch {
    // 草稿损坏直接丢弃，不影响新盘点。
  } finally {
    draftReady.value = true;
  }
};

watch(draftKey, loadDraft, { immediate: true });
watch([auditItems, reason], persistDraft, { deep: true });

const clearSearch = () => {
  search.value = "";
  searchResults.value = [];
  isSearching.value = false;
};

const runSearch = async () => {
  const term = search.value.trim();
  if (!term) {
    searchResults.value = [];
    isSearching.value = false;
    return;
  }
  isSearching.value = true;
  try {
    const res = await apiFetch(`/api/parts/search?q=${encodeURIComponent(term)}`);
    if (res.ok) {
      searchResults.value = await res.json();
    } else {
      searchResults.value = [];
    }
  } catch {
    searchResults.value = [];
  } finally {
    isSearching.value = false;
  }
};

const onSearchInput = () => {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(runSearch, 350);
};

const addPart = (part) => {
  if (!part?.id) return;
  if (isInAudit(part.id)) {
    showToast(labels.duplicate, "info");
    clearSearch();
    return;
  }
  auditItems.value.push({
    id: Number(part.id),
    oem: part.oem || "",
    name: part.name || "",
    brand: part.brand || "",
    stock: Number(part.stock || 0),
    actual: null,
  });
  clearSearch();
};

const removePart = (id) => {
  auditItems.value = auditItems.value.filter((item) => item.id !== id);
};

const setActual = (item, value) => {
  if (value === "") {
    item.actual = null;
    return;
  }
  const next = Number(value);
  item.actual = Number.isFinite(next) ? Math.max(0, Math.trunc(next)) : null;
};

const clearAudit = () => {
  if (!auditItems.value.length) return;
  if (!window.confirm(labels.clearConfirm)) return;
  auditItems.value = [];
  reason.value = "";
  showReview.value = false;
};

const handleScan = async (code) => {
  showScanner.value = false;
  const value = String(code || "").trim();
  if (!value) return;
  search.value = value;
  await runSearch();
  const exact = searchResults.value.find(
    (part) => String(part.barcode || "") === value || String(part.oem || "") === value,
  );
  if (exact) {
    addPart(exact);
  } else if (searchResults.value.length === 1) {
    addPart(searchResults.value[0]);
  } else if (searchResults.value.length > 1) {
    showToast(labels.multiple, "info");
  } else {
    showToast(`${labels.notFound} ${value}`, "warning");
  }
};

const openReview = () => {
  if (auditedCount.value === 0) return;
  showReview.value = true;
};

const submitAudit = async () => {
  if (isSubmitting.value) return;
  const counted = auditItems.value.filter(
    (item) => item.actual !== null && item.actual !== undefined,
  );
  if (!counted.length) return;
  if (differenceCount.value > 0 && !reason.value.trim()) {
    showToast(labels.requiredReason, "error");
    return;
  }

  isSubmitting.value = true;
  try {
    const res = await apiFetch("/api/inventory/audit", {
      method: "POST",
      body: JSON.stringify({
        items: counted.map((item) => ({
          part_id: item.id,
          actual_stock: Number(item.actual),
          reason: reason.value.trim(),
        })),
        reason: reason.value.trim(),
      }),
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(
      `${labels.saved}: ${labels.savedDetail
        .replace("{changed}", payload.changed_count ?? differenceCount.value)
        .replace("{unchanged}", payload.unchanged_count ?? counted.length - differenceCount.value)}`,
      "success",
    );
    auditItems.value = [];
    reason.value = "";
    showReview.value = false;
    emit("completed");
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    isSubmitting.value = false;
  }
};

onUnmounted(() => {
  if (searchTimer) clearTimeout(searchTimer);
});
</script>
