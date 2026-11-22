<!-- src/components/OfflineIndicator.vue -->
<!-- 顶栏离线队列指示器。不接管 POS 主流程，只做状态可视化 + 手动触发 flush。 -->
<template>
  <div v-if="visible" class="flex items-center gap-1">
    <button
      type="button"
      :class="pillClass"
      :title="titleText"
      data-testid="offline-indicator"
      @click="onClick"
    >
      <component :is="iconEl" :size="14" :stroke-width="2.2" />
      <span v-if="label" class="text-[11px] font-semibold">{{ label }}</span>
    </button>
    <AppButton
      v-if="failedCount > 0"
      type="button"
      variant="ghost"
      size="xs"
      class="text-danger bg-danger/10 hover:bg-danger/20"
      :tooltip="$tv('Eliminar') + ' ' + failedCount + ' ' + $tv('pedidos fallidos')"
      data-testid="clear-failed-orders"
      @click="clearFailedOrders"
    >
      Eliminar fallidos ({{ failedCount }})
    </AppButton>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted } from "vue";
import { Wifi, WifiOff, RefreshCw } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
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

const visible = computed(
  () => syncing.value || !isOnline.value || pendingCount.value > 0 || failedCount.value > 0,
);

const iconEl = computed(() => {
  if (syncing.value) return RefreshCw;
  if (!isOnline.value) return WifiOff;
  return Wifi;
});

const pillClass = computed(() => {
  const base =
    "flex items-center gap-1.5 h-8 px-2 rounded-lg text-[11px] font-semibold transition-colors cursor-pointer select-none";
  if (syncing.value)
    return base + " bg-accent/10 text-accent";
  if (!isOnline.value) return base + " bg-danger/10 text-danger";
  if (pendingCount.value > 0) return base + " bg-warning/10 text-warning";
  return base + " hover:bg-surface-raised text-muted";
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
