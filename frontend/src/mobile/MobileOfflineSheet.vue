<template>
  <MobileBottomSheet
    :open="open"
    :title="labels.title"
    body-class="space-y-3 px-4 py-4"
    @close="$emit('close')"
  >
    <template #subtitle>
      <p class="mt-0.5 truncate text-xs text-muted">
        {{ isOnline ? (dataStale ? labels.cached : labels.online) : labels.offline }}
        <span v-if="lastSyncLabel"> · {{ labels.lastSync }} {{ lastSyncLabel }}</span>
      </p>
    </template>

    <div class="grid grid-cols-2 gap-2">
      <div class="rounded-xl border border-line bg-surface p-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.pending }}</p>
        <p class="mt-1 font-mono text-xl font-black tabular-nums" :class="pendingCount ? 'text-warning' : 'text-primary'">
          {{ pendingCount }}
        </p>
      </div>
      <div class="rounded-xl border border-line bg-surface p-3">
        <p class="text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.failed }}</p>
        <p class="mt-1 font-mono text-xl font-black tabular-nums" :class="failedCount ? 'text-danger' : 'text-primary'">
          {{ failedCount }}
        </p>
      </div>
    </div>

    <div
      v-if="!isOnline"
      class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 p-3 text-xs text-warning"
    >
      <WifiOff :size="16" class="mt-0.5 shrink-0" />
      <p class="min-w-0 leading-relaxed">{{ labels.offlineHint }}</p>
    </div>

    <div
      v-else-if="dataStale"
      data-testid="mobile-offline-stale"
      class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 p-3 text-xs text-warning"
    >
      <CloudUpload :size="16" class="mt-0.5 shrink-0" />
      <p class="min-w-0 leading-relaxed">{{ labels.cached }}</p>
    </div>

    <MobileSectionTitle :title="labels.queueTitle" />

    <MobileEmpty
      v-if="!loading && payments.length === 0"
      :text="labels.empty"
      class="rounded-xl border border-line bg-surface !py-8"
    />

    <div v-else class="space-y-2">
      <div
        v-for="item in payments"
        :key="item.request_id"
        class="rounded-xl border border-line bg-surface p-3 shadow-sm"
        :class="item.sync_error ? 'border-danger/30' : ''"
        :data-testid="`offline-payment-${item.request_id}`"
      >
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0 flex-1">
            <p class="truncate text-sm font-bold text-primary">
              {{ item.client_name || labels.clientFallback }}
            </p>
            <p class="mt-0.5 truncate font-mono text-[11px] text-muted">
              {{ formatPaymentAmount(item) }} · {{ paymentMethodLabel(item.payload?.payment_method) }}
            </p>
            <p class="mt-0.5 truncate font-mono text-[10px] text-muted">{{ formatTime(item.created_at) }}</p>
          </div>
          <div class="flex shrink-0 items-center gap-1">
            <MobileBadge :tone="item.sync_error ? 'danger' : 'warning'">
              {{ item.sync_error ? labels.failedBadge : labels.pendingBadge }}
            </MobileBadge>
            <MobileIconButton
              :aria-label="$tv('Eliminar')"
              :disabled="syncing"
              @click="askRemove(item)"
            >
              <Trash2 :size="16" />
            </MobileIconButton>
          </div>
        </div>
        <p
          v-if="item.sync_error"
          class="mt-2 break-words rounded-lg bg-danger/10 px-2.5 py-2 text-[11px] font-semibold leading-relaxed text-danger"
        >
          {{ item.sync_error }}
        </p>
      </div>
    </div>

    <div v-if="resultMessage" class="rounded-xl border border-line bg-surface px-3 py-2 text-xs font-semibold text-secondary">
      {{ resultMessage }}
    </div>

    <template #footer>
      <div class="space-y-2">
        <MobileButton
          v-if="failedCount > 0"
          variant="secondary"
          block
          :disabled="syncing || !isOnline"
          @click="retryFailed"
        >
          <RotateCcw :size="16" />
          {{ labels.retryFailed }}
        </MobileButton>
        <MobileButton block :disabled="syncing || !isOnline || pendingCount === 0" @click="syncNow">
          <Loader2 v-if="syncing" :size="17" class="animate-spin" />
          <CloudUpload v-else :size="17" />
          {{ syncing ? labels.syncing : labels.syncNow }}
        </MobileButton>
      </div>
    </template>
  </MobileBottomSheet>

  <MobileConfirmDialog
    :visible="!!removeTarget"
    :title="labels.deleteTitle"
    :message="labels.deleteMessage"
    :confirm-text="labels.deleteConfirm"
    danger
    @cancel="removeTarget = null"
    @confirm="confirmRemove"
  />
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { Trash2, CloudUpload, Loader2, RotateCcw, WifiOff } from "lucide-vue-next";
import { formatMoney, formatBsAmount } from "../utils/money";
import { paymentMethodLabel } from "../utils/paymentMethods";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import {
  mobileOfflineState,
  isMobileOnline,
  isMobileDataStale,
  listPendingMobilePayments,
  refreshPendingMobileState,
  flushMobilePayments,
  retryFailedMobilePayments,
  discardQueuedMobilePayment,
  initMobileOffline,
  MOBILE_QUEUE_CHANGED_EVENT,
  MOBILE_PAYMENT_SYNCED_EVENT,
} from "./offline";
import MobileBottomSheet from "./ui/MobileBottomSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});
defineEmits(["close"]);

