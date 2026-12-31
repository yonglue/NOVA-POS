<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="pb-4"
    @close="emit('close')"
  >
    <template #actions>
      <MobileIconButton
        tone="outline"
        :aria-label="$tv('Exportar movimientos')"
        :title="$tv('Exportar movimientos')"
        data-testid="btn-mobile-collections-export"
        @click="exportSheetOpen = true"
      >
        <Download :size="18" />
      </MobileIconButton>
    </template>

    <div class="space-y-3 px-4 pt-4">
      <MobileLoadingIndicator :active="isRefreshing" :label="$tv('Cargando')" />
      <MobileSummaryBanner :tone="bannerTone">
        <p class="truncate text-[10px] font-bold uppercase tracking-wider text-white/75">{{ bannerLabel }}</p>
        <p class="mt-1.5 truncate font-mono text-2xl font-black leading-none tabular-nums text-white" :title="formatMoney(bannerValue)">
          {{ formatMoney(bannerValue) }}
        </p>
        <template #meta>
          <div class="min-w-0 text-right">
            <p class="text-right text-[10px] font-bold uppercase leading-[1.15] tracking-wider text-white/65">{{ labels.withDebt }}</p>
            <p class="mt-1.5 truncate font-mono text-base font-black leading-none tabular-nums text-white/95">
              {{ totals.client_count }}
            </p>
          </div>
        </template>
      </MobileSummaryBanner>

      <p class="text-[11px] font-semibold text-muted">
        {{ labels.totalDebt }}:
        <span class="font-mono font-bold tabular-nums text-primary">{{ formatMoney(totals.total_debt) }}</span>
        <span v-if="hasOverdue"> · {{ labels.overdueShort }} {{ formatMoney(totals.total_overdue) }}</span>
      </p>
    </div>

    <!-- 筛选随内容滚动时会消失，这里贴在详情壳滚动区顶部，切筛选时手不必往回划 -->
    <div class="sticky top-0 z-10 mt-2 border-b border-line/60 bg-surface-raised px-4 pb-2 pt-2 shadow-xs">
      <MobileSegment :model-value="filter" :options="filterOptions" @update:model-value="filter = $event" />
    </div>

    <div v-if="isLoading && !rows.length" class="space-y-3 px-4">
      <div v-for="i in 3" :key="i" class="animate-pulse rounded-xl border border-line bg-surface p-3 shadow-sm">
        <div class="h-5 w-2/3 rounded bg-surface-muted"></div>
        <div class="mt-3 h-6 w-24 rounded bg-surface-muted"></div>
      </div>
    </div>

    <div v-else-if="loadError && !rows.length" class="mx-4 mt-2 rounded-xl border border-line bg-surface px-4 py-10 text-center">
      <p class="text-xs font-semibold text-danger">{{ $tv("No se pudieron cargar los datos.") }}</p>
      <MobileButton variant="secondary" size="sm" class="mt-3" @click="load()">{{ $tv("Reintentar") }}</MobileButton>
    </div>

    <div v-else class="mt-1 space-y-3 px-4" :class="isRefreshing ? 'opacity-60' : 'opacity-100'">
      <div
        v-if="loadError && rows.length"
        data-testid="collections-stale"
        class="flex items-center justify-between gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2 text-[11px] font-semibold text-warning-dark"
      >
        <span class="flex min-w-0 items-start gap-1.5">
          <WifiOff :size="14" class="mt-0.5 shrink-0" />
          <span>{{ $tv("No se pudo actualizar. Mostrando datos anteriores.") }}</span>
        </span>
        <button
          type="button"
          :disabled="isRefreshing"
          class="shrink-0 font-bold text-accent underline disabled:opacity-60"
          @click="load()"
        >
          {{ $tv("Reintentar") }}
        </button>
      </div>

      <MobileEmpty v-if="!filtered.length" :text="labels.empty" />

      <article
        v-for="row in filtered"
        :key="row.client_id"
        data-testid="collection-card"
        class="rounded-xl border border-line bg-surface p-3 shadow-sm"
      >
        <div class="flex items-start justify-between gap-3">
          <button type="button" class="min-w-0 flex-1 text-left" @click="openStatement(row)">
            <p class="truncate text-[15px] font-bold text-primary" :title="row.client_name">{{ row.client_name }}</p>
            <p v-if="row.store_name" class="truncate text-[10px] text-muted">{{ row.store_name }}</p>
            <div class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1">
              <MobileBadge :tone="badgeTone(row)">{{ badgeText(row) }}</MobileBadge>
              <span v-if="row.last_payment_date" class="truncate text-[10px] text-muted">
                {{ labels.lastPayment }}:
                <span class="font-mono font-bold text-secondary">{{ formatDateOnly(row.last_payment_date) }}</span>
              </span>
            </div>
          </button>
          <div class="min-w-0 shrink-0 text-right">
            <p class="text-[10px] font-bold uppercase tracking-wider text-danger/80">{{ labels.debt }}</p>
            <p class="truncate font-mono text-lg font-black leading-none tabular-nums text-danger" :title="formatMoney(row.debt)">
              {{ formatMoney(row.debt) }}
            </p>
          </div>
        </div>

        <div class="mt-2.5 grid grid-cols-2 gap-2 border-t border-line/60 pt-2.5 min-[380px]:grid-cols-3">
          <MobileButton
            variant="secondary"
            size="sm"
            block
            :disabled="!canWhatsApp(row)"
            :title="whatsappHint(row)"
            @click="sendWhatsApp(row)"
          >
            <MessageCircle :size="15" />
            WhatsApp
          </MobileButton>
          <MobileButton variant="secondary" size="sm" block :title="labels.wechatHint" @click="sendWeChat(row)">
            <MessageSquare :size="15" />
            {{ labels.wechat }}
          </MobileButton>
          <MobileButton
            v-if="canPay"
            variant="primary"
            size="sm"
            block
            class="col-span-2 min-[380px]:col-span-1"
            data-testid="btn-mobile-collection-collect"
            @click="openPayment(row)"
          >
            <Wallet :size="15" />
            {{ labels.collect }}
          </MobileButton>
        </div>
        <p v-if="!row.phone" class="mt-1.5 text-right text-[10px] text-muted">{{ labels.noPhone }}</p>
      </article>

      <ListEndHint v-if="filtered.length" :has-data="true" />
    </div>

    <MobilePaymentSheet
      :open="paymentOpen"
      :client="activeClient"
      @close="paymentOpen = false"
      @saved="handlePaymentSaved"
    />

    <MobileClientStatementSheet
      :open="statementOpen"
      :client="activeClient"
      @close="statementOpen = false"
    />

    <MobileExportSheet
      :open="exportSheetOpen"
      :title="$tv('Exportar movimientos')"
      :default-lang="currentLang"
      :allowed-formats="['xlsx', 'csv', 'pdf']"
      @cancel="exportSheetOpen = false"
      @confirm="handleMovementsExportConfirm"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { Download, MessageCircle, MessageSquare, Wallet, WifiOff } from "lucide-vue-next";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { formatMobileDateOnly } from "./dateFormat";
