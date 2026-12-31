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
      <div class="bg-surface p-3 md:p-4 rounded-xl border border-line/80 shadow-xs flex flex-wrap items-center gap-2">
        <div class="w-[204px] shrink-0">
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
        sticky-first-column
        :columns="columns"
        :data="paginatedQuotations"
        :emptyText="activeTab === 'pending' ? $tv('No hay cotizaciones pendientes') : $tv('No hay historial de cotizaciones')"
        :empty-description="activeTab === 'pending' ? $tv('Crea una cotización desde el POS Mayor') : $tv('Las cotizaciones convertidas aparecerán aquí')"
        :empty-icon="FileText"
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
            <div class="font-mono tabular-nums font-black text-primary">{{ formatMoney(row.total_usd) }}</div>
            <div class="text-[10px] text-muted font-mono tabular-nums">{{ formatBsAmount(row.total_bs) }}</div>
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
              v-if="activeTab === 'pending' && canLoadToMayor"
              variant="ghost"
              size="xs"
              icon-only
              class="text-success hover:bg-success/10"
              :icon="ShoppingCart"
              :tooltip="$tv('Cargar a Mayor')"
              data-testid="quotation-load-mayor-btn"
              @click="loadToMayor(row)"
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
              :icon="Printer"
              :tooltip="$tv('Imprimir')"
              data-testid="quotation-print-btn"
              @click="printPdf(row)"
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
    :print-handler="printPreview"
  />
</template>

<script setup>
import { ref, computed, onMounted, watch } from "vue";
import { useI18n, localize, localizeTemplate } from "../composables/useI18n";
import { usePagedList } from "../composables/usePagedList";

import { Eye, FileText, Trash2, ShoppingCart, Printer } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import { apiFetch, readApiError } from "../utils/api";
import { saveBlob } from "../utils/print/pdf";
import { quotationPdfUrl } from "../utils/print/documentLinks";
import { usePrintAgent } from "../composables/usePrintAgent";
import { formatMoney, formatBsAmount, toMoney } from "../utils/money";
import { useNotifications } from "../composables/useNotifications";
import { usePosCart } from "../composables/usePosCart";
import { usePermissions } from "../composables/usePermissions";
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
const { pdfPrinterReady, printPdfBlob } = usePrintAgent();
const { hasPermission } = usePermissions();
const canLoadToMayor = computed(() => hasPermission("pos:access"));

const confirmState = ref({ visible: false, title: "", message: "", onConfirm: null });
const askConfirm = (title, message, onConfirm) => {
  confirmState.value = { visible: true, title, message, onConfirm };
};
const runConfirm = async () => {
  const action = confirmState.value.onConfirm;
  confirmState.value.visible = false;
  if (action) await action();
};
const { setMayorQuoteDraft } = usePosCart();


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

const {
  currentPage,
  pageSize,
  totalPages,
  items: paginatedQuotations,
} = usePagedList(filteredQuotations, { pageSize: 20 });

