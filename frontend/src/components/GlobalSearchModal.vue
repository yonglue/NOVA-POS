<!-- src/components/GlobalSearchModal.vue -->
<template>
  <div
    v-if="visible"
    class="fixed inset-0 erp-modal-overlay flex items-start justify-center pt-[15vh] z-[100]"
    @click.self="$emit('close')"
  >
    <div
      class="bg-surface rounded-xl shadow-2xl max-w-2xl w-full overflow-hidden border border-line/80 flex flex-col animate-in zoom-in-95 duration-150 mx-4"
    >
      <!-- 搜索输入框 -->
      <div class="flex items-center px-4 py-3 border-b border-line">
        <Search class="text-muted mr-3" :size="20" />
        <input
          ref="searchInputRef"
          v-model="searchQuery"
          type="text"
          :placeholder="$tv('Buscar producto o cliente...')"
          class="w-full bg-transparent text-primary text-base outline-none placeholder:text-muted font-medium"
          @keydown.down.prevent="moveSelection(1)"
          @keydown.up.prevent="moveSelection(-1)"
          @keydown.enter.prevent="executeSelection"
        />
        <kbd
          class="hidden sm:inline-flex items-center gap-1 px-2 py-1 bg-surface-muted border border-line rounded text-[10px] font-mono text-muted font-bold ml-2"
        >
          ESC
        </kbd>
      </div>

      <!-- 搜索结果区 -->
      <div class="max-h-[60vh] overflow-y-auto custom-scrollbar p-2">
        <!-- 商品结果 -->
        <div v-if="filteredParts.length > 0">
          <div
            class="px-3 py-2 text-[11px] font-bold text-muted uppercase tracking-wider"
          >
            {{ $tv("Stock del producto") }}
          </div>
          <div
            v-for="(part, index) in filteredParts"
            :key="part.id"
            @click="selectItem('part', part)"
            @mouseenter="selectedIndex = index"
            :class="[
              'flex items-center justify-between px-3 py-2.5 rounded-xl cursor-pointer transition-colors',
              selectedIndex === index
                ? 'bg-accent/10 dark:bg-accent/20 border border-accent'
                : 'border hover:bg-surface-raised',
            ]"
          >
            <div class="flex items-center gap-3">
              <div
                class="w-8 h-8 rounded-lg bg-accent/15 text-accent dark:text-accent flex items-center justify-center shrink-0"
              >
                <Package :size="16" />
              </div>
              <div>
                <p class="text-sm font-bold text-primary">{{ part.name }}</p>
                <p class="text-xs font-mono text-muted">
                  {{ part.code }} <span class="text-white/70 mx-1">|</span>
                  {{ t.common.stockLabel }}: {{ formatQty(part.stock) }}
                </p>
              </div>
            </div>
            <span class="text-sm font-mono font-bold text-accent dark:text-accent"
              >${{ formatMoney(part.price, { withSymbol: false }) }}</span
            >
          </div>
        </div>

        <!-- 客户结果 -->
        <div v-if="filteredClients.length > 0">
          <div
            class="px-3 py-2 text-[11px] font-bold text-muted uppercase tracking-wider mt-2"
          >
            {{ $tv("Directorio de clientes") }}
          </div>
          <div
            v-for="(client, index) in filteredClients"
            :key="client.id"
            @click="selectItem('client', client)"
            @mouseenter="selectedIndex = filteredParts.length + index"
            :class="[
              'flex items-center justify-between px-3 py-2.5 rounded-xl cursor-pointer transition-colors',
              selectedIndex === filteredParts.length + index
                ? 'bg-accent/10 dark:bg-accent/20 border border-accent'
                : 'border hover:bg-surface-raised',
            ]"
          >
            <div class="flex items-center gap-3">
              <div
                class="w-8 h-8 rounded-lg bg-success/15 text-success  flex items-center justify-center shrink-0"
              >
                <User :size="16" />
              </div>
              <div>
                <p class="text-sm font-bold text-primary">{{ client.name }}</p>
                <p class="text-xs font-mono text-muted">
                  {{ client.rif_or_cedula || t.common.noRif }}
                </p>
              </div>
            </div>
            <span
              class="text-xs font-bold"
              :class="(client.debt || 0) > 0 ? 'text-danger ' : 'text-muted'"
            >
              {{ t.common.debtLabel }}: ${{ formatMoney(client.debt, { withSymbol: false }) }}
            </span>
          </div>
        </div>

        <!-- 空状态 -->
        <div
          v-if="
            searchQuery &&
            filteredParts.length === 0 &&
            filteredClients.length === 0
          "
          class="text-center py-12 text-muted text-sm"
        >
          <span class="text-3xl block mb-2"></span>
          {{ t.common.noSearchResults.replace("{query}", searchQuery) }}
        </div>
        <div
          v-else-if="!searchQuery"
          class="text-center py-12 text-muted text-sm"
        >
          <span class="text-3xl block mb-2"></span
          >{{ $tv('Ingrese código o nombre...') }}
        </div>
      </div>

      <!-- 底部提示 -->
      <div
        class="bg-surface-raised px-4 py-2 border-t border-line flex items-center justify-between text-[11px] text-muted font-medium"
      >
        <div class="flex items-center gap-4">
          <span class="flex items-center gap-1"
            ><kbd class="bg-surface border px-1.5 py-0.5 rounded">↑</kbd>
            <kbd class="bg-surface border px-1.5 py-0.5 rounded">↓</kbd
            >{{ $tv('Seleccionar') }}</span
          >
          <span class="flex items-center gap-1"
            ><kbd class="bg-surface border px-1.5 py-0.5 rounded">↵</kbd
            >{{ $tv('Confirmar') }}</span
          >
        </div>
        <span>{{ $tv('Búsqueda global (Ctrl + K)') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS_WITH_CONTEXT } from "../utils/searchUtils";
import { formatMoney } from "../utils/money";
import { formatQty } from "../utils/quantity";
import { useI18n } from "../composables/useI18n";

import { ref, computed, watch, nextTick, onMounted, onUnmounted } from "vue";
import { Keyboard, Search, Package, User } from "lucide-vue-next";

const { t } = useI18n();

const props = defineProps({
  visible: Boolean,
  partsList: Array,
  clientsList: Array,
});

const emit = defineEmits(["close", "select"]);

const searchQuery = ref("");
const selectedIndex = ref(0);
const searchInputRef = ref(null);

const filteredParts = computed(() =>
  // 最多显示 5 个商品，按匹配分排序（Código 精确命中会排到最前）
  filterBySmartSearch(
    props.partsList,
    searchQuery.value,
    PRODUCT_SEARCH_FIELDS_WITH_CONTEXT,
    5,
  ),
);

const filteredClients = computed(() =>
  // 姓名/店名/税号/电话/编号都参与匹配，词序无关
  filterBySmartSearch(
    props.clientsList,
    searchQuery.value,
    ["name", "store_name", "rif_or_cedula", "phone", "client_code"],
    5,
  ),
);

const flatResults = computed(() => {
  return [
    ...filteredParts.value.map((p) => ({ type: "part", item: p })),
    ...filteredClients.value.map((c) => ({ type: "client", item: c })),
  ];
});

// 监听弹窗打开，重置状态并自动聚焦
watch(
  () => props.visible,
  async (newVal) => {
    if (newVal) {
      searchQuery.value = "";
      selectedIndex.value = 0;
      await nextTick();
      if (searchInputRef.value) searchInputRef.value.focus();
    }
  },
);

// 监听搜索结果变化，重置高亮索引
watch([filteredParts, filteredClients], () => {
  selectedIndex.value = 0;
});

const moveSelection = (step) => {
  if (flatResults.value.length === 0) return;
  selectedIndex.value =
    (selectedIndex.value + step + flatResults.value.length) %
    flatResults.value.length;
};

const executeSelection = () => {
  if (flatResults.value.length === 0) return;
  const selected = flatResults.value[selectedIndex.value];
  if (selected) {
    selectItem(selected.type, selected.item);
  }
};

const selectItem = (type, item) => {
  emit("select", { type, item });
  emit("close");
};

const handleKeydown = (e) => {
  if (!props.visible) return;
  if (e.key === "Escape") {
    e.preventDefault();
    emit("close");
  }
};

onMounted(() => window.addEventListener("keydown", handleKeydown));
onUnmounted(() => window.removeEventListener("keydown", handleKeydown));
</script>

<style scoped>
/* 隐藏原生滚动条，使用你项目的幽灵滚动条 */
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: rgba(203, 213, 225, 0.6);
  border-radius: 10px;
}
</style>
