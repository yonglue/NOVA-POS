<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <!-- 页面标题 -->

    <!-- 3 个核心 Tab -->
    <div class="border-b border-line mb-6">
      <nav class="flex flex-wrap gap-2" :aria-label="$tv('Cierre de caja tabs')">
        <button @click="activeTab = 'operation'" :class="tabClass('operation')">{{ $tv('Cierre Diario (Efectivo)') }}</button>
        <button @click="activeTab = 'fiado'" :class="tabClass('fiado')">{{ $tv('Cuentas por Cobrar (Fiado)') }}</button>
        <button @click="activeTab = 'history'" :class="tabClass('history')">
          {{ $tv("Historial") }}
        </button>
      </nav>
    </div>

    <!-- Tab 1: 实收日结 -->
    <div v-if="activeTab === 'operation'" class="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
      <!-- 左列：系统理论账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="border-b border-line pb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Sistema (Teórico)') }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv('Datos calculados desde las ventas, cobros y gastos del día.') }}</p>
          </div>
          <BaseDateRange
            v-model:start-date="selectedDate"
            mode="single"
            :clearable="false"
            test-id="cash-close-date"
            @change="fetchTheoretical"
          />
        </div>

        <div v-if="isLoading" class="text-center py-10 text-muted">{{ $tv('Cargando...') }}</div>

        <div v-else-if="theoretical" class="space-y-4">
          <div class="grid grid-cols-2 gap-3">
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Ventas Totales') }}</p>
              <p class="font-mono font-black text-primary text-lg mt-1">{{ formatMoney(theoretical.summary?.total_sales_usd) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Ticket Promedio') }}</p>
              <p class="font-mono font-black text-primary text-lg mt-1">
                {{ formatMoney(theoretical.summary?.ticket_count ? theoretical.summary.total_sales_usd / theoretical.summary.ticket_count : 0) }}
              </p>
            </div>
          </div>

          <div class="bg-surface-raised p-4 rounded-lg space-y-1.5 border border-line">
            <p class="text-[10px] font-bold text-muted uppercase mb-1">{{ $tv('Resumen del día') }}</p>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv('Ventas Totales') }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(theoretical.summary?.total_sales_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Reembolsos (-)") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(theoretical.summary?.total_refund_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Cobros Fiado (+)") }}</span>
              <span class="font-mono font-bold text-accent">+{{ formatMoney(theoretical.summary?.total_repaid_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5">
              <span class="text-secondary">{{ $tv("Gastos (-)") }}</span>
              <span class="font-mono font-bold text-danger">-{{ formatMoney(theoretical.summary?.total_expenses_usd) }}</span>
            </div>
            <div class="flex justify-between text-sm py-0.5 border-t border-line pt-2 mt-1">
              <span class="font-bold text-primary">{{ $tv('Flujo neto del día') }}</span>
              <span class="font-mono font-black text-primary">{{ formatMoney(theoretical.summary?.net_cash_flow_usd) }}</span>
            </div>
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">{{ $tv('Base imponible') }}</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney((theoretical.summary?.total_sales_usd || 0) - (theoretical.summary?.total_iva_usd || 0)) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">IVA</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney(theoretical.summary?.total_iva_usd) }}</p>
            </div>
            <div class="bg-surface-raised border border-line rounded-lg p-3">
              <p class="text-[10px] font-bold text-muted uppercase">IGTF</p>
              <p class="font-mono font-bold text-primary mt-1">{{ formatMoney(theoretical.summary?.total_igtf_usd) }}</p>
            </div>
          </div>

          <div class="flex items-center justify-between text-xs text-muted">
            <span>{{ $tv('Tasa BCV') }}: <span class="font-mono font-bold text-primary">{{ formatNumber(theoretical.bcv_rate || 0, 2) }}</span></span>
            <span>{{ theoretical.summary?.ticket_count || 0 }} {{ $tv('tickets') }}</span>
          </div>

          <div v-if="alreadyClosed" class="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-xs text-warning font-bold">
            {{ $tv('Ya existe un cierre para esta fecha') }} (Z-{{ alreadyClosed }}). {{ $tv('Puede registrar otro turno.') }}
          </div>
        </div>
      </div>

      <!-- 右列：实际盘点账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
        <div class="border-b border-line pb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 class="font-bold text-lg text-primary">{{ $tv('Conteo Físico (Real)') }}</h3>
            <p class="text-xs text-muted mt-0.5">{{ $tv('Cuente cada canal; la diferencia se calcula al escribir.') }}</p>
          </div>
          <div class="flex items-center gap-2">
            <AppButton variant="secondary" size="sm" @click="fillFromSystem">{{ $tv('Usar sistema') }}</AppButton>
            <AppButton variant="ghost" size="sm" @click="clearActual">{{ $tv('Limpiar') }}</AppButton>
          </div>
        </div>

        <div class="overflow-hidden rounded-lg border border-line">
          <div class="grid grid-cols-[1fr_88px_104px_92px] bg-surface-muted text-[10px] font-bold text-muted uppercase px-3 py-2 gap-2">
            <span>{{ $tv('Canal') }}</span>
            <span class="text-right">{{ $tv('Sistema') }}</span>
            <span class="text-right">{{ $tv('Real') }}</span>
            <span class="text-right">{{ $tv('Diferencia') }}</span>
          </div>
          <div
            v-for="ch in channels"
            :key="ch.key"
            class="grid grid-cols-[1fr_88px_104px_92px] items-center gap-2 px-3 py-1.5 border-t border-line/60"
          >
            <span class="text-sm text-secondary">{{ ch.label }}</span>
            <span class="text-right font-mono text-xs text-muted">{{ ch.unit }}{{ formatNumber(ch.expected, 2) }}</span>
            <input
              v-model.number="actualValues[ch.key]"
              type="number"
              step="0.01"
              min="0"
              :placeholder="'0.00'"
              class="w-full h-8 rounded border border-line bg-surface px-2 text-right font-mono text-xs text-primary outline-none focus:border-accent"
            />
            <span
              class="text-right font-mono text-xs font-bold"
              :class="rowDiffClass(ch)"
            >
              {{ rowDiffText(ch) }}
            </span>
          </div>
        </div>

        <div
          class="p-4 rounded-lg border"
          :class="totalDiffStatus === 'ok' ? 'bg-success/10 border-success/40' : totalDiffStatus === 'error' ? 'bg-danger/10 border-danger/40' : 'bg-surface-raised border-line'"
        >
          <div class="flex justify-between items-center">
            <span class="text-sm font-bold">{{ $tv('Diferencia Total (USD equiv)') }}</span>
            <span
              class="font-mono font-black text-lg"
              :class="totalDiffStatus === 'ok' ? 'text-success' : totalDiffStatus === 'error' ? 'text-danger' : 'text-muted'"
            >
              {{ totalDiff > 0 ? '+' : '' }}{{ formatMoney(totalDiff) }}
            </span>
          </div>
          <p class="text-[11px] mt-1" :class="totalDiffStatus === 'ok' ? 'text-success' : totalDiffStatus === 'error' ? 'text-danger' : 'text-muted'">
            {{ $tv(totalDiffLabel) }}
            <span class="text-muted font-normal"> · {{ countedChannels }}/{{ channels.length }} {{ $tv('canales contados') }}</span>
          </p>
        </div>

        <div class="pt-1 space-y-3">
          <div>
            <BaseLabel>{{ $tv('Autorizado / Referencia') }}</BaseLabel>
            <BaseInput
              v-model="authorizedBy"
              :placeholder="$tv('Requerido si hay diferencia: gerente, cheque, motivo…')"
              :class="needsAuthorization ? 'border-danger' : ''"
            />
            <p v-if="needsAuthorization" class="text-[11px] text-danger mt-1">
              {{ $tv('Hay diferencia: indique quién autoriza o el motivo.') }}
            </p>
          </div>
          <AppButton
            variant="primary"
            size="lg"
            block
            write-action
            :loading="isSubmitting"
            :disabled="!canSubmit"
            @click="submitArqueo"
          >
            {{ isSubmitting ? $tv('Procesando...') : $tv('Confirmar y Cerrar Caja') }}
          </AppButton>
          <p class="text-[11px] text-muted text-center">
            {{ $tv('Al cerrar se archiva el arqueo (Cierre Z) y se genera el acta en PDF.') }}
          </p>
        </div>
      </div>
    </div>

    <!-- Tab 2: 今日赊账明细 -->
    <div v-if="activeTab === 'fiado'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <h3 class="font-bold text-lg text-primary mb-4">{{ $tv('Ventas a Crédito (Hoy)') }}</h3>
            <div class="overflow-x-auto">
        <BaseTable
          :columns="fiadoColumns"
          :data="fiadoOrders"
          embedded
          min-width="min-w-[800px]"
          :empty-text="$tv('No hay ventas a crédito registradas hoy')"
          :empty-icon="HandCoins"
        >
          <template #cell-order_no="{ row: order }">
            <span class="font-mono text-xs text-secondary">
              {{ order.orderId || order.order_no || order.dbId }}
            </span>
          </template>
          <template #cell-client_name="{ row: order }">
            <span class="font-bold text-primary">
              {{ order.clientName || order.client_name || 'Consumidor final' }}
            </span>
          </template>
          <template #cell-total_usd="{ row: order }">
            <span class="font-mono">{{ formatMoney(order.total_usd) }}</span>
          </template>
          <template #cell-paid="{ row: order }">
            <span class="font-mono text-success">{{ formatMoney(order.paid_amount_usd || 0) }}</span>
          </template>
          <template #cell-debt="{ row: order }">
            <span class="font-mono font-bold text-danger">
              {{ formatMoney(Number(order.total_usd) - Number(order.paid_amount_usd || 0)) }}
            </span>
          </template>
        </BaseTable>
      </div>
    </div>

    <!-- Tab 3: 历史记录 (平铺) -->
    <div v-if="activeTab === 'history'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-4 mb-6">
        <h3 class="font-bold text-lg text-primary">{{ $tv('Historial de Cierres Z') }}</h3>
        <div class="flex items-center gap-3">
          <BaseDateRange v-model:start-date="historyStartDate" v-model:end-date="historyEndDate" />
          <AppButton variant="secondary" size="md" :icon="Search" @click="fetchHistory">{{ $tv('Filtrar') }}</AppButton>
        </div>
      </div>
      
            <div class="overflow-x-auto">
        <BaseTable
          :columns="historyColumns"
          :data="historyRecords"
          embedded
          min-width="min-w-[900px]"
          :empty-text="$tv('No hay arqueos registrados')"
          :empty-icon="ClipboardList"
          @row-click="openDetail"
        >
          <template #cell-closed_at="{ row: record }">
            <span class="font-mono text-xs text-secondary">{{ record.closed_at }}</span>
          </template>
          <template #cell-operator="{ row: record }">
            <span class="font-bold text-primary">{{ record.operator }}</span>
          </template>
          <template #cell-system_cash_usd="{ row: record }">
            <span class="font-mono text-secondary">{{ formatMoney(record.system_cash_usd) }}</span>
          </template>
          <template #cell-actual_cash_usd="{ row: record }">
            <span class="font-mono font-bold text-primary">{{ formatMoney(record.actual_cash_usd) }}</span>
          </template>
          <template #cell-diff="{ row: record }">
            <span
              class="font-mono font-bold"
              :class="cashDiff(record) < -0.01 ? 'text-danger' : 'text-success'"
            >{{ cashDiff(record) > 0 ? '+' : '' }}{{ formatMoney(cashDiff(record)) }}</span>
          </template>
          <template #cell-notes="{ row: record }">
            <span class="text-xs text-muted">{{ record.notes || '-' }}</span>
          </template>
          <template #cell-actions="{ row: record }">
            <AppButton
              variant="secondary"
              size="xs"
              icon-only
              :icon="FileText"
              :tooltip="$tv('Acta de cierre (A4)')"
              @click.stop="openShiftPdf(record.id)"
            />
          </template>
        </BaseTable>
      </div>
    </div>

    <!-- 🚨 点击历史记录弹出的详情 Modal -->
    <BaseModal
      :visible="detailModalVisible"
      :title="$tv('Detalle del Arqueo (Cierre Z)')"
      size="lg"
      @close="detailModalVisible = false"
    >
      <div v-if="selectedRecord" class="p-6 space-y-6">
        <div class="flex justify-between items-center border-b pb-4">
          <div>
            <p class="text-sm text-muted">{{ $tv("Operador:") }} <span class="font-bold text-primary">{{ selectedRecord.operator }}</span></p>
            <p class="text-sm text-muted">{{ $tv("Fecha:") }} <span class="font-mono text-primary">{{ selectedRecord.closed_at }}</span></p>
          </div>
          <div class="text-right">
            <p class="text-sm text-muted">{{ $tv("Diferencia Total") }}</p>
            <p class="text-xl font-black" :class="Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd) < -0.01 ? 'text-danger' : 'text-success'">
              {{ formatMoney(cashDiff(selectedRecord)) }}
            </p>
          </div>
        </div>

        <div class="space-y-3">
          <h4 class="font-bold text-primary mb-2">{{ $tv('Desglose de Monedas') }}</h4>
                    <BaseTable
            :columns="breakdownColumns"
            :data="breakdownRows"
            embedded
            min-width="min-w-[520px]"
            :empty-text="$tv('Sin datos de arqueo')"
            :empty-icon="Coins"
          >
            <template #cell-channel="{ row }">
              <span>{{ row.channel }}</span>
            </template>
            <template #cell-system="{ row }">
              <span class="font-mono">{{ row.unit }}{{ formatNumber(row.system) }}</span>
            </template>
            <template #cell-actual="{ row }">
              <span class="font-mono">{{ row.unit }}{{ formatNumber(row.actual) }}</span>
            </template>
            <template #cell-diff="{ row }">
              <span
                class="font-mono font-bold"
                :class="row.diff === 0 ? 'text-success' : 'text-danger'"
              >{{ row.unit }}{{ formatNumber(row.diff) }}</span>
            </template>
          </BaseTable>
        </div>

        <div class="bg-surface-raised p-4 rounded-xl border border-line">
          <p class="text-xs font-bold text-muted uppercase mb-1">{{ $tv("Notas / Autorizado") }}</p>
          <p class="text-sm text-primary">{{ selectedRecord.notes || 'Sin notas' }}</p>
        </div>
      </div>
    </BaseModal>

    <!-- 统一 PDF 预览：Cierre Z 单据 -->
    <PdfPreviewModal
      v-model:visible="pdfVisible"
      :src="pdfUrl"
      :title="pdfTitle"
      :filename="pdfName"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from "vue";
import PageHeader from "./ui/PageHeader.vue";
import BaseInput from "./ui/BaseInput.vue";
import BaseLabel from "./ui/BaseLabel.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseModal from "./ui/BaseModal.vue";
import BaseTable from "./ui/BaseTable.vue";
import AppButton from "./ui/AppButton.vue";
import { HandCoins, ClipboardList, Coins, Search, FileText } from "lucide-vue-next";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { localize } from "../composables/useI18n";

const { showToast } = useNotifications();

// 现金差额（实际 - 系统），历史表和明细表共用
const cashDiff = (record) =>
  Number(record.actual_cash_usd || 0) - Number(record.system_cash_usd || 0);

const fiadoColumns = computed(() => [
  { key: "order_no", label: localize("Orden"), headerClass: "px-3", cellClass: "px-3" },
  { key: "client_name", label: localize("Cliente"), headerClass: "px-3", cellClass: "px-3" },
  { key: "total_usd", label: localize("Total Orden"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "paid", label: localize("Pagado"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "debt", label: localize("Deuda (Fiado)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const historyColumns = computed(() => [
  { key: "closed_at", label: localize("Fecha / Hora"), headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: localize("Operador"), headerClass: "px-3", cellClass: "px-3" },
  { key: "system_cash_usd", label: localize("Esperado (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual_cash_usd", label: localize("Real (USD)"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "notes", label: localize("Notas / Autorizado"), headerClass: "px-3", cellClass: "px-3" },
  { stickyRight: true, key: "actions", label: "", align: "center", headerClass: "px-3 w-16", cellClass: "px-3" },
]);

const breakdownColumns = computed(() => [
  { key: "channel", label: localize("Canal"), headerClass: "px-3", cellClass: "px-3" },
  { key: "system", label: localize("Sistema"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: localize("Real"), align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: localize("Diferencia"), align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

// 结算渠道明细：把 6 个支付渠道从记录里拉平成行，交给 BaseTable 渲染
const breakdownRows = computed(() => {
  const r = selectedRecord.value;
  if (!r) return [];
  const pairs = [
    { channel: "Efectivo USD", unit: "$", system: r.system_cash_usd, actual: r.actual_cash_usd },
    { channel: "Efectivo Bs", unit: "Bs ", system: r.system_cash_bs, actual: r.actual_cash_bs },
    { channel: "Pago Móvil", unit: "Bs ", system: r.system_pago_movil_bs || 0, actual: r.actual_pago_movil_bs || 0 },
    { channel: "Card POS", unit: "Bs ", system: r.system_card_pos_bs || 0, actual: r.actual_card_pos_bs || 0 },
    { channel: "Zelle", unit: "$", system: r.system_zelle_usd || 0, actual: r.actual_zelle_usd || 0 },
    { channel: "USDT", unit: "$", system: r.system_usdt_usd || 0, actual: r.actual_usdt_usd || 0 },
  ];
  return pairs.map((x) => ({
    ...x,
    diff: Number(x.actual || 0) - Number(x.system || 0),
  }));
});

const activeTab = ref("operation");
const tabClass = (tab) => [
  "border-b-2 px-4 py-3 text-sm font-bold transition-colors cursor-pointer",
  activeTab.value === tab
    ? "border-accent text-accent dark:text-accent"
    : "border-transparent text-muted hover:text-primary",
];

const selectedDate = ref(new Date().toLocaleDateString("en-CA"));
const theoretical = ref(null);
const isLoading = ref(false);
const isSubmitting = ref(false);
const authorizedBy = ref("");

// null = 还没数；不要预填系统值，否则“盘不盘都一样”
const actualValues = ref({
  cashUsd: null, cashBs: null, pagoMovil: null, cardPos: null, transfer: null, zelle: null, usdt: null
});

const isCounted = (key) => actualValues.value[key] !== null && actualValues.value[key] !== "";

const channels = computed(() => [
  { key: "cashUsd", label: localize("Efectivo USD"), unit: "$", expected: Number(expected.value.cashUsd || 0) },
  { key: "cashBs", label: localize("Efectivo Bs"), unit: "Bs ", expected: Number(expected.value.cashBs || 0) },
  { key: "pagoMovil", label: localize("Pago Móvil"), unit: "Bs ", expected: Number(expected.value.pagoMovil || 0) },
  { key: "cardPos", label: localize("Card POS"), unit: "Bs ", expected: Number(expected.value.cardPos || 0) },
  { key: "transfer", label: localize("Transferencia"), unit: "Bs ", expected: Number(expected.value.transferBs || 0) },
  { key: "zelle", label: localize("Zelle"), unit: "$", expected: Number(expected.value.zelle || 0) },
  { key: "usdt", label: localize("USDT"), unit: "$", expected: Number(expected.value.usdt || 0) },
]);

const countedChannels = computed(() => channels.value.filter((c) => isCounted(c.key)).length);

const fillFromSystem = () => {
  channels.value.forEach((c) => {
    actualValues.value[c.key] = Number(c.expected.toFixed(2));
  });
};

const clearActual = () => {
  channels.value.forEach((c) => (actualValues.value[c.key] = null));
  authorizedBy.value = "";
};

const rowDiff = (ch) => {
  if (!isCounted(ch.key)) return null;
  const actual = Number(actualValues.value[ch.key]) || 0;
  return Math.round((actual - ch.expected) * 100) / 100;
};

const rowDiffText = (ch) => {
  const d = rowDiff(ch);
  if (d === null) return "—";
  return `${ch.unit}${d > 0 ? "+" : ""}${formatNumber(d, 2)}`;
};

const rowDiffClass = (ch) => {
  const d = rowDiff(ch);
  if (d === null) return "text-muted";
  return Math.abs(d) < 0.005 ? "text-success" : "text-danger";
};

const alreadyClosed = ref(null); // 同一天已有 Z 记录时提示（允许继续开新 turno）

const fiadoOrders = ref([]);
const historyStartDate = ref("");
const historyEndDate = ref("");
const historyRecords = ref([]);

// 详情弹窗逻辑
const detailModalVisible = ref(false);
const selectedRecord = ref(null);

const openDetail = (record) => {
  selectedRecord.value = record;
  detailModalVisible.value = true;
};

const expected = computed(() => {
  const drawer = theoretical.value?.expected_cash_drawer || {};
  return {
    cashUsd: drawer.cashUsd || 0,
    cashBs: drawer.cashBs || 0,
    pagoMovil: drawer.pagoMovil || 0,
    cardPos: drawer.cardPos || 0,
    zelle: drawer.zelle || 0,
    usdt: drawer.usdt || 0,
    transferBs: drawer.transferBs || 0
  };
});

const diff = computed(() => {
  return {
    cashUsd: (actualValues.value.cashUsd || 0) - expected.value.cashUsd,
    cashBs: (actualValues.value.cashBs || 0) - expected.value.cashBs,
  };
});

const fetchTheoretical = async () => {
  isLoading.value = true;
  try {
    const res = await apiFetch(`/api/reports/daily-close?date=${selectedDate.value}`);
    if (res.ok) {
      theoretical.value = await res.json();
      // 不再预填实盘：系统值只做参考，必须真的数过才参与差额
    }
  } catch (e) {
    showToast("Error al cargar datos teóricos", "error");
  } finally {
    isLoading.value = false;
  }
};

const fetchFiadoOrders = async () => {
  try {
    const todayStr = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' });
    const res = await apiFetch(`/api/pos/orders?start_date=${todayStr}`);
    if (res.ok) {
      const data = await res.json();
      const orders = Array.isArray(data) ? data : data.items || [];
      fiadoOrders.value = orders.filter(o => o.payment_status === 'UNPAID' || o.payment_status === 'PARTIAL');
    }
  } catch (e) {
    console.error("Error fetching fiado orders", e);
  }
};

// 单据预览（复用统一 PDF 预览组件）
const pdfVisible = ref(false);
const pdfUrl = ref("");
const pdfTitle = ref("");
const pdfName = ref("");

const openShiftPdf = async (recordId) => {
  try {
    const res = await apiFetch(`/api/pos/shift-records/${recordId}/pdf`);
    if (!res.ok) throw new Error(await readApiError(res));
    if (!(res.headers.get("content-type") || "").includes("pdf"))
      throw new Error("El acta no se generó (respuesta no PDF).");
    const blob = await res.blob();
    if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value);
    pdfUrl.value = URL.createObjectURL(blob);
    pdfName.value = `cierre_z_${recordId}.pdf`;
    pdfTitle.value = `${localize("Acta de Cierre de Caja")} Z-${recordId}`;
    pdfVisible.value = true;
  } catch (e) {
    showToast(e.message || "No se pudo abrir el acta", "error");
  }
};

const fetchHistory = async () => {
  try {
    let url = "/api/pos/shift-records";
    const params = new URLSearchParams();
    if (historyStartDate.value) params.append("start_date", historyStartDate.value);
    if (historyEndDate.value) params.append("end_date", historyEndDate.value);
    if (params.toString()) url += `?${params.toString()}`;

    const res = await apiFetch(url);
    if (res.ok) {
      historyRecords.value = await res.json();
      const sameDay = historyRecords.value.find((r) => String(r.closed_at || "").startsWith(selectedDate.value));
      alreadyClosed.value = sameDay ? sameDay.id : null;
    }
  } catch (e) {
    console.error("Error fetching history", e);
  }
};

// 只累计“已盘点”的渠道，未数的渠道不参与差额，避免开局就显示大额短缺
const totalDiff = computed(() => {
  if (!theoretical.value) return 0;
  const rate = Number(theoretical.value.bcv_rate) || 1;
  let sum = 0;
  channels.value.forEach((ch) => {
    const d = rowDiff(ch);
    if (d === null) return;
    sum += ch.unit === "Bs " ? d / rate : d;
  });
  return Math.round(sum * 100) / 100;
});

const totalDiffStatus = computed(() => {
  if (countedChannels.value === 0) return "pending";
  return Math.abs(totalDiff.value) < 0.01 ? "ok" : "error";
});
const totalDiffLabel = computed(() => {
  if (totalDiffStatus.value === "pending") return "Pendiente de conteo";
  if (totalDiffStatus.value === "ok") return "Cuadrado";
  return totalDiff.value > 0 ? "Sobrante" : "Faltante";
});
const needsAuthorization = computed(() => totalDiffStatus.value === "error" && !authorizedBy.value.trim());
const canSubmit = computed(() => {
  if (!theoretical.value || isSubmitting.value) return false;
  // 现金抽屉必须实际点过，不能空白提交
  return isCounted("cashUsd") && isCounted("cashBs") && !needsAuthorization.value;
});

const submitArqueo = async () => {
  if (!canSubmit.value) return;
  isSubmitting.value = true;
  try {
    const authNote = `${localize("Autorizado/Ref:")} ${authorizedBy.value.trim() || "-"} | ${localize("Diferencia:")} ${formatMoney(totalDiff.value)} | ${localize("Contados:")} ${countedChannels.value}/${channels.value.length}`;

    const payload = {
      bcv_rate: theoretical.value?.bcv_rate || 1,
      system_base_amount_usd: theoretical.value?.summary?.total_sales_usd || 0,
      system_tax_amount_usd: theoretical.value?.summary?.total_iva_usd || 0,
      system_igtf_amount_usd: theoretical.value?.summary?.total_igtf_usd || 0,
      system_total_usd: theoretical.value?.summary?.total_sales_usd || 0,
      
      system_cash_usd: expected.value.cashUsd,
      system_cash_bs: expected.value.cashBs,
      system_card_pos_bs: expected.value.cardPos,
      system_pago_movil_bs: expected.value.pagoMovil,
      system_zelle_usd: expected.value.zelle,
      system_transfer_bs: expected.value.transferBs,
      system_usdt_usd: expected.value.usdt,

      actual_cash_usd: Number(actualValues.value.cashUsd) || 0,
      actual_cash_bs: Number(actualValues.value.cashBs) || 0,
      actual_card_pos_bs: Number(actualValues.value.cardPos) || 0,
      actual_pago_movil_bs: Number(actualValues.value.pagoMovil) || 0,
      actual_zelle_usd: Number(actualValues.value.zelle) || 0,
      actual_transfer_bs: Number(actualValues.value.transfer) || 0,
      actual_usdt_usd: Number(actualValues.value.usdt) || 0,
      
      notes: authNote
    };

    const res = await apiFetch("/api/pos/shift-handover", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      const data = await res.json().catch(() => ({}));
      showToast("Cierre de caja exitoso", "success");
      authorizedBy.value = "";
      clearActual();
      await fetchTheoretical();
      await fetchHistory();
      if (data.id) openShiftPdf(data.id);
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    console.error(e);
    showToast("Error de red", "error");
  } finally {
    isSubmitting.value = false;
  }
};

onMounted(() => {
  fetchTheoretical();
  fetchFiadoOrders();
  fetchHistory();
});
</script>
