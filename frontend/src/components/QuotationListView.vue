<template>
  <div class="w-full min-w-0 space-y-5">
    <!-- 顶部 Tab 切换 -->
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <AppSegmented
        :model-value="activeTab"
        :items="quotationTabs"
        size="md"
        @update:model-value="onTabChange"
      />
    </div>

    <!-- 数据表格区 -->
    <div class="space-y-4">
      <div class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center gap-3">
        <div class="w-full md:w-72">
          <BaseSearchInput
            v-model="searchQuery"
            :placeholder="$tv('Buscar cotización o cliente...')"
          />
        </div>
        <BaseDateRange
          v-if="activeTab === 'history'"
          v-model:start-date="quoteStart"
          v-model:end-date="quoteEnd"
          test-id="quotation-date-range"
          @change="onDateChange"
        />
      </div>

      <div class="overflow-hidden rounded-xl border border-line/80 bg-surface shadow-xs flex flex-col">
      <BaseTable
        embedded
        :columns="columns"
        :data="paginatedQuotations"
        :emptyText="activeTab === 'pending' ? $tv('No hay cotizaciones pendientes') : $tv('No hay historial de cotizaciones')"
        minWidth="min-w-[760px]"
      >
        <template #cell-quotation_no="{ row }">
          <span class="font-mono font-bold text-accent dark:text-accent">{{ row.quotation_no }}</span>
        </template>

        <template #cell-client_name="{ row }">
          <span class="font-bold text-primary">{{ row.client_name }}</span>
        </template>

        <template #cell-total_usd="{ row }">
          <div class="text-right">
            <div class="font-mono font-black text-primary">{{ formatMoney(row.total_usd) }}</div>
            <div class="text-[10px] text-muted font-mono">{{ formatBsAmount(row.total_bs) }}</div>
          </div>
        </template>

        <template #cell-timestamp="{ row }">
          <span class="font-mono text-xs text-secondary">{{ formatDate(row.timestamp) }}</span>
        </template>

        <template #cell-status="{ row }">
          <span v-if="row.converted_order_id" class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold bg-success/10 text-success ">
            {{ $tv('Convertida') }}
          </span>
          <span v-else class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold bg-warning/10 text-warning ">
            {{ $tv('Pendiente') }}
          </span>
        </template>

        <template #cell-action="{ row }">
          <div class="flex items-center justify-center gap-1" @click.stop>
            <AppButton
              v-if="activeTab === 'pending'"
              variant="ghost"
              size="xs"
              icon-only
              class="text-success hover:bg-success/10"
              :icon="ShoppingCart"
              :tooltip="$tv('Cargar a Caja')"
              @click="loadToPos(row)"
            />
            <AppButton
              variant="ghost"
              size="xs"
              icon-only
              :icon="Eye"
              :tooltip="$tv('Vista previa')"
              @click="previewPdf(row)"
            />
            <AppButton
              variant="ghost"
              size="xs"
              icon-only
              :icon="FileText"
              :tooltip="$tv('Descargar PDF')"
              @click="downloadPdf(row)"
            />
            <AppButton
              variant="danger-soft"
              size="xs"
              icon-only
              write-action
              :icon="Trash2"
              :tooltip="$tv('Eliminar')"
              @click="deleteQuotation(row)"
            />
          </div>
        </template>
      </BaseTable>

      <div v-if="totalPages > 1">
        <BasePagination
          :currentPage="currentPage"
          :totalPages="totalPages"
          :totalItems="filteredQuotations.length"
          :infoText="
            localizeTemplate('Mostrando {start} a {end} de {total}', {
              start: (currentPage - 1) * pageSize + 1,
              end: Math.min(currentPage * pageSize, filteredQuotations.length),
              total: filteredQuotations.length,
            }) + ' ' + $tv('Presupuestos')
          "
          @change-page="currentPage = $event"
        />
      </div>
      </div>
    </div>
  </div>

  <ConfirmDialog
    write-action
    :visible="confirmState.visible"
    :title="confirmState.title"
    :message="confirmState.message"
    :cancel-text="'Cancelar'"
    :confirm-text="'Eliminar'"
    @cancel="confirmState.visible = false"
    @confirm="runConfirm"
  />
  <PdfPreviewModal
    v-model:visible="pdfPreviewVisible"
    :src="pdfPreviewUrl"
    :title="pdfPreviewTitle"
    :filename="pdfPreviewName"
  />
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";

