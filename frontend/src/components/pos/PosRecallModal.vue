<!-- src/components/pos/PosRecallModal.vue -->
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { PackageX } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";
import AppEmptyState from "../ui/AppEmptyState.vue";
import BaseModal from "../ui/BaseModal.vue";
import { formatMoney } from "../../utils/money";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  heldOrders: { type: Array, default: () => [] },
  t: { type: Object, required: true },
  tExt: { type: Object, required: true },
});
const emit = defineEmits(["update:visible", "recall", "delete"]);

// 挂单池就是当天现场那几张，不做搜索，只做键盘选择：↑↓ 移动、Enter 取回、Supr 丢弃。
const rows = computed(() => props.heldOrders || []);
const activeIndex = ref(-1);
const listRef = ref(null);

const clampActive = () => {
  if (!rows.value.length) {
    activeIndex.value = -1;
    return;
  }
  activeIndex.value = Math.min(Math.max(activeIndex.value, 0), rows.value.length - 1);
};

const scrollActiveIntoView = () => {
  const el = listRef.value?.querySelector('[data-active="true"]');
  el?.scrollIntoView({ block: "nearest" });
};

watch(
  () => props.visible,
  (visible) => {
    if (visible) {
      activeIndex.value = rows.value.length ? 0 : -1;
      nextTick(scrollActiveIntoView);
    }
  },
);

watch(rows, () => {
  if (props.visible) clampActive();
});

const activeOrder = () => rows.value[activeIndex.value] || null;

const channelLabel = (order) => {
  const channel = order?.sales_channel || order?.sale_mode || "detal";
  if (channel === "fiscal") return localize("Facturación");
  if (channel === "mayor") return localize("Mayor");
  return localize("Detal");
};
const channelClass = (order) => {
  const channel = order?.sales_channel || order?.sale_mode || "detal";
  if (channel === "fiscal") return "border-accent/30 bg-accent/10 text-accent";
  if (channel === "mayor") return "border-wholesale/40 bg-wholesale-soft text-wholesale";
  return "border-line bg-surface text-secondary";
};

const onKeydown = (e) => {
  if (!props.visible) return;
  if (e.altKey || e.ctrlKey || e.metaKey) return;

  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    if (!rows.value.length) return;
    e.preventDefault();
    e.stopPropagation();
    const delta = e.key === "ArrowDown" ? 1 : -1;
    activeIndex.value = Math.min(
      rows.value.length - 1,
      Math.max(0, activeIndex.value + delta),
    );
    nextTick(scrollActiveIntoView);
    return;
  }

  if (e.key === "Enter") {
    const order = activeOrder();
    if (!order) return;
    e.preventDefault();
    e.stopPropagation();
    emit("recall", order);
    return;
  }

  if (e.key === "Delete" || e.key === "Backspace") {
    const order = activeOrder();
    if (!order) return;
    e.preventDefault();
    e.stopPropagation();
    emit("delete", order.id);
  }
};

onMounted(() => window.addEventListener("keydown", onKeydown, true));
onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown, true));
</script>

<template>
  <BaseModal
    :visible="visible"
    :title="tExt.recallTitle + ' (' + heldOrders.length + ')'"
    size="standard"
    body-class="p-0"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="flex min-h-[280px] flex-col">
      <div
        ref="listRef"
        class="max-h-[52vh] flex-1 space-y-3 overflow-y-auto p-6 custom-scrollbar"
      >
        <div
          v-for="(order, index) in rows"
          :key="order.id"
          :data-active="index === activeIndex ? 'true' : 'false'"
          :class="[
            'flex cursor-pointer items-center justify-between gap-3 rounded-xl border p-4 shadow-sm transition-all',
            index === activeIndex
              ? 'border-accent bg-surface-muted ring-1 ring-accent/40'
              : 'border-line bg-surface-raised hover:bg-surface-muted',
          ]"
          @click="activeIndex = index"
          @dblclick="$emit('recall', order)"
        >
          <div class="min-w-0 space-y-1">
            <div class="flex items-center gap-2 text-sm font-bold text-primary">
              <span class="font-mono font-black text-accent">{{ order.hold_no }}</span>
              <span class="shrink-0 rounded-md border px-1.5 py-0.5 text-[10px] font-black uppercase tracking-wide" :class="channelClass(order)">
                {{ channelLabel(order) }}
              </span>
              <span
                v-if="order.lock_active"
                class="shrink-0 rounded-md border border-warning/40 bg-warning/10 px-1.5 py-0.5 text-[10px] font-black uppercase tracking-wide text-warning"
                :title="order.locked_by ? order.locked_by + ' · ' + (order.locked_terminal || '') : ''"
              >
                {{ $tv('En proceso') }}
              </span>
              <span class="truncate text-secondary">
                {{ order.client_name === 'Cliente General' ? $tv('Cliente general') : (order.client_name || $tv('Cliente general')) }}
              </span>
            </div>
            <div class="font-mono text-xs text-muted">
              {{ tExt.recallTime }} {{ order.timestamp }}
              <span v-if="order.created_by"> · {{ $tv('Operador') }}: {{ order.created_by }}</span>
            </div>
          </div>
          <div class="flex shrink-0 items-center gap-3">
            <span class="font-mono text-base font-black text-primary">
              ${{ formatMoney(order.total_amount, { withSymbol: false }) }}
            </span>
            <AppButton variant="primary" size="sm" @click.stop="$emit('recall', order)">
              {{ tExt.recallBtn }}
            </AppButton>
            <AppButton variant="danger-soft" size="sm" @click.stop="$emit('delete', order.id)">
              {{ tExt.recallVoid }}
            </AppButton>
          </div>
        </div>

        <AppEmptyState
          v-if="rows.length === 0"
          :icon="PackageX"
          :title="tExt.recallEmpty"
        />
      </div>
    </div>

    <template #footer-meta>
      <span class="font-mono text-xs font-bold text-secondary">
        {{ tExt.recallFound }}:
        <strong class="text-primary">{{ rows.length }}</strong>
        <span v-if="rows.length" class="ml-3 text-muted">{{ $tv('↑↓ elegir · Enter recuperar · Supr descartar') }}</span>
      </span>
    </template>

    <template #footer>
      <AppButton variant="secondary" size="lg" @click="$emit('update:visible', false)">
        {{ $tv('Cerrar') }}
      </AppButton>
    </template>
  </BaseModal>
</template>
