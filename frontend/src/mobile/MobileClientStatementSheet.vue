<template>
  <MobileDetailSheet
    :open="open"
    :title="$tv('Estado de cuenta')"
    body-class="p-4 space-y-3"
    @close="$emit('close')"
  >
    <div v-if="isLoading" class="space-y-3">
      <div class="grid grid-cols-2 gap-3">
        <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
        <div class="h-24 animate-pulse rounded-xl bg-surface-muted"></div>
      </div>
      <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
      <div class="h-16 animate-pulse rounded-xl bg-surface-muted"></div>
    </div>

    <div v-else-if="loadError" class="rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudo cargar el estado de cuenta") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="loadStatement">
        {{ $tv("Reintentar") }}
      </MobileButton>
    </div>

    <template v-else>
      <div class="grid grid-cols-2 gap-3">
        <div class="min-w-0 rounded-xl border border-line bg-surface p-3">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Saldo calculado") }}</p>
          <p class="mt-1 truncate font-mono text-xl font-black leading-tight tabular-nums text-primary" :title="formatMoney(statement?.closing_balance_usd)">
            {{ formatMoney(statement?.closing_balance_usd) }}
          </p>
          <p class="mt-1 truncate text-[10px] text-muted">
            {{ $tv("Saldo inicial") }}: {{ formatMoney(statement?.opening_balance_usd) }}
          </p>
        </div>
        <div class="min-w-0 rounded-xl border border-line bg-surface p-3">
          <p class="truncate text-[10px] font-bold uppercase tracking-wider text-muted">{{ $tv("Deuda del sistema") }}</p>
          <p class="mt-1 truncate font-mono text-xl font-black leading-tight tabular-nums text-danger" :title="formatMoney(statement?.stored_debt_usd)">
            {{ formatMoney(statement?.stored_debt_usd) }}
          </p>
        </div>
      </div>

      <div v-if="hasBalanceDifference" role="alert" class="rounded-xl border border-warning/30 bg-warning/10 p-3 text-xs text-warning">
        <p class="font-bold">{{ $tv("Diferencia de saldo") }}</p>
        <p class="mt-1 leading-relaxed">
          {{ $tv("El saldo calculado no coincide con la deuda del sistema.") }}
          <span class="font-mono font-bold">{{ formatMoney(statement?.balance_difference_usd) }}</span>
        </p>
      </div>

      <MobileSectionTitle :title="$tv('Movimientos')" />

      <MobileEmpty v-if="transactions.length === 0" :text="$tv('No hay movimientos')" class="rounded-xl border border-line bg-surface !py-8" />

      <div v-else class="space-y-2">
        <div
          v-for="tx in transactions"
          :key="`${tx.type}-${tx.reference}-${tx.timestamp}`"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex min-w-0 flex-wrap items-center gap-1.5">
                <MobileBadge :tone="typeTone(tx.type)">{{ $tv(typeLabel(tx.type)) }}</MobileBadge>
                <span class="min-w-0 truncate font-mono text-xs font-bold text-primary">{{ tx.reference || "—" }}</span>
              </div>
              <p class="mt-1 truncate font-mono text-[10px] text-muted">{{ formatTimestamp(tx.timestamp) }}</p>
            </div>
            <div class="min-w-0 max-w-[46%] shrink-0 text-right">
              <p class="truncate font-mono text-sm font-black tabular-nums" :class="Number(tx.balance_change_usd) > 0 ? 'text-danger' : 'text-success'">
                {{ formatSigned(tx.balance_change_usd) }}
              </p>
              <p class="mt-0.5 truncate font-mono text-[10px] text-muted" :title="formatMoney(tx.balance_after_usd)">
                {{ $tv("Saldo") }}: {{ formatMoney(tx.balance_after_usd) }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </template>

    <template #footer>
      <div class="flex gap-2">
        <div class="min-w-0 flex-1">
          <MobileButton variant="secondary" block :disabled="isSharing || isLoading || loadError" @click="downloadPdf">
            <Download :size="16" />
            {{ $tv("Descargar PDF") }}
          </MobileButton>
        </div>
        <div class="min-w-0 flex-1">
          <MobileButton variant="success" block :disabled="isSharing || isLoading || loadError" @click="shareWeChat">
            <Loader2 v-if="isSharing" :size="16" class="animate-spin" />
            <MessageCircle v-else :size="16" />
            {{ isSharing ? $tv("Generando...") : $tv("Enviar por WeChat") }}
          </MobileButton>
        </div>
      </div>
    </template>
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch, onDeactivated } from "vue";
import { Download, Loader2, MessageCircle } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached } from "./offline";
import { formatMoney } from "../utils/money";
import { localize, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
  client: { type: Object, default: null },
});
const emit = defineEmits(["close"]);