import { Eye, FileText, Trash2, ShoppingCart } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { apiFetch, readApiError } from "../utils/api";
import { formatMoney, formatBsAmount } from "../utils/money";
import { useNotifications } from "../composables/useNotifications";
import { usePosCart } from "../composables/usePosCart";
import BaseTable from "./ui/BaseTable.vue";
import BasePagination from "./ui/BasePagination.vue";
import PdfPreviewModal from "./ui/PdfPreviewModal.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import AppSegmented from "./ui/AppSegmented.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
const { currentLang } = useI18n();


const emit = defineEmits(["change-tab"]);
const { showToast } = useNotifications();

const confirmState = ref({ visible: false, title: "", message: "", onConfirm: null });
const askConfirm = (title, message, onConfirm) => {
  confirmState.value = { visible: true, title, message, onConfirm };
};
const runConfirm = async () => {
  const action = confirmState.value.onConfirm;
  confirmState.value.visible = false;
  if (action) await action();
};
const { cartItems, clearCart, quoteClientName, quoteClientId, quoteClientRif } = usePosCart();


const activeTab = ref("pending"); // 默认展示待处理
const quotations = ref([]);
const searchQuery = ref("");
const quoteStart = ref("");
const quoteEnd = ref("");

const quotationTabs = computed(() => [
  { value: "pending", label: localize("Cotizaciones Pendientes"), testId: "quotation-tab-pending" },
  { value: "history", label: localize("Historial Completado"), testId: "quotation-tab-history" },
]);

const onTabChange = (tab) => {
  if (tab === activeTab.value) return;
  activeTab.value = tab;
  if (tab === "pending") {
    quoteStart.value = "";
    quoteEnd.value = "";
    fetchQuotations();
  }
};

const columns = computed(() => [
  { key: "quotation_no", label: localize("Nro. Cotización"), headerClass: "px-3 w-36", cellClass: "px-3 whitespace-nowrap" },
  { key: "client_name", label: localize("Cliente"), headerClass: "px-3", cellClass: "px-3" },
  { key: "total_usd", label: localize("Total"), headerClass: "px-3 text-right", cellClass: "px-3 text-right whitespace-nowrap", align: "right" },
  { key: "timestamp", label: localize("Fecha"), headerClass: "px-3 w-36", cellClass: "px-3 whitespace-nowrap" },
  { key: "status", label: localize("Estado"), headerClass: "px-3 w-24", cellClass: "px-3 whitespace-nowrap" },
  { stickyRight: true, key: "action", label: localize("Acción"), headerClass: "px-3 w-28 text-center", cellClass: "px-3 text-center", align: "center" }
]);

const currentPage = ref(1);
const pageSize = 20;

const filteredQuotations = computed(() => {
  // 1. 先按 Tab 过滤（根据是否转单）
  let list = quotations.value;
  if (activeTab.value === "pending") {
    list = list.filter(q => !q.converted_order_id);
  } else {
    list = list.filter(q => q.converted_order_id);
  }

  // 2. 再按搜索词过滤
  const q = searchQuery.value.toLowerCase().trim();
  if (!q) return list;
  return list.filter(
    item => item.quotation_no.toLowerCase().includes(q) || item.client_name.toLowerCase().includes(q)
  );
});

const totalPages = computed(
  () => Math.ceil(filteredQuotations.value.length / pageSize) || 1,
);
const paginatedQuotations = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredQuotations.value.slice(start, start + pageSize);
});

watch([activeTab, searchQuery, quoteStart, quoteEnd], () => {
  currentPage.value = 1;
});
watch(totalPages, (tp) => {
  if (currentPage.value > tp) currentPage.value = tp;
});

