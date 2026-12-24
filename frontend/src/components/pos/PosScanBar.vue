<template>
  <div
    data-testid="pos-scan-bar"
    class="shrink-0 flex h-[52px] items-center gap-3 rounded-xl border px-3 transition-colors"
    :class="status?.status === 'error'
      ? 'border-danger/35 bg-danger/5'
      : status?.status === 'ok'
        ? 'border-success/30 bg-success/5'
        : 'border-line bg-surface'"
  >
    <div class="relative flex min-w-0 flex-[0_1_420px] items-center gap-2">
      <div
        class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg"
        :class="status?.status === 'error' ? 'bg-danger/10 text-danger' : status?.status === 'ok' ? 'bg-success/10 text-success' : 'bg-surface-muted text-muted'"
      >
        <ScanBarcode :size="18" />
      </div>
      <div class="relative min-w-0 flex-1">
        <input
          ref="inputRef"
          v-model="query"
          data-testid="pos-scan-input"
          type="text"
          autocomplete="off"
          spellcheck="false"
          :placeholder="$tv('Escanee o busque código...')"
          class="h-9 w-full rounded-lg border border-line bg-surface pl-3 pr-14 text-[14px] font-bold text-primary outline-none placeholder:font-semibold placeholder:text-muted focus:border-accent"
          @input="handleInput"
          @focus="handleFocus"
          @blur="handleBlur"
          @keydown="handleKeydown"
        />
        <!-- F2 只是提示：真正的 F2 聚焦由页面级 useListKeyboardNav 绑定到这里的输入框 -->
        <span class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 rounded border border-line bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] font-bold text-muted">
          F2
        </span>
      </div>
    </div>

    <div class="h-7 w-px shrink-0 bg-line/70" />

    <div class="flex min-w-0 flex-1 items-center gap-2 text-[12px]" role="status" aria-live="polite">
      <template v-if="status?.status === 'error'">
        <span class="shrink-0 font-black uppercase tracking-wider text-danger">{{ $tv("Error") }}</span>
        <span class="max-w-[160px] shrink-0 truncate font-mono font-bold text-primary">{{ status.code || "—" }}</span>
        <span class="min-w-0 truncate font-semibold text-danger">{{ status.message }}</span>
      </template>
      <template v-else-if="status">
        <span class="shrink-0 font-black uppercase tracking-wider text-success">{{ $tv("Último") }}</span>
        <span class="max-w-[170px] shrink-0 truncate font-mono font-bold text-primary">{{ status.code || "—" }}</span>
        <span class="min-w-0 truncate font-semibold text-secondary">{{ status.name }}</span>
        <span class="shrink-0 rounded-md bg-success/10 px-1.5 py-0.5 font-mono font-black text-success">×{{ status.quantity || 1 }}</span>
      </template>
      <template v-else>
        <span class="truncate font-semibold text-muted">{{ $tv("Escanee el código · F2 buscar · F9 cobrar") }}</span>
      </template>
    </div>

    <div class="hidden shrink-0 items-center gap-2 text-[10px] font-bold text-muted xl:flex">
      <span class="rounded-md border border-line bg-surface-muted px-1.5 py-0.5 font-mono">↑↓</span>
      <span>{{ $tv("Seleccionar") }}</span>
      <span class="rounded-md border border-line bg-surface-muted px-1.5 py-0.5 font-mono">+/−</span>
      <span>{{ $tv("Cantidad") }}</span>
    </div>

    <Teleport to="body">
      <div
        v-if="open && query.trim()"
        ref="dropdownRef"
        data-testid="pos-scan-results"
        class="fixed z-[95] max-h-[320px] overflow-y-auto rounded-xl border border-line bg-surface shadow-2xl custom-scrollbar"
        :style="dropdownStyle"
      >
        <button
          v-for="(part, index) in results"
          :key="part.id ?? `${part.code}-${index}`"
          type="button"
          :data-active="index === activeIndex"
          class="flex min-h-[52px] w-full items-center justify-between gap-4 border-b border-line/40 px-3 py-1.5 text-left transition-colors last:border-b-0"
          :class="index === activeIndex ? 'bg-accent/10' : 'hover:bg-accent/5'"
          @mousedown.prevent
          @click="choose(part)"
          @mouseenter="activeIndex = index"
        >
          <span class="min-w-0">
            <span class="block font-mono font-bold text-[12px] text-primary">{{ part.code }}</span>
            <span class="mt-0.5 block text-[14px] font-semibold leading-snug text-secondary line-clamp-2">{{ part.name }}</span>
          </span>
          <span class="shrink-0 text-right">
            <span class="block font-mono text-[12px] font-bold text-primary tabular-nums">{{ formatMoney(part.price) }}</span>
            <span class="mt-0.5 block text-[11px] font-bold" :class="Number(part.stock) > 0 ? 'text-muted' : 'text-danger'">
              Stock {{ part.stock ?? 0 }}
            </span>
          </span>
        </button>
        <div v-if="!results.length" class="px-3 py-3 text-xs font-semibold text-muted">
          {{ $tv("Sin resultados") }}
        </div>
        <div class="border-t border-line/40 p-1.5">
          <button
            type="button"
            data-testid="pos-open-bulk-create"
            class="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-bold text-accent transition-colors hover:bg-accent/10"
            @mousedown.prevent
            @click="openBulkCreate"
          >
            <PackagePlus :size="15" class="shrink-0" />
            <span class="min-w-0 flex-1 truncate">
              {{ $tv("¿No está en la lista? Crear producto en lote") }}
              <span v-if="query.trim()" class="font-mono text-[10px] font-semibold text-muted">“{{ query.trim() }}”</span>
            </span>
          </button>
        </div>
        <div class="border-t border-line/40 bg-surface-raised/60 px-3 py-1.5 text-[10px] font-semibold text-muted">
          ↑↓ {{ $tv("Seleccionar") }} · Enter {{ $tv("Agregar") }}
        </div>
      </div>
    </Teleport>

    <BulkCreateProductsModal
      v-model:visible="bulkCreateVisible"
      :existing-parts="partsList"
      :initial-rows="bulkCreateInitialRows"
      :context="bulkCreateContext"
      :source-name="$tv('Producto faltante de la venta')"
      @created="handleBulkCreated"
    />
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { PackagePlus, ScanBarcode } from "lucide-vue-next";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../../utils/searchUtils";
import { formatMoney } from "../../utils/money";
import BulkCreateProductsModal from "../parts/BulkCreateProductsModal.vue";
import { useInventory } from "../../composables/useInventory";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
  status: { type: Object, default: null },
  autofocus: { type: Boolean, default: true },
});

