<!-- src/components/pos/PosHistoryModal.vue -->
<template>
  <div
    v-if="visible"
    @click.self="$emit('close')"
    data-testid="pos-history-modal"
    class="fixed inset-0 bg-slate-900/40 backdrop-blur-md flex items-center justify-center z-50 p-6 cursor-pointer"
  >
    <div
      class="bg-surface/95 backdrop-blur-2xl rounded-xl shadow-2xl max-w-5xl w-full h-[88vh] max-h-[900px] overflow-hidden border border-white/80 flex flex-col cursor-default"
    >
      <!-- 头部 -->
      <div
        class="p-5 border-b border-line/60 flex items-center justify-between bg-surface/50 shrink-0"
      >
        <h3
          class="font-extrabold text-base text-primary flex items-center gap-2"
        >
          <span>{{ tExt.title }}</span>
        </h3>
        <button
          @click="$emit('close')"
          class="text-muted hover:text-primary text-base font-bold p-1 cursor-pointer"
        >
          ×
        </button>
      </div>

      <!-- 工具栏 (搜索与日期) -->
      <div
        class="p-4 border-b border-line/60 bg-surface/40 shrink-0 flex flex-wrap gap-4 items-center"
      >
        <div class="relative flex-1 min-w-[200px]">
          <Search class="absolute left-3.5 top-3 text-muted" :size="16" />
          <input
            v-model="searchQuery"
            type="text"
            :placeholder="$tv('Buscar Nro. / Cliente...')"
            class="w-full bg-surface border border-line rounded-xl pl-10 pr-4 py-2.5 text-xs outline-none focus:border-accent font-bold text-primary transition-colors"
          />
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <BaseDateRange
            v-model:start-date="startDate"
            v-model:end-date="endDate"
          />
          <button
            @click="setDateToday"
            class="px-3 py-2 bg-surface-muted hover:bg-slate-200 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ "Hoy" }}
          </button>
          <button
            @click="setDateAll"
            class="px-3 py-2 bg-surface-muted hover:bg-slate-200 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ "Todo el Historial" }}
          </button>
        </div>
      </div>

      <!-- 状态 Tabs -->
      <div
        class="px-5 py-3 border-b border-line/60 bg-surface/30 flex items-center gap-2 shrink-0"
      >
        <button
          @click="statusFilter = 'ALL'"
          :class="[
            'px-4 py-1.5 rounded-lg text-xs font-bold transition-all',
            statusFilter === 'ALL'
              ? 'bg-slate-800 text-white shadow-sm'
              : 'text-secondary hover:bg-surface-muted',
          ]"
        >
          {{ "Todo" }}
        </button>
        <button
          @click="statusFilter = 'COMPLETED'"
          :class="[
            'px-4 py-1.5 rounded-lg text-xs font-bold transition-all',
            statusFilter === 'COMPLETED'
              ? 'bg-emerald-600 dark:bg-emerald-700 text-white shadow-sm'
              : 'text-secondary hover:bg-surface-muted',
          ]"
        >
          {{ "Ventas Normales" }}
        </button>
        <button
          @click="statusFilter = 'REFUNDED'"
          :class="[
            'px-4 py-1.5 rounded-lg text-xs font-bold transition-all',
            statusFilter === 'REFUNDED'
              ? 'bg-rose-600 text-white shadow-sm'
              : 'text-secondary hover:bg-surface-muted',
          ]"
        >
          {{ $tv("Descargado de inventario") }}
        </button>
      </div>

      <!-- 列表区 -->
      <div
        class="flex-1 overflow-y-auto p-5 bg-surface/20 space-y-3 custom-scrollbar"
      >
        <div
          v-for="order in filteredOrders"
          :key="order.dbId"
          :class="[
            'p-4 rounded-xl border transition-all flex flex-wrap items-center justify-between gap-4 shadow-2xs',
            order.status === 'REFUNDED'
              ? 'bg-surface-raised/50 border-line opacity-60'
              : 'bg-surface/90 border-line/80 hover:bg-surface',
          ]"
        >
          <div class="space-y-1">
            <div
              class="font-black text-sm text-primary flex items-center gap-2 flex-wrap"
            >
              <span
                :class="[
                  'font-mono',
                  order.status === 'REFUNDED'
                    ? 'text-muted  line-through'
                    : 'text-accent dark:text-accent',
                ]"
                >{{ order.orderId }}</span
              >
              <span
                v-if="order.status === 'REFUNDED'"
                class="px-2 py-0.5 bg-rose-100 text-rose-700 dark:text-rose-400 text-[10px] font-black rounded border"
                >{{ `【${$tv("Descargado de inventario")}】` }}</span
              >
              <span>{{ order.clientName }}</span>
            </div>
            <div class="text-xs text-muted font-mono flex items-center gap-3">
              <span>{{ order.time }}</span>
              <span class="text-muted">|</span>
              <span
                >{{ "Operador" }}:
                <span class="font-bold text-primary">{{
                  order.operator || "Admin"
                }}</span></span
              >
            </div>
            <div v-if="order.items?.length" class="text-xs text-secondary">
              {{
                order.items
                  .map((item) => `${item.name} (${item.quantity} ${item.unit_label || ""})`)
                  .join(" · ")
              }}
            </div>
          </div>

          <div class="flex items-center gap-6">
            <div class="text-right">
              <div
                :class="[
                  'text-sm font-black font-mono',
                  order.status === 'REFUNDED'
                    ? 'text-muted  line-through'
                    : 'text-emerald-600 dark:text-emerald-400 dark:text-emerald-400',
                ]"
              >
                $ {{ Number(order.totalUsd || 0).toFixed(2) }}
              </div>
              <div class="text-[10px] text-muted font-bold uppercase">
                {{ getPaymentMethodLabel(order.paymentMethod) }}
              </div>
            </div>
            <div class="flex items-center gap-2">
              <button
                @click="$emit('preview', order)"
                data-testid="pos-preview-receipt-btn"
                class="px-3 py-1.5 border border-line-strong text-primary rounded-md text-xs font-bold hover:bg-surface-raised transition-colors cursor-pointer"
              >
                {{ "Mostrar recibo" }}
              </button>
              <button
                @click="$emit('reprint', order)"
                class="px-3 py-1.5 border border-line-strong text-primary rounded-md text-xs font-bold hover:bg-surface-raised transition-colors cursor-pointer"
              >
                {{ "Reimprimir" }}
              </button>
              <button
                v-if="order.status !== 'REFUNDED'"
                @click="openReturnModal(order.dbId)"
                class="px-3 py-1.5 border border-rose-600 text-rose-600 dark:text-rose-400 dark:text-rose-400 rounded-md text-xs font-bold hover:bg-rose-500/10 dark:bg-rose-950/30 transition-colors cursor-pointer"
              >
                {{ $tv("Descargar de inventario") }}
              </button>
              <span
                v-else
                class="px-3 py-1.5 text-xs font-bold text-muted bg-surface-muted border border-line rounded-md"
                >{{ $tv("Descargado de inventario") }}</span
              >
            </div>
          </div>
        </div>

        <div
          v-if="filteredOrders.length === 0"
          class="flex flex-col items-center justify-center py-20 text-muted"
        >
          <span class="text-sm font-bold">{{
            startDate
              ? `${startDate} ~ ${endDate} ${"Sin registros de ventas"}`
              : "Sin registros de ventas"
          }}</span>
        </div>
      </div>

      <!-- 底部 -->
      <div
        class="p-5 border-t border-line/60 /60 bg-surface/80 /80 flex items-center justify-between shrink-0"
      >
        <span class="text-xs text-muted font-bold"
          >{{ "Encontrados" }}
          <strong class="text-primary">{{ filteredOrders.length }}</strong>
          {{ "pedidos" }}</span
        >
        <button
          @click="$emit('close')"
          class="px-6 py-2 bg-slate-200 hover:bg-slate-300 hover:bg-surface-raised text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer"
        >
          {{ $tv('Cerrar') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import { History, Search } from "lucide-vue-next";
import { useI18n, localize } from "../../composables/useI18n";
import ConfirmDialog from "../ConfirmDialog.vue";

const props = defineProps({
  visible: Boolean,
  orders: Array,
});
const emit = defineEmits(["close", "reprint", "return", "preview"]);

const { t } = useI18n();

const tExt = computed(() => {
  return localize({
    title: "Historial reciente y descargas de inventario",
    searchPlaceholder: "Buscar por Nro. de Orden / Cliente...",
    todayBtn: "Hoy",
    allBtn: "Todo el Historial",
    btnReprint: "Reimprimir",
    btnReturn: "Descargar de inventario",
    emptyDateMsg: "Sin registros de ventas",
    emptyAllMsg: "No hay historial",
    found: "Encontrados",
    orders: "pedidos",
    btnClose: "Cerrar",
    confirmReturnMsg:
      "¿Confirmar descarga de inventario? El inventario se restaurará automáticamente.",
  });
});

// 支付方式翻译
const getPaymentMethodLabel = (method) => {
  if (!method) return "-";
  const m = String(method).toUpperCase();
  if (m.includes("CASH_USD")) return "Efectivo USD";
  if (m.includes("CASH_BS")) return "Efectivo Bs.";
  if (m.includes("PAGO_MOVIL")) return localize("Pago Móvil");
  if (m.includes("CARD_POS")) return "Punto de Venta";
  if (m.includes("MIXTO") || m.includes("MIX")) return "Pago Mixto";
  if (m.includes("ZELLE")) return "Zelle";
  if (m.includes("TRANSFER")) return "Transferencia";
  return method;
};

// 后端订单 time 字段用委内瑞拉时区，前端默认日期必须同源，
// 否则在 UTC 00:00-04:00（委内瑞拉 20:00-24:00）期间，刚下的单会被默认筛选过滤掉。
const _VE_DATE = { timeZone: "America/Caracas" };
const _todayVE = () => new Date().toLocaleDateString("en-CA", _VE_DATE);
const todayStr = _todayVE();
const searchQuery = ref("");

// 退货确认状态
const returnModalVisible = ref(false);
const targetReturnId = ref(null);

const startDate = ref(_todayVE());
const endDate = ref(_todayVE());
const statusFilter = ref("ALL");

const setDateToday = () => {
  const today = _todayVE();
  startDate.value = today;
  endDate.value = today;
};
const setDateAll = () => {
  startDate.value = "";
  endDate.value = "";
};

const filteredOrders = computed(() => {
  let result = props.orders || [];

  if (searchQuery.value) {
    const q = searchQuery.value.toUpperCase();
    result = result.filter(
      (o) =>
        (o.orderId && o.orderId.toUpperCase().includes(q)) ||
        (o.clientName && o.clientName.toUpperCase().includes(q)),
    );
  }

  if (startDate.value) {
    result = result.filter(
      (o) => o.time && o.time.slice(0, 10) >= startDate.value,
    );
  }
  if (endDate.value) {
    result = result.filter(
      (o) => o.time && o.time.slice(0, 10) <= endDate.value,
    );
  }

  if (statusFilter.value === "COMPLETED") {
    result = result.filter((o) => o.status !== "REFUNDED");
  } else if (statusFilter.value === "REFUNDED") {
    result = result.filter((o) => o.status === "REFUNDED");
  }

  return result;
});

const openReturnModal = (dbId) => {
  targetReturnId.value = dbId;
  returnModalVisible.value = true;
};

const executeReturn = () => {
  if (targetReturnId.value) {
    emit("return", targetReturnId.value);
  }
  returnModalVisible.value = false;
  targetReturnId.value = null;
};
import AppButton from "../ui/AppButton.vue";
import BaseDateRange from "../ui/BaseDateRange.vue";
</script>
