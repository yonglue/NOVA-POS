<template>
  <!--
    顶部操作区与主工作区同列宽：
    - 左侧：商品搜索 + 客户选择（搜索在左，客户在右）
    - 右侧：与右侧面板等宽的摘要槽位，避免搜索框横穿整页
  -->
  <div class="p-2 border-b border-line flex gap-2 bg-surface items-stretch w-full">
    <div class="flex flex-1 min-w-0 items-stretch gap-2">
      <!-- 商品搜索（左）；明细网格模式下隐藏，搜索直接落在每一行 -->
      <div v-if="!hideSearch" class="relative flex-1 min-w-0 flex items-center">
        <div
          class="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none"
        >
          <Search class="h-4 w-4 text-muted" />
        </div>
        <input
          data-testid="pos-search-input"
          ref="searchInputRef"
          :value="modelValue"
          @input="$emit('update:modelValue', $event.target.value)"
          @keydown="$emit('search-keydown', $event)"
          type="text"
          :placeholder="t.pos.searchPlaceholder"
          class="w-full h-10 bg-surface border border-line focus:border-accent focus:ring-2 focus:ring-accent/15 rounded-lg pl-9 pr-3 text-sm text-primary placeholder:text-muted outline-none font-semibold transition-colors"
        />

        <slot name="search-results" />
      </div>

      <!-- 客户选择（右） -->
      <div
        :class="hideSearch ? 'flex-1 min-w-0 max-w-[520px]' : clientWidthClass"
        class="relative shrink-0 flex items-center min-w-0"
      >
        <!-- 状态 1：已选择客户 -->
        <button
          v-if="quoteClientName"
          data-testid="pos-client-btn"
          @click="$emit('open-client-modal')"
          type="button"
          class="w-full h-10 flex items-center justify-between bg-accent/5 hover:bg-accent/10 border border-accent/30 px-3 rounded-lg transition-colors group overflow-hidden cursor-pointer"
        >
          <div class="flex items-center gap-2.5 truncate w-full">
            <div
              class="w-7 h-7 rounded-md bg-accent/10 flex items-center justify-center shrink-0"
            >
              <User :size="15" class="text-accent" />
            </div>
            <div
              class="flex flex-col text-left truncate leading-tight flex-1"
            >
              <div class="text-[13px] font-bold text-primary truncate">
                {{ selectedClientDetails?.store_name || $tv(quoteClientName) }}
              </div>
              <div
                class="text-[9px] text-muted font-semibold flex items-center gap-1.5 truncate"
              >
                <span
                  v-if="selectedClientDetails?.store_name"
                  class="truncate"
                  >{{ $tv(quoteClientName) }}</span
                >
                <span
                  v-if="selectedClientDetails?.rif_or_cedula"
                  class="truncate font-mono font-bold"
                >
                  {{ selectedClientDetails.rif_or_cedula }}
                </span>
              </div>
            </div>
          </div>
          <div
            class="shrink-0 text-accent/70 group-hover:text-accent ml-2"
          >
            <ChevronDown :size="15" />
          </div>
        </button>

        <!-- 状态 2：未选择客户 -->
        <button
          v-else
          data-testid="pos-client-btn"
          @click="$emit('open-client-modal')"
          type="button"
          class="w-full h-10 flex items-center justify-between bg-surface border border-line hover:border-accent hover:text-accent rounded-lg px-3.5 text-sm font-bold transition-colors cursor-pointer"
        >
          <div class="flex items-center gap-2 truncate">
            <User :size="15" class="text-muted" />
            <span class="truncate">{{ t.pos.selectClient }}</span>
          </div>
          <span
            class="text-muted font-mono text-[10px] hidden sm:inline shrink-0"
            >F3</span
          >
        </button>

        <slot name="client-popover" />
      </div>
    </div>

    <!-- 右侧摘要：仅显示商品数量，与右侧面板同宽 -->
    <div
      v-if="$slots.aside"
      :class="asideWidthClass"
      class="shrink-0 min-w-0"
    >
      <slot name="aside" />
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
  clientWidthClass: { type: String, default: "w-[30%] min-w-[200px] max-w-[260px]" },
  hideSearch: { type: Boolean, default: false },
  asideWidthClass: { type: String, default: "w-[25%]" },
});

defineEmits(["update:modelValue", "search-keydown", "open-client-modal"]);

const searchInputRef = ref(null);
defineExpose({
  focusSearch: () => searchInputRef.value?.focus()
});
</script>