const emit = defineEmits([
  "add-part",
  "not-found",
  "move-selection",
  "adjust-qty",
  "products-created",
]);

const { fetchParts } = useInventory();
const bulkCreateVisible = ref(false);
const bulkCreateInitialRows = ref([]);
const bulkCreateContext = ref(null);

const openBulkCreate = () => {
  const text = query.value.trim();
  const looksLikeCode = text.length >= 3 && !text.includes(" ");
  bulkCreateInitialRows.value = text
    ? [looksLikeCode ? { code: text, name: "", brand: "GENERAL" } : { code: "", name: text, brand: "GENERAL" }]
    : [];
  bulkCreateContext.value = {
    title: localize("Crear producto desde la venta"),
    subtitle: localize("El producto se guarda en Inventario con stock 0. Podrás comprarlo o recibirlo antes de venderlo."),
    badge: text ? localize("Búsqueda actual") : null,
  };
  open.value = false;
  bulkCreateVisible.value = true;
};

const handleBulkCreated = async (created = []) => {
  emit("products-created", created);
  const list = (created || []).filter(Boolean);
  if (!list.length) return;
  try {
    await fetchParts();
  } catch (err) {
    console.warn("fetchParts tras crear producto falló:", err);
  }
  const first = list[0];
  query.value = first.code || query.value;
  updateDropdownPosition();
  open.value = true;
  nextTick(() => inputRef.value?.focus?.());
};

const inputRef = ref(null);
const dropdownRef = ref(null);
const query = ref("");
const activeIndex = ref(0);
const open = ref(false);
const dropdownPos = ref({ top: "0px", left: "0px", width: "680px" });

const normalizeCode = (value) => String(value || "").trim().toUpperCase();