import { buildClientDebtReminderMessage, normalizeWhatsAppPhone } from "../utils/clientWhatsApp";
import { formatMoney } from "../utils/money";
import { isMobileLayout } from "../utils/layout";
import { localize, localizeReactive, localizeTemplate, useI18n } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { useExports } from "../composables/useExports";
import ListEndHint from "../components/ui/ListEndHint.vue";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileIconButton from "./ui/MobileIconButton.vue";
import MobileExportSheet from "./ui/MobileExportSheet.vue";
import MobileLoadingIndicator from "./ui/MobileLoadingIndicator.vue";
import MobileSummaryBanner from "./ui/MobileSummaryBanner.vue";
import MobileSegment from "./ui/MobileSegment.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobilePaymentSheet from "./MobilePaymentSheet.vue";
import MobileClientStatementSheet from "./MobileClientStatementSheet.vue";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "paid"]);

const labels = localizeReactive({
  title: "Cobranza",
  overdue: "Vencido por cobrar",
  receivable: "Por cobrar",
  overdueShort: "vencido",
  withDebt: "Clientes con deuda",
  totalDebt: "Deuda total",
  debt: "Deuda",
  collect: "Cobrar deuda",
  lastPayment: "Último pago",
  empty: "No hay clientes con deuda.",
  filterAll: "Todas",
  filterOverdue: "Vencidas",
  filterUpcoming: "Por vencer",
  noPhone: "Cliente sin teléfono registrado",
  wechat: "WeChat",
  wechatHint: "Copiar el mensaje y abrir WeChat",
  wechatCopied: "Mensaje copiado. Péguelo en WeChat y envíelo al cliente.",
  wechatNoApp: "No se pudo abrir WeChat. Abra la app y pegue el mensaje.",
  offline: "Sin conexión: WhatsApp requiere internet",
  noDue: "Sin fecha de vencimiento",
});

