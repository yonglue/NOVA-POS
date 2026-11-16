<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <!-- 页面标题 -->

    <!-- 3 个核心 Tab -->
    <div class="border-b border-line mb-6">
      <nav class="flex flex-wrap gap-2" aria-label="Cierre de caja tabs">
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
        <div class="border-b pb-4">
          <h3 class="font-bold text-lg text-primary">{{ $tv('Sistema (Teórico)') }}</h3>
        </div>

        <div v-if="isLoading" class="text-center py-10 text-muted">Cargando...</div>
        
        <div v-else-if="theoretical" class="space-y-4">
          <div>
            <p class="text-xs font-bold text-muted uppercase mb-2">{{ $tv('Resumen de Ventas (Hoy)') }}</p>
            <div class="flex justify-between items-center py-1">
              <span class="text-sm text-secondary">{{ $tv('Ventas Totales') }}</span>
              <span class="font-mono font-bold text-primary">${{ (theoretical.summary?.total_sales_usd || 0).toFixed(2) }}</span>
            </div>
            <div class="flex justify-between items-center py-1">
              <span class="text-sm text-secondary">{{ $tv("Reembolsos (-)") }}</span>
              <span class="font-mono font-bold text-rose-500">${{ (theoretical.summary?.total_refund_usd || 0).toFixed(2) }}</span>
            </div>
          </div>

          <div class="bg-surface-raised p-4 rounded-xl space-y-2 border border-line">
            <p class="text-xs font-bold text-muted uppercase mb-2">{{ $tv('Flujo de Caja (Efectivo)') }}</p>
            <div class="flex justify-between items-center">
              <span class="text-sm text-secondary">{{ $tv("Cobros Fiado (+)") }}</span>
              <span class="font-mono font-bold text-blue-500">+${{ (theoretical.summary?.total_repaid_usd || 0).toFixed(2) }}</span>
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
              <BaseLabel>Efectivo USD</BaseLabel>
              <BaseInput v-model.number="actualValues.cashUsd" type="number" placeholder="0.00" />
            </div>
            <div class="w-24 pb-2 text-right">
              <span class="text-xs text-muted block">Esp: ${{ expected.cashUsd.toFixed(2) }}</span>
              <span class="text-xs font-bold" :class="diff.cashUsd === 0 ? 'text-emerald-600' : 'text-rose-600'">Diff: ${{ diff.cashUsd.toFixed(2) }}</span>
            </div>
          </div>

          <div class="flex items-end gap-3">
            <div class="flex-1">
              <BaseLabel>{{ $tv("Efectivo Bs") }}</BaseLabel>
              <BaseInput v-model.number="actualValues.cashBs" type="number" placeholder="0.00" />
            </div>
            <div class="w-24 pb-2 text-right">
              <span class="text-xs text-muted block">Esp: Bs {{ expected.cashBs.toFixed(2) }}</span>
              <span class="text-xs font-bold" :class="diff.cashBs === 0 ? 'text-emerald-600' : 'text-rose-600'">Diff: Bs {{ diff.cashBs.toFixed(2) }}</span>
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

          <div class="mt-4 p-4 rounded-xl border" :class="totalDiffStatus === 'ok' ? 'bg-emerald-50 border-emerald-200' : 'bg-rose-50 border-rose-200'">
            <div class="flex justify-between items-center mb-1">
              <span class="text-sm font-bold">{{ $tv('Diferencia Total (USD equiv)') }}</span>
              <span class="font-mono font-black text-lg" :class="totalDiffStatus === 'ok' ? 'text-emerald-600' : 'text-rose-600'">
                {{ totalDiffUSD > 0 ? '+' : '' }}${{ totalDiffUSD.toFixed(2) }}
              </span>
            </div>
            <p class="text-xs font-bold" :class="totalDiffStatus === 'ok' ? 'text-emerald-600' : 'text-rose-600'">
              {{ totalDiffStatus === 'ok' ? $tv('Sobrante / Cuadrado') : $tv('Faltante') }}
            </p>
          </div>

          <div class="mt-4 pt-4 border-t space-y-4">
            <div>
              <BaseLabel>Autorizado / Referencia</BaseLabel>
              <BaseInput v-model="authorizedBy" :placeholder="$tv('Ej: Gerente, cheque #123')" />
            </div>
            <button @click="submitArqueo" :disabled="isSubmitting" class="w-full py-3 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold transition-all disabled:opacity-50">
              {{ isSubmitting ? $tv('Procesando...') : $tv('Confirmar y Cerrar Caja') }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Tab 2: 今日赊账明细 -->
    <div v-if="activeTab === 'fiado'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <h3 class="font-bold text-lg text-primary mb-4">{{ $tv('Ventas a Crédito (Hoy)') }}</h3>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[800px]">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-3 px-4">{{ $tv('Orden') }}</th>
              <th class="py-3 px-4">{{ $tv("Cliente") }}</th>
              <th class="py-3 px-4 text-right">{{ $tv('Total Orden') }}</th>
              <th class="py-3 px-4 text-right">{{ $tv("Pagado") }}</th>
              <th class="py-3 px-4 text-right text-rose-600">{{ $tv('Deuda (Fiado)') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="order in fiadoOrders" :key="order.id">
              <td class="py-3 px-4 font-mono text-xs text-secondary">{{ order.order_no || order.id }}</td>
              <td class="py-3 px-4 font-bold text-primary">{{ order.client_name || 'Cliente General' }}</td>
              <td class="py-3 px-4 text-right font-mono">${{ Number(order.total_usd).toFixed(2) }}</td>
              <td class="py-3 px-4 text-right font-mono text-emerald-600">${{ Number(order.paid_amount_usd || 0).toFixed(2) }}</td>
              <td class="py-3 px-4 text-right font-mono font-bold text-rose-600">
                ${{ (Number(order.total_usd) - Number(order.paid_amount_usd || 0)).toFixed(2) }}
              </td>
            </tr>
            <tr v-if="fiadoOrders.length === 0">
              <td colspan="5" class="py-8 text-center text-muted">No hay ventas a crédito registradas hoy</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Tab 3: 历史记录 (平铺) -->
    <div v-if="activeTab === 'history'" class="bg-surface p-6 rounded-xl border border-line shadow-xs">
      <div class="flex flex-wrap items-center justify-between gap-4 mb-6">
        <h3 class="font-bold text-lg text-primary">{{ $tv('Historial de Cierres Z') }}</h3>
        <div class="flex items-center gap-3">
          <BaseDateRange v-model:start-date="historyStartDate" v-model:end-date="historyEndDate" />
          <button @click="fetchHistory" class="bg-accent hover:bg-accent-hover text-white px-4 py-2 rounded-lg text-sm font-bold transition-colors">{{ $tv('Filtrar') }}</button>
        </div>
      </div>
      
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-3 px-4">{{ $tv("Fecha / Hora") }}</th>
              <th class="py-3 px-4">{{ $tv("Operador") }}</th>
              <th class="py-3 px-4 text-right">{{ $tv('Esperado (USD)') }}</th>
              <th class="py-3 px-4 text-right">{{ $tv('Real (USD)') }}</th>
              <th class="py-3 px-4 text-center">{{ $tv("Diferencia") }}</th>
              <th class="py-3 px-4">{{ $tv("Notas / Autorizado") }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="record in historyRecords" :key="record.id" class="hover:bg-surface-raised transition-colors cursor-pointer" @click="openDetail(record)">
              <td class="py-3 px-4 font-mono text-xs text-secondary">{{ record.closed_at }}</td>
              <td class="py-3 px-4 font-bold text-primary">{{ record.operator }}</td>
              <td class="py-3 px-4 text-right font-mono text-secondary">${{ Number(record.system_cash_usd).toFixed(2) }}</td>
              <td class="py-3 px-4 text-right font-mono font-bold text-primary">${{ Number(record.actual_cash_usd).toFixed(2) }}</td>
              <td class="py-3 px-4 text-center font-mono font-bold">
                <span :class="Number(record.actual_cash_usd) - Number(record.system_cash_usd) < -0.01 ? 'text-rose-600' : 'text-emerald-600'">
                  {{ (Number(record.actual_cash_usd) - Number(record.system_cash_usd)) > 0 ? '+' : '' }}{{ (Number(record.actual_cash_usd) - Number(record.system_cash_usd)).toFixed(2) }}
                </span>
              </td>
              <td class="py-3 px-4 text-xs text-muted">{{ record.notes || '-' }}</td>
            </tr>
            <tr v-if="historyRecords.length === 0">
              <td colspan="6" class="py-8 text-center text-muted">{{ $tv('No hay arqueos registrados') }}</td>
            </tr>
          </tbody>
        </table>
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
            <p class="text-xl font-black" :class="Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd) < -0.01 ? 'text-rose-600' : 'text-emerald-600'">
              ${{ (Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd)).toFixed(2) }}
            </p>
          </div>
        </div>

        <div class="space-y-3">
          <h4 class="font-bold text-primary mb-2">{{ $tv('Desglose de Monedas') }}</h4>
          <table class="w-full text-left text-sm border-collapse">
            <thead>
              <tr class="bg-surface-raised text-xs text-muted">
                <th class="py-2 px-3">{{ $tv('Canal') }}</th>
                <th class="py-2 px-3 text-right">{{ $tv("Sistema") }}</th>
                <th class="py-2 px-3 text-right">{{ $tv("Real") }}</th>
                <th class="py-2 px-3 text-right">{{ $tv("Diferencia") }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr>
                <td class="py-2 px-3">Efectivo USD</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.system_cash_usd).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.actual_cash_usd).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  ${{ (Number(selectedRecord.actual_cash_usd) - Number(selectedRecord.system_cash_usd)).toFixed(2) }}
                </td>
              </tr>
              <tr>
                <td class="py-2 px-3">{{ $tv("Efectivo Bs") }}</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.system_cash_bs).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.actual_cash_bs).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_cash_bs) - Number(selectedRecord.system_cash_bs) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  Bs {{ (Number(selectedRecord.actual_cash_bs) - Number(selectedRecord.system_cash_bs)).toFixed(2) }}
                </td>
              </tr>
              <tr>
                <td class="py-2 px-3">Pago Móvil</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.system_pago_movil_bs || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.actual_pago_movil_bs || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_pago_movil_bs) - Number(selectedRecord.system_pago_movil_bs) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  Bs {{ (Number(selectedRecord.actual_pago_movil_bs || 0) - Number(selectedRecord.system_pago_movil_bs || 0)).toFixed(2) }}
                </td>
              </tr>
              <tr>
                <td class="py-2 px-3">Card POS</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.system_card_pos_bs || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">Bs {{ Number(selectedRecord.actual_card_pos_bs || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_card_pos_bs) - Number(selectedRecord.system_card_pos_bs) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  Bs {{ (Number(selectedRecord.actual_card_pos_bs || 0) - Number(selectedRecord.system_card_pos_bs || 0)).toFixed(2) }}
                </td>
              </tr>
              <tr>
                <td class="py-2 px-3">Zelle</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.system_zelle_usd || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.actual_zelle_usd || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_zelle_usd) - Number(selectedRecord.system_zelle_usd) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  ${{ (Number(selectedRecord.actual_zelle_usd || 0) - Number(selectedRecord.system_zelle_usd || 0)).toFixed(2) }}
                </td>
              </tr>
              <tr>
                <td class="py-2 px-3">USDT</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.system_usdt_usd || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono">${{ Number(selectedRecord.actual_usdt_usd || 0).toFixed(2) }}</td>
                <td class="py-2 px-3 text-right font-mono font-bold" :class="Number(selectedRecord.actual_usdt_usd) - Number(selectedRecord.system_usdt_usd) === 0 ? 'text-emerald-600' : 'text-rose-600'">
                  ${{ (Number(selectedRecord.actual_usdt_usd || 0) - Number(selectedRecord.system_usdt_usd || 0)).toFixed(2) }}
                </td>
              </tr>
            </tbody>
          </table>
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
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";

const { showToast } = useNotifications();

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
    const authNote = computed(() => `${localize("Autorizado/Ref:")} ${authorizedBy.value} | ${localize("Diferencia:")} $${diffTotal.value.toFixed(2)}`);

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