const exactIndex = computed(() => {
  const index = new Map();
  for (const part of props.partsList || []) {
    for (const key of [part?.code]) {
      const normalized = normalizeCode(key);
      if (normalized && !index.has(normalized)) index.set(normalized, part);
    }
  }
  return index;
});

const results = computed(() => {
  const text = query.value.trim();
  if (!text) return [];
  const exact = exactIndex.value.get(normalizeCode(text));
  const matches = filterBySmartSearch(
    props.partsList,
    text,
    PRODUCT_SEARCH_FIELDS,
    8,
  );
  return exact && !matches.some((part) => part.id === exact.id || part.code === exact.code)
    ? [exact, ...matches].slice(0, 8)
    : matches;
});

const dropdownStyle = computed(() => ({
  top: dropdownPos.value.top,
  left: dropdownPos.value.left,
  width: dropdownPos.value.width,
}));

watch(results, () => {
  activeIndex.value = 0;
});

// 方向键移动时把高亮项滚进可视区，否则 8 条结果越界后看不出选中变化
const scrollActiveIntoView = () => {
  nextTick(() => {
    dropdownRef.value
      ?.querySelector('[data-active="true"]')
      ?.scrollIntoView({ block: "nearest" });
  });
};
watch(activeIndex, () => {
  if (open.value) scrollActiveIntoView();
});

const updateDropdownPosition = () => {
  const rect = inputRef.value?.getBoundingClientRect?.();
  if (!rect) return;
  const width = Math.min(Math.max(rect.width, 680), 880, window.innerWidth - 24);
  const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
  let top = rect.bottom + 6;
  if (top + 320 > window.innerHeight) top = Math.max(12, rect.top - 326);
  dropdownPos.value = {
    top: `${top}px`,
    left: `${left}px`,
    width: `${width}px`,
  };
};

const handleFocus = () => {
  updateDropdownPosition();
  open.value = Boolean(query.value.trim());
};

const handleBlur = () => {
  setTimeout(() => {
    open.value = false;
  }, 120);
};

const handleInput = () => {
  updateDropdownPosition();
  open.value = true;
};

const clearQuery = () => {
  query.value = "";
  open.value = false;
  activeIndex.value = 0;
};

const focus = () => {
  nextTick(() => inputRef.value?.focus?.());
};

const choose = (part) => {
  if (!part) return;
  const text = query.value.trim();
  const code = exactIndex.value.has(normalizeCode(text))
    ? text
    : (part.code || text);
  emit("add-part", { part, code });
  clearQuery();
  focus();
};

const handleKeydown = (event) => {
  if (event.isComposing) return;

  if (event.key === "ArrowUp" || event.key === "ArrowDown") {
    event.preventDefault();
    event.stopPropagation();
    if (!query.value.trim()) {
      emit("move-selection", event.key === "ArrowUp" ? -1 : 1);
      return;
    }
    if (!results.value.length) {
      // 有残留字符但无匹配时，别把方向键吞掉，直接翻购物车
      emit("move-selection", event.key === "ArrowUp" ? -1 : 1);
      return;
    }
    open.value = true;
    const step = event.key === "ArrowDown" ? 1 : -1;
    activeIndex.value =
      (activeIndex.value + step + results.value.length) % results.value.length;
    scrollActiveIntoView();
    return;
  }

  if (event.key === "+" || event.key === "-") {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (query.value.trim()) return;
    event.preventDefault();
    event.stopPropagation();
    emit("adjust-qty", event.key === "+" ? 1 : -1);
    return;
  }

  if (event.key === "Enter") {
    event.preventDefault();
    event.stopPropagation();
    const code = query.value.trim();
    if (!code) return;
    const part = exactIndex.value.get(normalizeCode(code)) || results.value[activeIndex.value] || results.value[0];
    if (part) {
      choose(part);
      return;
    }
    if (code.length >= 4) {
      emit("not-found", code);
      clearQuery();
      focus();
    }
    return;
  }

  if (event.key === "Escape") {
    if (query.value.trim()) {
      event.preventDefault();
      event.stopPropagation();
      clearQuery();
    }
  }
};

onMounted(() => {
  if (props.autofocus) focus();
});

defineExpose({ focus, clear: clearQuery });
</script>
