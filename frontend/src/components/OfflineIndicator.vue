<!-- src/components/OfflineIndicator.vue -->
<!-- 顶栏离线队列指示器。不接管 POS 主流程，只做状态可视化 + 手动触发 flush。 -->
<template>
  <div class="flex items-center gap-1">
    <button
      type="button"
      :class="pillClass"
      :title="titleText"
      data-testid="offline-indicator"
      @click="onClick"
    >
      <component :is="iconEl" :size="14" :stroke-width="2.2" />
      <span v-if="label" class="text-xs font-bold">{{ label }}</span>
    </button>
    <button
      v-if="failedCount > 0"
      type="button"
      class="h-8 rounded-lg bg-rose-500/10 px-2.5 text-xs font-bold text-rose-700 transition-colors hover:bg-rose-500/20 dark:text-rose-400"
      data-testid="clear-failed-orders"
      :title="`Eliminar ${failedCount} pedidos fallidos`"
      @click="clearFailedOrders"
    >
      Eliminar fallidos ({{ failedCount }})
    </button>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted } from "vue";
import { Wifi, WifiOff, RefreshCw } from "lucide-vue-next";
import { useI18n } from "../composables/useI18n";
import {
  useOfflineQueue,
  enqueueToOffline,
} from "../composables/useOfflineQueue";
import { setOfflineEnqueue } from "../utils/api";

const {
  isOnline,
  pendingCount,
  failedCount,
  syncing,
  flush,
  clearFailedOrders,
  init,
  destroy,
} = useOfflineQueue();

onMounted(() => {
  setOfflineEnqueue(enqueueToOffline);
  init();
});
onUnmounted(() => {
  destroy();
});

const iconEl = computed(() => {
  if (syncing.value) return RefreshCw;
  if (!isOnline.value) return WifiOff;
  return Wifi;
});

const pillClass = computed(() => {
  const base =
    "flex items-center gap-1.5 h-8 px-2.5 rounded-lg text-xs font-bold transition-colors cursor-pointer select-none";
  if (syncing.value)
    return base + " bg-accent/10 dark:bg-accent/20 text-accent dark:text-accent/30 dark:text-accent";
  if (!isOnline.value) return base + " bg-rose-500/10 dark:bg-rose-950/30 text-rose-700 dark:text-rose-400/30 ";
  if (pendingCount.value > 0) return base + " bg-amber-500/10 dark:bg-amber-950/30 text-amber-700 dark:text-amber-400/30 ";
  return base + " hover:bg-surface-raised text-muted ";
});

const label = computed(() => {
  if (syncing.value) return "Sincronizando";
  if (!isOnline.value) {
    const n = pendingCount.value;
    if (n > 0) return `Offline ${n}`;
    return "Offline";
  }
  if (pendingCount.value > 0) {
    return `Pendiente ${pendingCount.value}`;
  }
  return "";
});

const titleText = computed(() => {
  if (syncing.value) return "Syncing offline queue";
  if (!isOnline.value) return "Offline: new orders will be queued";
  if (pendingCount.value > 0) return `Click to sync ${pendingCount.value}`;
  return "Online";
});

const onClick = async () => {
  if (!isOnline.value) return;
  if (pendingCount.value > 0 && !syncing.value) {
    await flush();
  }
};
</script>
