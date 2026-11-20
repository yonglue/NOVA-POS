<template>
  <div
    class="flex flex-wrap items-center justify-between gap-3 px-6 py-4 border-t border-line"
  >
    <p class="text-xs font-medium text-muted" data-testid="tx-page-indicator">
      {{ infoText || defaultInfo }}
    </p>

    <div class="flex flex-wrap items-center gap-2.5">
      <!-- 页码 + 首末页 -->
      <div class="flex items-center gap-1">
        <button
          type="button"
          data-testid="tx-page-first"
          :disabled="currentPage <= 1"
          class="flex h-8 w-8 items-center justify-center rounded-lg border border-line text-secondary transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
          :title="$tv('Primera página')"
          @click="go(1)"
        >
          <ChevronsLeft :size="15" />
        </button>
        <button
          type="button"
          data-testid="tx-page-prev"
          :disabled="currentPage <= 1"
          class="h-8 rounded-lg border border-line px-3 text-xs font-semibold text-secondary transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
          @click="go(currentPage - 1)"
        >
          {{ $tv('Anterior') }}
        </button>

        <button
          v-for="(p, idx) in pages"
          :key="`p-${idx}-${p}`"
          type="button"
          :disabled="p === '…'"
          :aria-current="p === currentPage ? 'page' : undefined"
          :class="
            p === currentPage
              ? 'border-accent bg-accent text-white shadow-sm'
              : p === '…'
                ? 'cursor-default border-transparent text-muted'
                : 'border-line bg-surface text-secondary hover:bg-surface-raised'
          "
          class="h-8 min-w-[34px] rounded-lg border px-2 text-xs font-bold transition-colors"
          @click="p !== '…' && go(p)"
        >
          {{ p }}
        </button>

        <button
          type="button"
          data-testid="tx-page-next"
          :disabled="currentPage >= totalPages"
          class="h-8 rounded-lg border border-line px-3 text-xs font-semibold text-secondary transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
          @click="go(currentPage + 1)"
        >
          {{ $tv('Siguiente') }}
        </button>
        <button
          type="button"
          data-testid="tx-page-last"
          :disabled="currentPage >= totalPages"
          class="flex h-8 w-8 items-center justify-center rounded-lg border border-line text-secondary transition-colors hover:bg-surface-raised disabled:cursor-not-allowed disabled:opacity-40"
          :title="$tv('Última página')"
          @click="go(totalPages)"
        >
          <ChevronsRight :size="15" />
        </button>
      </div>

      <!-- 跳转到指定页 -->
      <div
        class="flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2 py-1 shadow-2xs"
      >
        <span class="text-[11px] font-medium text-muted">{{ $tv('Ir a') }}</span>
        <input
          v-model.number="jumpInput"
          type="number"
          min="1"
          :max="totalPages"
          class="w-12 rounded-md border border-line bg-surface-raised py-1 text-center font-mono text-xs font-bold text-accent outline-none focus:border-accent"
          @keyup.enter="jump"
          @blur="syncInput"
        />
        <span class="text-[11px] font-medium text-muted">/ {{ totalPages }}</span>
        <AppButton variant="secondary" size="xs" @click="jump">
          {{ $tv('Ir') }}
        </AppButton>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { ChevronsLeft, ChevronsRight } from "lucide-vue-next";
import AppButton from "./AppButton.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  currentPage: { type: Number, required: true },
  totalPages: { type: Number, required: true },
  totalItems: { type: Number, default: 0 },
  infoText: { type: String, default: "" },
});
const emit = defineEmits(["change-page"]);

const jumpInput = ref(props.currentPage);

watch(
  () => props.currentPage,
  (v) => {
    jumpInput.value = v;
  },
);

const defaultInfo = computed(
  () =>
    `${localize("Página")} ${props.currentPage} / ${props.totalPages} · ${props.totalItems} ${localize("registros")}`,
);

const pages = computed(() => {
  const tp = props.totalPages;
  const cur = props.currentPage;
  if (tp <= 7) return Array.from({ length: tp }, (_, i) => i + 1);
  const start = Math.max(2, cur - 2);
  const end = Math.min(tp - 1, cur + 2);
  const list = [1];
  if (start > 2) list.push("…");
  for (let i = start; i <= end; i++) list.push(i);
  if (end < tp - 1) list.push("…");
  list.push(tp);
  return list;
});

function go(page) {
  const target = Math.min(Math.max(1, Number(page) || 1), props.totalPages);
  if (target === props.currentPage) {
    jumpInput.value = target;
    return;
  }
  emit("change-page", target);
}

function jump() {
  const raw = Number(jumpInput.value);
  if (!Number.isFinite(raw)) {
    syncInput();
    return;
  }
  go(Math.round(raw));
}

function syncInput() {
  jumpInput.value = props.currentPage;
}

defineExpose({ go });
</script>