const { showToast } = useNotifications();
const { currentLang } = useI18n();

const statement = ref(null);
const isLoading = ref(false);
const loadError = ref(false);
const isSharing = ref(false);
const statementCache = new Map();
let requestId = 0;

const transactions = computed(() => statement.value?.transactions || []);
const hasBalanceDifference = computed(
  () => Number(statement.value?.balance_difference_usd || 0) !== 0,
);

const typeLabel = (type) =>
  ({
    ORDER_CHARGE: "Consumo",
    POS_PAYMENT: "Pago en POS",
    CLIENT_REPAYMENT: "Pago posterior",
    ORDER_REFUND: "Reembolso",
  })[type] || type;

const typeTone = (type) =>
  ({
    ORDER_CHARGE: "danger",
    POS_PAYMENT: "success",
    CLIENT_REPAYMENT: "success",
    ORDER_REFUND: "warning",
  })[type] || "neutral";

const formatSigned = (value) => {
  const amount = Number(value || 0);
  if (!amount) return formatMoney(0);
  return `${amount > 0 ? "+" : "-"}${formatMoney(Math.abs(amount))}`;
};

const formatTimestamp = (value) => {
  const raw = String(value || "");
  const match = raw.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return raw;
  const lang = currentLang.value;
  const datePart = lang === "zh"
    ? `${match[1]}-${match[2]}-${match[3]}`
    : lang === "en"
      ? `${match[2]}/${match[3]}/${match[1]}`
      : `${match[3]}/${match[2]}/${match[1]}`;
  return `${datePart} ${match[4]}:${match[5]}`;
};

const loadStatement = async () => {
  const clientId = props.client?.id;
  if (!clientId) return;
  const id = ++requestId;
  const cached = statementCache.get(clientId);
  const background = Boolean(cached);
  if (cached) {
    // 再次打开先显示上次的对账单，后台更新，避免反复闪骨架屏。
    statement.value = cached;
    isLoading.value = false;
  } else {
    isLoading.value = true;
    statement.value = null;
  }
  loadError.value = false;
  try {
    const res = await fetchMobileCached(`/api/clients/${clientId}/statement-data`);
    if (!res.ok) throw new Error(await readApiError(res.response));
    const data = res.data;
    if (id !== requestId) return;
    statement.value = data;
    statementCache.set(clientId, data);
  } catch (error) {
    if (id !== requestId) return;
    console.error(error);
    if (background) {
      showToast(localize("No se pudieron cargar los datos."), "error");
    } else {
      loadError.value = true;
    }
  } finally {
    if (id === requestId) isLoading.value = false;
  }
};

const statementFilename = () => {
  const code = props.client?.client_code || props.client?.id || "cliente";
  return `Estado_Cuenta_${code}.pdf`;
};

const fetchPdfBlob = async () => {
  if (!props.client?.id) return null;
  void currentLang.value;
  const res = await apiFetch(
    `/api/clients/${props.client.id}/statement?lang=${encodeURIComponent(currentLang.value || "es")}`,
  );
  if (!res.ok) throw new Error(await readApiError(res));
  return res.blob();
};

const saveBlob = (blob, filename) => {
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.download = filename;
  link.href = href;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
};

const downloadPdf = async () => {
  if (isSharing.value) return;
  isSharing.value = true;
  try {
    const blob = await fetchPdfBlob();
    if (!blob) return;
    saveBlob(blob, statementFilename());
  } catch (error) {
    if (error?.name !== "AbortError") {
      showToast(error?.message || localize("No se pudo generar el PDF."), "error");
    }
  } finally {
    isSharing.value = false;
  }
};

const shareWeChat = async () => {
  if (isSharing.value) return;
  isSharing.value = true;
  try {
    const blob = await fetchPdfBlob();
    if (!blob) return;
    const filename = statementFilename();
    const file = new File([blob], filename, { type: "application/pdf" });

    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: filename });
      return;
    }

    // 桌面或旧浏览器没有文件分享：先下载 PDF，再提示用户到微信里发送。
    saveBlob(blob, filename);
    showToast(localize("PDF descargado. Ábralo en WeChat para enviarlo."), "success");
  } catch (error) {
    if (error?.name !== "AbortError") {
      showToast(error?.message || localize("No se pudo generar el PDF."), "error");
    }
  } finally {
    isSharing.value = false;
  }
};

watch(
  () => [props.open, props.client?.id],
  ([open, clientId]) => {
    if (open && clientId) loadStatement();
    if (!open) {
      requestId += 1;
      isLoading.value = false;
      loadError.value = false;
      statement.value = null;
    }
  },
  { immediate: true },
);

onDeactivated(() => {
  if (props.open) emit("close");
});
</script>