const fetchQuotations = async () => {
  try {
    const params = new URLSearchParams();
    if (quoteStart.value) params.set("start_date", quoteStart.value);
    if (quoteEnd.value) params.set("end_date", quoteEnd.value);
    const url = params.toString() ? `/api/quotations?${params.toString()}` : "/api/quotations";
    const res = await apiFetch(url);
    if (res.ok) {
      quotations.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};


const onDateChange = () => {
  fetchQuotations();
};

// 一键转入收银台
const loadToPos = async (row) => {
  try {
    // 1. 强制从后端拉取最新商品列表，绕过本地缓存
    const partsRes = await apiFetch("/api/parts");
    if (!partsRes.ok) throw new Error("No se pudo cargar el inventario");
    const latestParts = await partsRes.json();

    const parsedItems = JSON.parse(row.items_json);
    if (!parsedItems || !Array.isArray(parsedItems)) throw new Error("Formato inválido");

    const validItems = [];
    let invalidCount = 0;

    // 2. 用最新的商品库进行校验
    parsedItems.forEach(item => {
      const exists = latestParts.find(p => p.oem === item.oem);
      if (exists) {
        // 新报价带客户 id 时，快照 price 是折后价，载入收银台必须回到原价，
        // 由 POS 按客户当前折扣重新计算；旧报价无客户 id，直接沿用快照净价，避免二次打折。
        const hasClient = row.client_id != null;
        const listPrice = Number(item.list_price);
        validItems.push({
          oem: item.oem,
          name: item.name || exists.name,
          brand: exists.brand || "GENERAL",
          price: hasClient
            ? (Number.isFinite(listPrice) && listPrice > 0 ? listPrice : Number(item.price) || exists.price)
            : Number(item.price) || exists.price,
          quantity: Number(item.quantity),
          tax_rate: exists.tax_rate ?? 0.16 
        });
      } else {
        invalidCount++;
      }
    });

    if (validItems.length === 0) {
      showToast(localize("Todos los productos de esta cotización han sido eliminados del inventario"), "error");
      return;
    }

    // 3. 清空并载入有效数据
    clearCart();
    cartItems.value = validItems;

    quoteClientId.value = row.client_id ?? null;
    quoteClientRif.value = row.client_rif || "";
    if (row.client_name && !["Cliente general", "Consumidor final"].includes(row.client_name)) {
      quoteClientName.value = row.client_name;
    }

    if (invalidCount > 0) {
      showToast(localizeTemplate("Cotización cargada. {n} producto(s) ya no existen.", { n: invalidCount }), "warning");
    } else {
      showToast(localize("Cotización cargada a la caja"), "success");
    }
    
    emit("change-tab", "pos");
  } catch (e) {
    console.error(e);
    showToast(localize("Error al cargar la cotización"), "error");
  }
};

const formatDate = (isoStr) => {
  if (!isoStr) return "-";
  const locale =
    currentLang.value === "zh"
      ? "zh-CN"
      : currentLang.value === "en"
        ? "en-US"
        : "es-VE";
  return new Intl.DateTimeFormat(locale, {
    dateStyle: "short",
    timeStyle: "short",
  }).format(new Date(isoStr));
};

const pdfPreviewVisible = ref(false);
const pdfPreviewUrl = ref("");
const pdfPreviewName = ref("");
const pdfPreviewTitle = ref("");
let pdfPreviewObjectUrl = "";

watch(pdfPreviewVisible, (open) => {
  if (open) return;
  if (pdfPreviewObjectUrl) URL.revokeObjectURL(pdfPreviewObjectUrl);
  pdfPreviewObjectUrl = "";
  pdfPreviewUrl.value = "";
});

const previewPdf = async (row) => {
  try {
    const res = await apiFetch(`/api/quotation/pdf/download?quotation_no=${row.quotation_no}`);
    if (!res.ok) throw new Error("Error al generar PDF");
    const blob = await res.blob();
    if (pdfPreviewObjectUrl) URL.revokeObjectURL(pdfPreviewObjectUrl);
    pdfPreviewObjectUrl = URL.createObjectURL(blob);
    pdfPreviewUrl.value = pdfPreviewObjectUrl;
    pdfPreviewName.value = `${row.quotation_no}.pdf`;
    pdfPreviewTitle.value = `${localize("Cotización")} ${row.quotation_no}`;
    pdfPreviewVisible.value = true;
  } catch (e) {
    showToast(localize("Error al generar PDF"), "error");
  }
};

const downloadPdf = async (row) => {
  try {
    const res = await apiFetch(`/api/quotation/pdf/download?quotation_no=${row.quotation_no}`);
    if (!res.ok) throw new Error("Error al descargar PDF");
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${row.quotation_no}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    showToast(localize("Error al descargar PDF"), "error");
  }
};

const deleteQuotation = (row) => {
  askConfirm(
    localize("Eliminar cotización"),
    localizeTemplate('¿Eliminar la cotización {no}? Esta acción no se puede deshacer.', { no: row.quotation_no }),
    async () => {
      try {
        const res = await apiFetch(`/api/quotations/${row.id}`, { method: "DELETE" });
        if (res.ok) {
          showToast(localize("Cotización eliminada"), "success");
          fetchQuotations();
        } else {
          showToast(await readApiError(res), "error");
        }
      } catch (e) {
        showToast(localize("Error de red"), "error");
      }
    }
  );
};

onMounted(() => {
  fetchQuotations();
});
</script>