const { currentLang } = useI18n();
const { showToast } = useNotifications();
const { exportClientMovements } = useExports();
const exportSheetOpen = ref(false);

const handleMovementsExportConfirm = async ({ lang, format }) => {
  exportSheetOpen.value = false;
  if (!isMobileOnline.value) {
    showToast(localize("Sin conexión: exportar movimientos requiere conexión."), "error");
    return;
  }
  try {
    const ok = await exportClientMovements({ lang, format });
    if (ok) showToast(localize("Lista descargada"), "success");
    else showToast(localize("Error de descarga"), "error");
  } catch (error) {
    showToast(localize("Error de descarga"), "error");
  }
};

const EMPTY_TOTALS = { total_debt: 0, total_overdue: 0, client_count: 0 };
const collectionsQuery = useQuery({
  queryKey: ["mobile", "collections"],
  enabled: computed(() => props.open),
  staleTime: 0,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/clients/collections");
    if (!res.ok) throw new Error("collections_load_failed");
    const data = res.data || {};
    return {
      items: Array.isArray(data.items) ? data.items : [],
      totals: {
        total_debt: Number(data.total_debt || 0),
        total_overdue: Number(data.total_overdue || 0),
        client_count: Number(data.client_count || 0),
      },
    };
  },
});

const rows = computed(() => collectionsQuery.data.value?.items || []);
const totals = computed(() => collectionsQuery.data.value?.totals || EMPTY_TOTALS);

const paymentAccessQuery = useQuery({
  queryKey: ["mobile", "payments-access"],
  enabled: computed(() => props.open),
  staleTime: 5 * 60_000,
  queryFn: async () => {
    const res = await fetchMobileCached("/api/mobile/payments/access");
    if (!res.ok) return false;
    return Boolean(res.data?.can_write);
  },
});
const canPay = computed(() => Boolean(paymentAccessQuery.data.value));

const isLoading = computed(() => collectionsQuery.isPending.value && !rows.value.length);
const isRefreshing = computed(() => collectionsQuery.isFetching.value && rows.value.length > 0);
const loadError = computed(() => collectionsQuery.isError.value);
const filter = ref("all");

const paymentOpen = ref(false);
const statementOpen = ref(false);
const activeClient = ref(null);

const filterOptions = computed(() => [
  { key: "all", label: labels.filterAll, count: rows.value.length },
  {
    key: "overdue",
    label: labels.filterOverdue,
    tone: "danger",
    count: rows.value.filter((row) => row.status === "overdue").length,
  },
  {
    key: "upcoming",
    label: labels.filterUpcoming,
    tone: "warning",
    count: rows.value.filter((row) => row.status === "upcoming").length,
  },
]);

// 没有逾期时用 hero 展示总欠款，避免大片红色配 $0,00 误导
const hasOverdue = computed(() => Number(totals.value.total_overdue || 0) >= 0.01);
const bannerTone = computed(() => (hasOverdue.value ? "danger" : "hero"));
const bannerLabel = computed(() => (hasOverdue.value ? labels.overdue : labels.receivable));
const bannerValue = computed(() => (hasOverdue.value ? totals.value.total_overdue : totals.value.total_debt));