const labels = localizeReactive({
  title: "Sincronización",
  online: "En línea",
  offline: "Sin conexión",
  cached: "Mostrando datos guardados",
  lastSync: "Última sync:",
  pending: "Por sincronizar",
  failed: "Con error",
  offlineHint: "Sin conexión: los cobros registrados se guardan en este teléfono y se envían automáticamente al recuperar la señal.",
  queueTitle: "Cobros pendientes",
  empty: "No hay cobros pendientes.",
  clientFallback: "Cliente",
  pendingBadge: "Pendiente",
  failedBadge: "Error",
  retryFailed: "Reintentar fallidos",
  syncNow: "Sincronizar ahora",
  syncing: "Sincronizando...",
  deleteTitle: "Eliminar cobro pendiente",
  deleteMessage: "Se quitará de este teléfono y no se registrará en el sistema. ¿Continuar?",
  deleteConfirm: "Eliminar",
});

const { showToast } = useNotifications();
const payments = ref([]);
const loading = ref(false);
const removeTarget = ref(null);
const resultMessage = ref("");

const isOnline = isMobileOnline;
const dataStale = isMobileDataStale;
const pendingCount = computed(() => payments.value.length);
const failedCount = computed(() => payments.value.filter((item) => item.sync_error).length);
const syncing = computed(() => mobileOfflineState.syncing);
const lastSyncLabel = computed(() => {
  const raw = mobileOfflineState.lastSyncAt;
  if (!raw) return "";
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
});

function formatPaymentAmount(item) {
  const amount = Number(item?.payload?.amount || 0);
  if (item?.payload?.currency === "BS") return formatBsAmount(amount);
  return formatMoney(amount);
}

function formatTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value).slice(0, 16).replace("T", " ");
  return date.toLocaleString([], {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

async function loadPayments() {
  loading.value = true;
  try {
    payments.value = await listPendingMobilePayments();
    await refreshPendingMobileState();
  } finally {
    loading.value = false;
  }
}

async function syncNow() {
  resultMessage.value = "";
  const result = await flushMobilePayments();
  await loadPayments();
  if (result.synced > 0) {
    showToast(
      localizeTemplate("{n} cobro(s) sincronizado(s)", { n: result.synced }),
      "success",
    );
  } else if (result.failed > 0) {
    resultMessage.value = localize("Algunos cobros fueron rechazados por el servidor. Revísalos abajo.");
  } else if (result.offline || result.stopped) {
    resultMessage.value = localize("Sin conexión con el servidor. Se reintentará automáticamente.");
  } else if (payments.value.length === 0) {
    resultMessage.value = localize("Todo está sincronizado.");
  }
}

async function retryFailed() {
  resultMessage.value = "";
  const result = await retryFailedMobilePayments();
  await loadPayments();
  if (result.synced > 0) {
    showToast(
      localizeTemplate("{n} cobro(s) sincronizado(s)", { n: result.synced }),
      "success",
    );
  } else if (result.failed > 0 || result.stopped) {
    resultMessage.value = localize("No se pudo completar la sincronización. Revisa la conexión o el mensaje de error.");
  }
}

function askRemove(item) {
  if (syncing.value) return;
  removeTarget.value = item;
}

async function confirmRemove() {
  const item = removeTarget.value;
  removeTarget.value = null;
  if (!item) return;
  await discardQueuedMobilePayment(item.request_id);
  await loadPayments();
  showToast(localize("Cobro pendiente eliminado"), "success");
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    resultMessage.value = "";
    loadPayments();
  },
  { immediate: true },
);

const onQueueChanged = () => {
  if (props.open) loadPayments();
};
onMounted(() => {
  initMobileOffline();
  window.addEventListener(MOBILE_QUEUE_CHANGED_EVENT, onQueueChanged);
  window.addEventListener(MOBILE_PAYMENT_SYNCED_EVENT, onQueueChanged);
});
onUnmounted(() => {
  window.removeEventListener(MOBILE_QUEUE_CHANGED_EVENT, onQueueChanged);
  window.removeEventListener(MOBILE_PAYMENT_SYNCED_EVENT, onQueueChanged);
});
</script>