watch([activeTab, searchQuery, quoteStart, quoteEnd], () => {
  currentPage.value = 1;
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

// 一键转入 Mayor：报价单只回批发收银台，不再落到 Detal。
const loadToMayor = async (row) => {
  try {
    // 1. 强制从后端拉取最新商品列表，绕过本地缓存
    const partsRes = await apiFetch("/api/products");
    if (!partsRes.ok) throw new Error(localize("No se pudo cargar el inventario"));
    const latestParts = await partsRes.json();

    const parsedItems = JSON.parse(row.items_json || "[]");
    if (!parsedItems || !Array.isArray(parsedItems)) throw new Error("Formato inválido");

    const validItems = [];
    let invalidCount = 0;

    // 2. 用最新的商品库校验，并把报价快照还原成 Mayor 的购物车行。
    parsedItems.forEach(item => {
      const exists =
        latestParts.find(
          (p) =>
            p.code === item.code &&
            (!item.brand || (p.brand || "GENERAL") === item.brand),
        ) || latestParts.find((p) => p.code === item.code);
      if (!exists) {
        invalidCount++;
        return;
      }

      const quantity = Number(item.quantity) || 1;
      const unitCode = item.unit_code || "base";
      const boxUnit = Array.isArray(exists.units)
        ? exists.units.find((unit) => !unit.is_base)
        : null;
      const packagingQty = Math.max(
        1,
        Math.trunc(
          Number(item.packaging_qty || boxUnit?.qty_per_base || exists.packaging_qty) ||
            1,
        ),
      );

      // 报价快照里 list_price 是折扣前单价；老报价没有该字段时从
      // gross_subtotal 反推，避免把折后价再打一次客户折扣。
      const grossUnit = Number(item.gross_subtotal) / quantity;
      const quoteUnitPrice =
        Number(item.list_price) ||
        (Number.isFinite(grossUnit) && grossUnit > 0 ? grossUnit : 0) ||
        Number(item.price) ||
        Number(exists.price) ||
        0;
      const rawBasePrice = Number(item.base_price);
      const basePrice =
        Number.isFinite(rawBasePrice) && rawBasePrice > 0
          ? rawBasePrice
          : unitCode === "base"
            ? quoteUnitPrice
            : quoteUnitPrice / packagingQty;

      validItems.push({
        id: exists.id,
        code: item.code,
        name: item.name || exists.name,
        brand: item.brand || exists.brand || "GENERAL",
        price: quoteUnitPrice,
        base_price: basePrice,
        price_tier: item.price_tier || null,
        tier_manual: Boolean(item.tier_manual),
        packaging_price: toMoney(
          Number(item.packaging_price) || basePrice * packagingQty,
        ),
        packaging_qty: packagingQty,
        cost_price: exists.cost_price || 0,
        image_url: exists.image_url || "",
        stock: exists.stock,
        tax_rate: exists.tax_rate ?? 0.16,
        quantity,
        unit_code: unitCode,
        base_quantity:
          Number(item.base_quantity) ||
          (unitCode === "base" ? quantity : quantity * packagingQty),
        base_unit: exists.base_unit || "个",
        packaging_unit: exists.packaging_unit || "箱",
        units: Array.isArray(exists.units) ? exists.units : [],
        base_unit_allows_decimal: Boolean(exists.base_unit_allows_decimal),
        has_any_units:
          (Array.isArray(exists.units) && exists.units.length > 0) ||
          Boolean(exists.has_any_units),
      });
    });

    if (validItems.length === 0) {
      showToast(localize("Todos los productos de esta cotización han sido eliminados del inventario"), "error");
      return;
    }

    // 3. 交给 Mayor 接管；不写 Detal 的共享购物车，也不跳 pos。
    setMayorQuoteDraft({
      quotationId: row.id,
      quotationNo: row.quotation_no,
      clientId: row.client_id ?? null,
      clientName: row.client_name || "",
      items: validItems,
    });

    if (invalidCount > 0) {
      showToast(localizeTemplate("Cotización cargada. {n} producto(s) ya no existen.", { n: invalidCount }), "warning");
    } else {
      showToast(localize("Cotización cargada a Mayor"), "success");
    }

    emit("change-tab", "pos_mayor");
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
    const res = await apiFetch(quotationPdfUrl(row.id, { source: "quotation" }));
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
    const res = await apiFetch(quotationPdfUrl(row.id, { source: "quotation" }));
    if (!res.ok) throw new Error("Error al descargar PDF");
    await saveBlob(await res.blob(), `${row.quotation_no}.pdf`);
  } catch (e) {
    showToast(localize("Error al descargar PDF"), "error");
  }
};

/** 打印报价单：桌面壳没有浏览器打印，统一交给本地打印代理出 A4。 */
const printPdf = async (row) => {
  try {
    const res = await apiFetch(quotationPdfUrl(row.id, { source: "quotation" }));
    if (!res.ok) throw new Error("Error al generar PDF");
    await printPdfBlob(await res.blob(), `${row.quotation_no}.pdf`);
  } catch (e) {
    showToast(
      pdfPrinterReady.value
        ? localize("No se pudo imprimir la cotización")
        : localize("Agente de impresión no disponible. Inicie NOVA POS Print Agent."),
      "error",
    );
  }
};

/** 预览弹窗里的「Imprimir」：桌面壳同样交给打印代理，别再走隐藏 iframe。 */
const printPreview = async ({ src, filename } = {}) => {
  try {
    if (!src) return;
    const res = await fetch(src);
    if (!res.ok) throw new Error("No se pudo leer el PDF");
    await printPdfBlob(await res.blob(), filename || "cotizacion.pdf");
  } catch (e) {
    showToast(localize("No se pudo imprimir la cotización"), "error");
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