const filtered = computed(() => {
  if (filter.value === "overdue") return rows.value.filter((row) => row.status === "overdue");
  if (filter.value === "upcoming") return rows.value.filter((row) => row.status === "upcoming");
  return rows.value;
});

const badgeTone = (row) => {
  if (row.status === "overdue") return "danger";
  if (row.status === "upcoming") return "warning";
  return "neutral";
};

const badgeText = (row) => {
  if (row.status === "overdue") return localizeTemplate("Vencido {n} días", { n: row.max_overdue_days });
  if (row.next_due_date) return localizeTemplate("Vence {date}", { date: formatDateOnly(row.next_due_date) });
  return labels.noDue;
};

const formatDateOnly = (value) => formatMobileDateOnly(value, currentLang.value);

const toClient = (row) => ({
  id: row.client_id,
  name: row.client_name,
  store_name: row.store_name || "",
  phone: row.phone || "",
  debt: row.debt,
});

const load = () => collectionsQuery.refetch();

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    filter.value = "all";
  },
  { immediate: true },
);

const openPayment = (row) => {
  activeClient.value = toClient(row);
  paymentOpen.value = true;
};

const openStatement = (row) => {
  activeClient.value = toClient(row);
  statementOpen.value = true;
};

const handlePaymentSaved = () => {
  paymentOpen.value = false;
  emit("paid");
  load();
};

const canWhatsApp = (row) => Boolean(row.phone) && isMobileOnline.value;

const whatsappHint = (row) => {
  if (!row.phone) return labels.noPhone;
  if (!isMobileOnline.value) return labels.offline;
  return "";
};

const buildMessage = (row) => {
  const isOverdue = row.status === "overdue";
  const dueDateLabel =
    !isOverdue && row.next_due_date ? formatDateOnly(row.next_due_date) : "";
  return buildClientDebtReminderMessage(
    { name: row.client_name, store_name: row.store_name, debt: row.debt },
    {
      lang: currentLang.value || "es",
      overdueDays: isOverdue ? Number(row.max_overdue_days || 0) : 0,
      dueDateLabel,
    },
  );
};

const copyText = async (text) => {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (error) {
    // 继续走兜底
  }
  const textArea = document.createElement("textarea");
  textArea.value = text;
  textArea.style.position = "fixed";
  textArea.style.opacity = "0";
  textArea.setAttribute("readonly", "");
  document.body.appendChild(textArea);
  textArea.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch (error) {
    copied = false;
  }
  textArea.remove();
  return copied;
};

// 微信没有「带号码+预填文案」的官方链接，只能复制文案后唤起 App，由用户选客户粘贴。
const sendWeChat = async (row) => {
  const copied = await copyText(buildMessage(row));
  showToast(copied ? labels.wechatCopied : labels.wechatHint, copied ? "success" : "error");
  if (!copied) return;
  if (typeof window === "undefined" || !isMobileLayout()) return;
  // 微信只允许唤起 App，不能带联系人：Safari 会拦掉 iframe 里的自定义 scheme，
  // 所以直接跳 weixin://，再用「页面是否被切到后台」判断是不是真的打开了。
  let switched = false;
  const onHidden = () => {
    if (document.visibilityState === "hidden") switched = true;
  };
  document.addEventListener("visibilitychange", onHidden);
  window.location.href = "weixin://";
  setTimeout(() => {
    document.removeEventListener("visibilitychange", onHidden);
    if (!switched && document.visibilityState === "visible") {
      showToast(labels.wechatNoApp, "error");
    }
  }, 1800);
};

const sendWhatsApp = (row) => {
  if (!canWhatsApp(row)) {
    showToast(whatsappHint(row), "error");
    return;
  }
  const phone = normalizeWhatsAppPhone(row.phone);
  if (!phone) return;
  window.open(`https://wa.me/${phone}?text=${encodeURIComponent(buildMessage(row))}`, "_blank", "noopener");
};
</script>
