<!-- src/components/QuotationListView.vue -->
<template>
  <div
    class="max-w-[96rem] mx-auto space-y-6 animate-in fade-in duration-300 pb-24"
  >
    <!-- 第一层：页面大标题 -->
    <PageHeader
      :icon="FileText"
      :title="tExt.title"
      :subtitle="tExt.subtitle"
      variant="page"
    />

    <!-- 第二层：统一操作栏 -->
    <div
      class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap lg:flex-nowrap items-center justify-between gap-3"
    >
      <div class="flex flex-wrap items-center gap-3 flex-1 min-w-0">
        <div class="w-56 shrink-0">
          <BaseSearchInput
            v-model="quoteSearchQuery"
            :placeholder="$tv('Buscar cotización...')"
          />
        </div>
        <BaseDateRange
          v-model:start-date="quoteStartDate"
          v-model:end-date="quoteEndDate"
        />
      </div>
      <div class="flex items-center gap-3 shrink-0"></div>
    </div>

    <!-- 数据表格 -->
    <div
      class="bg-surface rounded-xl shadow-lg border border-line overflow-hidden"
    >
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[900px]">
          <thead>
            <tr
              class="bg-surface-raised border-b border-line text-muted text-xs font-extrabold uppercase tracking-wider"
            >
              <th class="py-4 px-6">{{ tExt.colQuoteNo }}</th>
              <th class="py-4 px-6">{{ tExt.colClient }}</th>
              <th class="py-4 px-6 text-right">{{ tExt.colTotalUsd }}</th>
              <th class="py-4 px-6 text-right">{{ tExt.colTotalBs }}</th>
              <!-- 新增：时间列 -->
              <th class="py-4 px-6">{{ $tv('Fecha') }}</th>
              <th class="py-4 px-6 text-center">{{ t.common.actions }}</th>
            </tr>
          </thead>
          <tbody class="text-sm font-medium">
            <tr
              v-for="q in safeFilteredList"
              :key="q.id"
              @click="openDrawer(q)"
              class="border-b border-line hover:bg-surface-raised  transition-colors cursor-pointer group"
            >
              <td
                class="py-4 px-6 font-mono font-black text-accent dark:text-accent group-hover:text-accent dark:text-accent transition-colors"
              >
                {{ q.quotation_no }}
              </td>
              <td class="py-4 px-6 text-primary font-bold">
                {{ q.client_name }}
              </td>
              <td
                class="py-4 px-6 text-right font-mono font-black text-emerald-600 dark:text-emerald-400 dark:text-emerald-400"
              >
                ${{ Number(q.total_usd || 0).toFixed(2) }}
              </td>
              <td
                class="py-4 px-6 text-right font-mono font-bold text-secondary"
              >
                Bs. {{ Number(q.total_bs || 0).toFixed(2) }}
              </td>
              <!-- 时间列数据 -->
              <td class="py-4 px-6 font-mono text-muted">
                {{
                  (q.timestamp || q.created_at || "")
                    .replace("T", " ")
                    .substring(0, 16)
                }}
              </td>
              <!-- 操作列 -->
              <td class="py-4 px-6 text-center" @click.stop>
                <div class="flex items-center justify-center gap-2">
                  <button
                    @click="openDrawer(q)"
                    class="px-3 py-1.5 bg-surface-muted hover:bg-slate-200 text-primary rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer"
                  >
                    {{ tExt.btnDetail }}
                  </button>
                  <button
                    @click="downloadPdf(q.quotation_no)"
                    class="px-3 py-1.5 bg-indigo-500/10 dark:bg-indigo-950/30 hover:bg-indigo-100 text-indigo-700 dark:text-indigo-400 border rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer flex items-center gap-1"
                  >
                    {{ tExt.btnDownload }}
                  </button>
                  <button
                    @click="convertToPos(q)"
                    :disabled="q.converted_order_id"
                    :class="{
                      'opacity-40 cursor-not-allowed': q.converted_order_id,
                    }"
                    class="px-3 py-1.5 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-500 text-white rounded-lg text-xs font-bold shadow-sm transition-all flex items-center gap-1 cursor-pointer"
                  >
                    {{
                      q.converted_order_id
                        ? `${tExt.btnConvert} #${q.converted_order_id}`
                        : tExt.btnConvert
                    }}
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="quotations.length === 0">
              <td colspan="6" class="text-center py-20 text-muted font-bold">
                {{ tExt.emptyData }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 右侧报价单详情 Drawer -->
    <SideDrawer
      :visible="drawerVisible"
      :title="tExt.drawerTitle"
      icon="Doc"
      @close="closeDrawer"
    >
      <div class="p-6 space-y-6" v-if="currentQuote">
        <!-- 基本信息卡片 (重构为规整网格) -->
        <div
          class="bg-surface-raised/50 p-4 rounded-xl border border-line grid grid-cols-2 gap-4 text-sm"
        >
          <div class="col-span-2 pb-3 border-b border-line/60">
            <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colQuoteNo }}
            </p>
            <p class="font-mono text-lg font-black text-accent dark:text-accent">
              {{ currentQuote.quotation_no }}
            </p>
          </div>
          <div>
            <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colClient }}
            </p>
            <p class="font-bold text-primary">{{ currentQuote.client_name }}</p>
          </div>
          <div>
            <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colTotalUsd }}
            </p>
            <p class="font-mono text-xl font-black text-emerald-600 dark:text-emerald-400 dark:text-emerald-400">
              $ {{ Number(currentQuote.total_usd || 0).toFixed(2) }}
            </p>
          </div>
          <div>
            <p class="block text-[11px] font-semibold text-muted uppercase mb-1">
              {{ tExt.colTotalBs }}
            </p>
            <p class="font-mono text-lg font-black text-primary">
              Bs. {{ Number(currentQuote.total_bs || 0).toFixed(2) }}
            </p>
          </div>
        </div>

        <!-- 商品明细 -->
        <div class="space-y-3">
          <h4
            class="text-sm font-bold text-primary border-b border-line pb-2 flex justify-between"
          >
            <span>{{ tExt.itemsTitle }}</span>
            <span class="text-xs text-muted font-normal"
              >{{ parsedItems.length }} SKUs</span
            >
          </h4>
          <div class="space-y-2 max-h-[40vh] overflow-y-auto pr-1">
            <div
              v-for="(item, idx) in parsedItems"
              :key="idx"
              class="flex justify-between items-center bg-surface border border-line p-3 rounded-xl shadow-2xs hover:border-transparent transition-colors"
            >
              <div class="flex-1 min-w-0 pr-3">
                <p class="font-bold text-primary text-sm truncate">
                  {{ item.name }}
                </p>
                <p class="text-[11px] font-mono text-muted mt-0.5">
                  {{ item.oem }}
                </p>
              </div>
              <div class="text-right shrink-0">
                <p class="font-mono text-xs text-muted">
                  {{ item.quantity }} × ${{
                    Number(item.price || 0).toFixed(2)
                  }}
                </p>
                <p class="font-mono font-bold text-primary text-sm mt-0.5">
                  ${{ (item.quantity * item.price).toFixed(2) }}
                </p>
              </div>
            </div>
            <div
              v-if="parsedItems.length === 0"
              class="text-center py-6 text-muted text-xs"
            >
              {{ tExt.noItems }}
            </div>
          </div>
        </div>
      </div>

      <!-- Drawer 底部操作区 (统一排版) -->
      <template #footer>
        <div
          class="px-6 py-4 border-t border-line flex items-center justify-between gap-3 bg-surface-raised/50"
        >
          <!-- 左侧删除 -->
          <button
            @click="onDeleteFromDrawer"
            class="px-5 py-2.5 bg-rose-500/10 dark:bg-rose-950/30 hover:bg-rose-100 text-rose-600 dark:text-rose-400 dark:text-rose-400 rounded-xl text-xs font-bold transition-colors cursor-pointer"
          >
            {{ t.common.delete }}
          </button>

          <!-- 右侧操作组 -->
          <div class="flex items-center gap-3">
            <button
              @click="downloadPdf(currentQuote.quotation_no)"
              class="px-5 py-2.5 bg-slate-200 hover:bg-slate-300 text-primary rounded-xl text-xs font-bold transition-colors cursor-pointer flex items-center gap-1"
            >
              {{ tExt.btnDownload }}
            </button>
            <button
              @click="printA4Quotation(currentQuote)"
              class="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-md transition-colors cursor-pointer flex items-center gap-1"
            >
              {{ $tv('Imprimir Cotización A4') }}
            </button>
            <button
              @click="convertToPos(currentQuote)"
              :disabled="currentQuote.converted_order_id"
              :class="{
                'opacity-40 cursor-not-allowed':
                  currentQuote.converted_order_id,
              }"
              class="px-6 py-2.5 bg-emerald-600 dark:bg-emerald-700 hover:bg-emerald-500 text-white rounded-xl text-xs font-bold shadow-sm transition-colors cursor-pointer flex items-center gap-1"
            >
              {{
                currentQuote.converted_order_id
                  ? `${tExt.btnConvert} #${currentQuote.converted_order_id}`
                  : tExt.btnConvert
              }}
            </button>
          </div>
        </div>
      </template>
    </SideDrawer>
  </div>

  <!-- ==================================================== -->
  <!-- 核心新增：隐藏的 A4 报价单打印区域 -->
  <!-- ==================================================== -->
  <Teleport to="body">
    <div v-if="a4PrintData" class="a4-print-only" id="a4-print-section">
      <div class="a4-header">
        <div class="company-info">
          <h1>TOSTIYK (TK)</h1>
          <p>RIF: J-31234567-8</p>
          <p>Valera, Estado Trujillo - Venezuela</p>
          <p>Tel: +58 412-0000000</p>
        </div>
        <div class="document-info">
          <h2>{{ $tv('Cotización') }}</h2>
          <p>
            <strong>{{ "Nro:" }}</strong> {{ a4PrintData.quotation_no }}
          </p>
          <p>
            <strong>{{ $tv('Fecha:') }}</strong>
            {{
              (a4PrintData.timestamp || "").replace("T", " ").substring(0, 16)
            }}
          </p>
        </div>
      </div>

      <div class="a4-parties">
        <div class="client-box">
          <h3>{{ $tv('Info Cliente') }}</h3>
          <p>
            <strong>{{ $tv('Nombre:') }}</strong> {{ a4PrintData.client_name }}
          </p>
          <p>
            <strong>{{ $tv('Estado de cotización:') }}</strong
            >{{ $tv('Cotización válida') }}
          </p>
        </div>
      </div>

      <table class="a4-table">
        <thead>
          <tr>
            <th width="5%">#</th>
            <th width="40%">{{ $tv('Nombre / Descripción') }}</th>
            <th width="20%">{{ $tv('Código OEM') }}</th>
            <th width="10%">{{ $tv('Cantidad') }}</th>
            <th width="12%">{{ tExt.colUnitPrice }}</th>
            <th width="13%">{{ tExt.colSubtotal }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in parsedA4Items" :key="index">
            <td>{{ index + 1 }}</td>
            <td>{{ item.name }}</td>
            <td>{{ item.oem }}</td>
            <td>{{ item.quantity }}</td>
            <td>${{ Number(item.price || 0).toFixed(2) }}</td>
            <td>${{ Number(item.quantity * item.price || 0).toFixed(2) }}</td>
          </tr>
        </tbody>
      </table>

      <div class="a4-totals">
        <div class="total-box">
          <p>
            {{ $tv('Monto total (USD):')
            }}<strong
              >${{ Number(a4PrintData.total_usd || 0).toFixed(2) }}</strong
            >
          </p>
          <p>
            {{ $tv('Monto total (VES):')
            }}<strong
              >Bs. {{ Number(a4PrintData.total_bs || 0).toFixed(2) }}</strong
            >
          </p>
        </div>
      </div>

      <div class="a4-footer-note">
        <p>{{ $tv('Válido por 7 días. Precios sujetos a cambio.') }}</p>
      </div>

      <div class="a4-signatures">
        <div class="sign-box">
          <p>{{ $tv('Firma Cliente:') }}</p>
          <div class="sign-line"></div>
        </div>
        <div class="sign-box">
          <p>{{ $tv('Firma / Sello Vendedor:') }}</p>
          <div class="sign-line"></div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
const quoteStartDate = ref("");
const quoteEndDate = ref("");
const quoteSearchQuery = ref("");

import BaseDateRange from "./ui/BaseDateRange.vue";

import BaseSearchInput from "./ui/BaseSearchInput.vue";

import {
  XCircle,
  Trash2,
  Printer,
  CheckCircle2,
  Rocket,
  FileText,
} from "lucide-vue-next";
import PageHeader from "./ui/PageHeader.vue";

import { ref, computed, onMounted } from "vue";
import { apiFetch } from "../utils/api";
import { useI18n, localize } from "../composables/useI18n";
import SideDrawer from "./SideDrawer.vue";

const emit = defineEmits(["convert-to-pos", "show-toast", "delete-quote"]);
const { t } = useI18n();

const tExt = computed(() => {
  return localize({
    title: "Historial de Cotizaciones",
    subtitle: "Vea detalles o convierta a Caja POS.",
    colQuoteNo: "Nro. Cotización",
    colClient: "Cliente",
    colTotalUsd: "Total (USD)",
    colTotalBs: "Total (Bs.)",
    emptyData: "No hay cotizaciones registradas",
    btnDetail: "Detalle",
    btnDownload: "Descargar PDF",
    btnConvert: "A Caja POS",
    drawerTitle: "Detalle de Cotización",
    itemsTitle: "Detalle de Productos",
    noItems: "Sin detalles de productos",
    toastDownloadSuccess: "PDF descargado con éxito",
    toastDownloadFail: "Error al obtener PDF",
    toastParseFail: "Error al analizar datos",
    colUnitPrice: "P. Unitario (USD)",
    colSubtotal: "Subtotal (USD)",
    pdfFetchFailed: "Error al obtener PDF",
  });
});

const quotations = ref([]);
const drawerVisible = ref(false);
const currentQuote = ref(null);

// A4 打印专用状态
const a4PrintData = ref(null);

const parsedItems = computed(() => {
  if (!currentQuote.value?.items_json) return [];
  try {
    return JSON.parse(currentQuote.value.items_json);
  } catch (e) {
    return [];
  }
});

const parsedA4Items = computed(() => {
  if (!a4PrintData.value?.items_json) return [];
  try {
    return JSON.parse(a4PrintData.value.items_json);
  } catch (e) {
    return [];
  }
});

const fetchQuotations = async () => {
  try {
    const res = await apiFetch("/api/quotations");
    if (res.ok) {
      quotations.value = await res.json();
    }
  } catch (e) {
    console.error("获取报价单列表失败", e);
  }
};

const openDrawer = (q) => {
  currentQuote.value = q;
  drawerVisible.value = true;
};

const closeDrawer = () => {
  drawerVisible.value = false;
  currentQuote.value = null;
};

const downloadPdf = async (quotationNo) => {
  try {
    const res = await apiFetch(
      `/api/quotation/pdf/download?quotation_no=${quotationNo}&lang=es`,
    );
    if (!res.ok) throw new Error(tExt.value.pdfFetchFailed);

    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Quotation_${quotationNo}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    emit("show-toast", "" + tExt.value.toastDownloadSuccess, "success");
  } catch (err) {
    console.error(err);
    emit("show-toast", "" + tExt.value.toastDownloadFail, "error");
  }
};

const convertToPos = (q) => {
  try {
    const items = JSON.parse(q.items_json);
    emit("convert-to-pos", { id: q.id, client_name: q.client_name, items });
    closeDrawer();
  } catch (e) {
    console.error("解析报价单明细失败", e);
    emit("show-toast", "" + tExt.value.toastParseFail, "error");
  }
};

const onDeleteFromDrawer = () => {
  emit("delete-quote", currentQuote.value);
  closeDrawer();
};

// A4 打印触发逻辑
const printA4Quotation = (quote) => {
  if (!quote) return;
  a4PrintData.value = quote;
  setTimeout(() => {
    window.print();
    setTimeout(() => {
      a4PrintData.value = null;
    }, 1000);
  }, 100);
};

onMounted(() => {
  fetchQuotations();
});

// ================= 安全注入的过滤逻辑 =================
const safeFilteredList = computed(() => {
  let result = quotations.value || [];
  if (quoteSearchQuery.value) {
    const q = quoteSearchQuery.value.toLowerCase();
    result = result.filter((item) => {
      return (
        (item.client_name && item.client_name.toLowerCase().includes(q)) ||
        (item.quotation_no && item.quotation_no.toLowerCase().includes(q))
      );
    });
  }
  if (quoteStartDate.value)
    result = result.filter(
      (item) =>
        item.timestamp && item.timestamp.slice(0, 10) >= quoteStartDate.value,
    );
  if (quoteEndDate.value)
    result = result.filter(
      (item) =>
        item.timestamp && item.timestamp.slice(0, 10) <= quoteEndDate.value,
    );
  return result;
});
// ====================================================
</script>

<style>
/* 屏幕端隐藏打印区域 */
@media screen {
  .a4-print-only {
    display: none !important;
  }
}

/* 打印端专属样式 */
@media print {
  body > * {
    display: none !important;
  }

  #a4-print-section {
    display: block !important;
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
    padding: 20mm;
    background: white;
    font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
    color: #000;
  }

  @page {
    margin: 0;
  }

  .a4-header {
    display: flex;
    justify-content: space-between;
    border-bottom: 2px solid #333;
    padding-bottom: 10px;
    margin-bottom: 20px;
  }
  .company-info h1 {
    font-size: 24px;
    margin: 0 0 5px 0;
  }
  .company-info p {
    font-size: 12px;
    margin: 2px 0;
    color: #555;
  }

  .document-info {
    text-align: right;
  }
  .document-info h2 {
    font-size: 20px;
    margin: 0 0 10px 0;
    text-transform: uppercase;
  }
  .document-info p {
    font-size: 13px;
    margin: 4px 0;
  }

  .a4-parties {
    margin-bottom: 20px;
  }
  .client-box {
    border: 1px solid #ccc;
    padding: 10px;
    border-radius: 4px;
  }
  .client-box h3 {
    font-size: 14px;
    margin: 0 0 8px 0;
    border-bottom: 1px solid #eee;
    padding-bottom: 4px;
  }
  .client-box p {
    font-size: 13px;
    margin: 4px 0;
  }

  .a4-table {
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 20px;
  }
  .a4-table th,
  .a4-table td {
    border: 1px solid #333;
    padding: 8px;
    font-size: 12px;
  }
  .a4-table th {
    background-color: #f0f0f0;
    font-weight: bold;
    text-align: left;
  }

  .a4-totals {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 20px;
  }
  .total-box {
    width: 300px;
    border-top: 2px solid #333;
    padding-top: 10px;
  }
  .total-box p {
    display: flex;
    justify-content: space-between;
    font-size: 14px;
    margin: 5px 0;
  }

  .a4-footer-note {
    font-size: 11px;
    color: #666;
    margin-bottom: 40px;
    border-bottom: 1px dashed #ccc;
    padding-bottom: 10px;
  }

  .a4-signatures {
    display: flex;
    justify-content: space-between;
    margin-top: 60px;
  }
  .sign-box {
    width: 200px;
    text-align: center;
  }
  .sign-box p {
    font-size: 13px;
    font-weight: bold;
    margin-bottom: 40px;
  }
  .sign-line {
    border-bottom: 1px solid #333;
  }
}
</style>
