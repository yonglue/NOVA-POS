<template>
  <!-- 搜索框与客户框完美对齐 70/30 -->
  <div
    class="p-2.5 border-b border-line/60 flex gap-3 bg-surface/40 backdrop-blur-md items-stretch w-full"
  >
    <!-- 1. 搜索框 (70%) -->
    <div class="flex-[7] relative flex items-center min-w-0">
      <div
        class="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none"
      >
        <Search class="h-5 w-5 text-muted" />
      </div>
      <input
        data-testid="pos-search-input"
        ref="searchInputRef"
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        @keydown="$emit('search-keydown', $event)"
        type="text"
        :placeholder="t.pos.searchPlaceholder"
        class="w-full h-12 bg-surface-raised/50 hover:bg-surface-raised focus:bg-surface dark:focus:bg-slate-900 border border-line focus:border-accent focus:ring-2 focus:ring-accent/20 rounded-xl pl-11 pr-4 text-sm text-primary placeholder-slate-400 outline-none font-mono shadow-sm transition-all font-bold"
      />
    </div>

    <!-- 2. 客户选择框 (30%) -->
    <div class="flex-[3] flex items-center min-w-0">
      <!-- 状态 1：已选择客户 (极简卡片) -->
      <button
        v-if="quoteClientName"
        data-testid="pos-client-btn"
        @click="$emit('open-client-modal')"
        type="button"
        class="w-full h-12 flex items-center justify-between bg-blue-500/10 /20 hover:bg-blue-100/80 dark:hover:bg-blue-900/40 border /50 px-3.5 rounded-xl shadow-sm transition-all group overflow-hidden cursor-pointer"
      >
        <div class="flex items-center gap-3 truncate w-full">
          <div
            class="w-8 h-8 rounded-full bg-blue-100/50 flex items-center justify-center shrink-0"
          >
            <User :size="16" class="text-accent dark:text-accent" />
          </div>
          <div
            class="flex flex-col text-left truncate leading-tight flex-1"
          >
            <div class="text-sm font-bold text-primary truncate">
              {{ selectedClientDetails?.store_name || $tv(quoteClientName) }}
            </div>
            <div
              class="text-[10px] text-muted font-semibold flex items-center gap-2 mt-0.5 truncate"
            >
              <span
                v-if="selectedClientDetails?.store_name"
                class="truncate"
                >{{ $tv(quoteClientName) }}</span
              >
              <span
                v-if="selectedClientDetails?.phone"
                class="truncate"
                >{{ selectedClientDetails.phone }}</span
              >
              <span
                v-if="selectedClientDetails?.debt > 0"
                class="text-rose-500 dark:text-rose-400 dark:text-rose-400 font-bold shrink-0"
              >
                {{ $tv('Deuda') }}: {{
                  selectedClientDetails.debt.toFixed(2)
                }}
              </span>
            </div>
          </div>
        </div>
        <div
          class="shrink-0 text-blue-400 group-hover:text-accent dark:text-accent dark:group-hover:text-blue-300 ml-2"
        >
          <ChevronDown :size="18" />
        </div>
      </button>

      <!-- 状态 2：未选择客户 -->
      <button
        v-else
        data-testid="pos-client-btn"
        @click="$emit('open-client-modal')"
        type="button"
        class="w-full h-12 flex items-center justify-between bg-surface-raised/50 border border-dashed border-line-strong hover:border-blue-400 dark:hover:border-blue-500 hover:bg-blue-500/10 hover:bg-surface-raised text-muted rounded-xl px-4 text-sm font-bold transition-all shadow-sm cursor-pointer"
      >
        <div class="flex items-center gap-2 truncate">
          <Search :size="16" />
          <span class="truncate">{{ t.pos.selectClient }}</span>
        </div>
        <span
          class="text-muted font-mono text-[10px] hidden sm:inline shrink-0"
          >Ctrl+F</span
        >
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { Search, User, ChevronDown } from "lucide-vue-next";

defineProps({
  modelValue: { type: String, default: "" },
  quoteClientName: { type: String, default: "" },
  selectedClientDetails: { type: Object, default: null },
  t: { type: Object, required: true },
});

defineEmits(["update:modelValue", "search-keydown", "open-client-modal"]);

const searchInputRef = ref(null);
defineExpose({
  focusSearch: () => searchInputRef.value?.focus()
});
</script>
