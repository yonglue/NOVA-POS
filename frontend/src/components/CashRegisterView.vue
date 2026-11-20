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
    <div v-if="activeTab === 'operation'" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <!-- 左列：系统理论账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-xs space-y-4">
        <div class="border-b pb-4 flex flex-wrap items-center justify-between gap-2">
          <h3 class="font-bold text-lg text-primary">{{ $tv('Sistema (Teórico)') }}</h3>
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
          <div>
            <p class="text-xs font-bold text-muted uppercase mb-2">{{ $tv('Resumen de Ventas (Hoy)') }}</p>
            <div class="flex justify-between items-center py-1">
              <span class="text-sm text-secondary">{{ $tv('Ventas Totales') }}</span>
              <span class="font-mono font-bold text-primary">{{ formatMoney(theoretical.summary?.total_sales_usd) }}</span>
            </div>
            <div class="flex justify-between items-center py-1">
              <span class="text-sm text-secondary">{{ $tv("Reembolsos (-)") }}</span>
              <span class="font-mono font-bold text-danger">{{ formatMoney(theoretical.summary?.total_refund_usd) }}</span>
            </div>
          </div>

          <div class="bg-surface-raised p-4 rounded-xl space-y-2 border border-line">
            <p class="text-xs font-bold text-muted uppercase mb-2">{{ $tv('Flujo de Caja (Efectivo)') }}</p>
            <div class="flex justify-between items-center">
              <span class="text-sm text-secondary">{{ $tv("Cobros Fiado (+)") }}</span>
              <span class="font-mono font-bold text-accent">+{{ formatMoney(theoretical.summary?.total_repaid_usd) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 右列：实际盘点账 -->
      <div class="bg-surface p-6 rounded-xl border border-line shadow-xs space-y-4">
        <div class="border-b pb-4">
          <h3 class="font-bold text-lg text-primary">{{ $tv('Conteo Físico (Real)') }}</h3>
        </div>

        <div class="space-y-4">
          <div class="flex items-end gap-3">
            <div class="flex-1">
              <BaseLabel>{{ $tv('Efectivo USD') }}</BaseLabel>
              <BaseInput v-model.number="actualValues.cashUsd" type="number" placeholder="0.00" />
            </div>
            <div class="w-24 pb-2 text-right">
              <span class="text-xs text-muted block">{{ $tv('Esp:') }} {{ formatMoney(expected.cashUsd) }}</span>
              <span class="text-xs font-bold" :class="diff.cashUsd === 0 ? 'text-success' : 'text-danger'">{{ $tv('Diff:') }} {{ formatMoney(diff.cashUsd) }}</span>
            </div>
          </div>

          <div class="flex items-end gap-3">
            <div class="flex-1">
              <BaseLabel>{{ $tv("Efectivo Bs") }}</BaseLabel>
              <BaseInput v-model.number="actualValues.cashBs" type="number" placeholder="0.00" />
            </div>
            <div class="w-24 pb-2 text-right">
              <span class="text-xs text-muted block">{{ $tv('Esp:') }} {{ formatBsAmount(expected.cashBs) }}</span>
              <span class="text-xs font-bold" :class="diff.cashBs === 0 ? 'text-success' : 'text-danger'">{{ $tv('Diff:') }} {{ formatBsAmount(diff.cashBs) }}</span>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3 mt-4">
            <div>
              <BaseLabel>{{ $tv('Pago Móvil (Bs)') }}</BaseLabel>
              <BaseInput v-model.number="actualValues.pagoMovil" type="number" placeholder="0.00" />
            </div>
            <div>
              <BaseLabel>{{ $tv('Card POS (Bs)') }}</BaseLabel>
              <BaseInput v-model.number="actualValues.cardPos" type="number" placeholder="0.00" />
            </div>
            <div>
              <BaseLabel>{{ $tv('Zelle (USD)') }}</BaseLabel>
              <BaseInput v-model.number="actualValues.zelle" type="number" placeholder="0.00" />
            </div>
            <div>
              <BaseLabel>{{ $tv('USDT (USD)') }}</BaseLabel>
              <BaseInput v-model.number="actualValues.usdt" type="number" placeholder="0.00" />
            </div>
          </div>

          <div class="mt-4 p-4 rounded-xl border" :class="totalDiffStatus === 'ok' ? 'bg-success/15 border-success' : 'bg-danger/15 border-danger'">
            <div class="flex justify-between items-center mb-1">
              <span class="text-sm font-bold">{{ $tv('Diferencia Total (USD equiv)') }}</span>
              <span class="font-mono font-black text-lg" :class="totalDiffStatus === 'ok' ? 'text-success' : 'text-danger'">
                {{ totalDiffUSD > 0 ? '+' : '' }}{{ formatMoney(totalDiffUSD) }}
              </span>
            </div>
            <p class="text-xs font-bold" :class="totalDiffStatus === 'ok' ? 'text-success' : 'text-danger'">
              {{ totalDiffStatus === 'ok' ? $tv('Sobrante / Cuadrado') : $tv('Faltante') }}
            </p>
          </div>

          <div class="mt-4 pt-4 border-t space-y-4">
            <div>
              <BaseLabel>{{ $tv('Autorizado / Referencia') }}</BaseLabel>
              <BaseInput v-model="authorizedBy" :placeholder="$tv('Ej: Gerente, cheque #123')" />
            </div>
            <AppButton variant="primary" size="lg" block write-action :loading="isSubmitting" @click="submitArqueo">
              {{ isSubmitting ? $tv('Procesando...') : $tv('Confirmar y Cerrar Caja') }}
            </AppButton>
          </div>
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
              {{ order.clientName || order.client_name || 'Cliente General' }}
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
import { HandCoins, ClipboardList, Coins, Search } from "lucide-vue-next";
import { formatMoney, formatNumber, formatBsAmount } from "../utils/money";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";

const { showToast } = useNotifications();

// 现金差额（实际 - 系统），历史表和明细表共用
const cashDiff = (record) =>
  Number(record.actual_cash_usd || 0) - Number(record.system_cash_usd || 0);

const fiadoColumns = computed(() => [
  { key: "order_no", label: "Orden", headerClass: "px-3", cellClass: "px-3" },
  { key: "client_name", label: "Cliente", headerClass: "px-3", cellClass: "px-3" },
  { key: "total_usd", label: "Total Orden", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "paid", label: "Pagado", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "debt", label: "Deuda (Fiado)", align: "right", headerClass: "px-3", cellClass: "px-3" },
]);

const historyColumns = computed(() => [
  { key: "closed_at", label: "Fecha / Hora", headerClass: "px-3", cellClass: "px-3" },
  { key: "operator", label: "Operador", headerClass: "px-3", cellClass: "px-3" },
  { key: "system_cash_usd", label: "Esperado (USD)", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual_cash_usd", label: "Real (USD)", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: "Diferencia", align: "center", headerClass: "px-3", cellClass: "px-3" },
  { key: "notes", label: "Notas / Autorizado", headerClass: "px-3", cellClass: "px-3" },
]);

const breakdownColumns = computed(() => [
  { key: "channel", label: "Canal", headerClass: "px-3", cellClass: "px-3" },
  { key: "system", label: "Sistema", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "actual", label: "Real", align: "right", headerClass: "px-3", cellClass: "px-3" },
  { key: "diff", label: "Diferencia", align: "right", headerClass: "px-3", cellClass: "px-3" },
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

const actualValues = ref({
  cashUsd: 0, cashBs: 0, pagoMovil: 0, cardPos: 0, zelle: 0, usdt: 0
});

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
      if (theoretical.value?.expected_cash_drawer) {
        actualValues.value.cashUsd = theoretical.value.expected_cash_drawer.cashUsd;
        actualValues.value.cashBs = theoretical.value.expected_cash_drawer.cashBs;
        actualValues.value.pagoMovil = theoretical.value.expected_cash_drawer.pagoMovil || 0;
        actualValues.value.cardPos = theoretical.value.expected_cash_drawer.cardPos || 0;
        actualValues.value.zelle = theoretical.value.expected_cash_drawer.zelle || 0;
        actualValues.value.usdt = theoretical.value.expected_cash_drawer.usdt || 0;
      }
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
    }
  } catch (e) {
    console.error("Error fetching history", e);
  }
};

const totalDiffUSD = computed(() => {
  if (!theoretical.value) return 0;
  const rate = theoretical.value.bcv_rate || 1;
  
  const actualTotal = 
    (actualValues.value.cashUsd || 0) + 
    (actualValues.value.zelle || 0) + 
    (actualValues.value.usdt || 0) + 
    ((actualValues.value.cashBs || 0) / rate) + 
    ((actualValues.value.cardPos || 0) / rate) + 
    ((actualValues.value.pagoMovil || 0) / rate);

  const expectedTotal = 
    expected.value.cashUsd + 
    expected.value.zelle + 
    expected.value.usdt + 
    (expected.value.cashBs / rate) + 
    (expected.value.cardPos / rate) + 
    (expected.value.pagoMovil / rate);

  return actualTotal - expectedTotal;
});

const totalDiffStatus = computed(() => Math.abs(totalDiffUSD.value) < 0.01 ? 'ok' : 'error');

const submitArqueo = async () => {
  isSubmitting.value = true;
  try {
    const diffTotal = totalDiffUSD.value;
    const authNote = computed(() => `${localize("Autorizado/Ref:")} ${authorizedBy.value} | ${localize("Diferencia:")} ${formatMoney(diffTotal.value)}`);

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
      
      actual_cash_usd: actualValues.value.cashUsd || 0,
      actual_cash_bs: actualValues.value.cashBs || 0,
      actual_card_pos_bs: actualValues.value.cardPos || 0,
      actual_pago_movil_bs: actualValues.value.pagoMovil || 0,
      actual_zelle_usd: actualValues.value.zelle || 0,
      actual_transfer_bs: 0,
      actual_usdt_usd: actualValues.value.usdt || 0,
      
      notes: authNote
    };

    const res = await apiFetch("/api/pos/shift-handover", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      showToast("Cierre de caja exitoso", "success");
      authorizedBy.value = "";
      fetchTheoretical();
      fetchHistory();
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
