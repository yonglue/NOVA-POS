<template>
  <div class="space-y-6 w-full pb-24">
    <!-- 顶部 Tab 切换 -->
    <div class="flex items-center gap-2 border-b border-line pb-px">
      <button
        @click="activeTab = 'pending'"
        :class="[
          'px-6 py-3 text-sm font-bold border-b-2 transition-colors cursor-pointer',
          activeTab === 'pending' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-primary'
        ]"
      >
        {{ $tv('Cotizaciones Pendientes') }}
      </button>
      <button
        @click="activeTab = 'history'"
        :class="[
          'px-6 py-3 text-sm font-bold border-b-2 transition-colors cursor-pointer',
          activeTab === 'history' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-primary'
        ]"
      >
        {{ $tv('Historial Completado') }}
      </button>
    </div>

    <!-- 数据表格区 -->
    <div class="space-y-4">
      <div class="bg-surface p-4 rounded-xl border border-line/80 shadow-xs flex justify-between items-center">
        <div class="w-full md:w-72">
          <BaseSearchInput
            v-model="searchQuery"
            :placeholder="$tv('Buscar cotización o cliente...')"
          />
        </div>
      </div>

      <BaseTable
        :columns="columns"
        :data="filteredQuotations"
        :emptyText="activeTab === 'pending' ? $tv('No hay cotizaciones pendientes') : $tv('No hay historial de cotizaciones')"
        minWidth="min-w-[900px]"
      >
        <template #cell-quotation_no="{ row }">
          <span class="font-mono font-bold text-accent dark:text-accent">{{ row.quotation_no }}</span>
        </template>

        <template #cell-client_name="{ row }">
          <span class="font-bold text-primary">{{ row.client_name }}</span>
        </template>

        <template #cell-total_usd="{ row }">
          <div class="text-right">
            <div class="font-mono font-black text-primary">$ {{ row.total_usd.toFixed(2) }}</div>
            <div class="text-[10px] text-muted font-mono">Bs. {{ row.total_bs.toFixed(2) }}</div>
          </div>
        </template>

        <template #cell-timestamp="{ row }">
          <span class="font-mono text-xs text-secondary">{{ formatDate(row.timestamp) }}</span>
        </template>

        <template #cell-status="{ row }">
          <span v-if="row.converted_order_id" class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
            {{ $tv('Convertida') }}
          </span>
          <span v-else class="inline-flex px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/10 text-amber-600 dark:text-amber-400">
            Pendiente
          </span>
        </template>

        <template #cell-action="{ row }">
          <div class="flex items-center justify-center gap-2" @click.stop>
            <button v-if="activeTab === 'pending'" @click="loadToPos(row)" :title="$tv('Cargar a Caja')" class="p-1.5 rounded-lg bg-emerald-50 text-emerald-600 hover:bg-emerald-100 dark:bg-emerald-900/30 dark:hover:bg-emerald-900/50 transition-colors cursor-pointer">
              <ShoppingCart :size="16" />
            </button>
            <button @click="downloadPdf(row)" :title="$tv('Descargar PDF')" class="p-1.5 rounded-lg bg-blue-50 text-blue-600 hover:bg-blue-100 dark:bg-blue-900/30 dark:hover:bg-blue-900/50 transition-colors cursor-pointer">
              <FileText :size="16" />
            </button>
            <button @click="deleteQuotation(row)" :title="$tv('Eliminar')" class="p-1.5 rounded-lg bg-rose-50 text-rose-600 hover:bg-rose-100 dark:bg-rose-900/30 dark:hover:bg-rose-900/50 transition-colors cursor-pointer">
              <Trash2 :size="16" />
            </button>
          </div>
        </template>
      </BaseTable>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { localize, localizeTemplate } from "../composables/useI18n";

import { FileText, Trash2, ShoppingCart } from "lucide-vue-next";
import { apiFetch, readApiError } from "../utils/api";
import { useNotifications } from "../composables/useNotifications";
import { usePosCart } from "../composables/usePosCart";
import BaseTable from "./ui/BaseTable.vue";
import BaseSearchInput from "./ui/BaseSearchInput.vue";


const emit = defineEmits(["change-tab"]);
const { showToast } = useNotifications();
const { cartItems, clearCart, quoteClientName } = usePosCart();


const activeTab = ref("pending"); // 默认展示待处理
const quotations = ref([]);
const searchQuery = ref("");

const columns = computed(() => [
  { key: "quotation_no", label: localize("Nro. Cotización"), headerClass: "py-3 px-4 w-32", cellClass: "py-3 px-4" },
  { key: "client_name", label: localize("Cliente"), headerClass: "py-3 px-4", cellClass: "py-3 px-4" },
  { key: "total_usd", label: localize("Total"), headerClass: "py-3 px-4 text-right", cellClass: "py-3 px-4 text-right", align: "right" },
  { key: "timestamp", label: localize("Fecha"), headerClass: "py-3 px-4 w-40", cellClass: "py-3 px-4" },
  { key: "status", label: localize("Estado"), headerClass: "py-3 px-4 w-28", cellClass: "py-3 px-4" },
  { key: "action", label: localize("Acción"), headerClass: "py-3 px-4 w-32 text-center", cellClass: "py-3 px-4 text-center", align: "center" }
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

const fetchQuotations = async () => {
  try {
    const res = await apiFetch("/api/quotations");
    if (res.ok) {
      quotations.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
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
        validItems.push({
          oem: item.oem,
          name: item.name || exists.name,
          brand: exists.brand || "GENERAL",
          price: Number(item.price) || exists.price,
          quantity: Number(item.quantity),
          tax_rate: exists.tax_rate ?? 0.16 
        });
      } else {
        invalidCount++;
      }
    });

    if (validItems.length === 0) {
      showToast("Todos los productos de esta cotización han sido eliminados del inventario", "error");
      return;
    }

    // 3. 清空并载入有效数据
    clearCart();
    cartItems.value = validItems;

    if (row.client_name && row.client_name !== "Cliente General") {
      quoteClientName.value = row.client_name;
    }

    if (invalidCount > 0) {
      showToast(`Cotización cargada. ${invalidCount} producto(s) ya no existen.`, "warning");
    } else {
      showToast(localize("Cotización cargada a la caja"), "success");
    }
    
    emit("change-tab", "pos");
  } catch (e) {
    console.error(e);
    showToast("Error al cargar la cotización", "error");
  }
};

const formatDate = (isoStr) => {
  if (!isoStr) return "-";
  return new Date(isoStr).toLocaleString("es-VE");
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
    showToast("Error al descargar PDF", "error");
  }
};

const deleteQuotation = async (row) => {
  if (!confirm(localizeTemplate('¿Eliminar la cotización {no}?', { no: row.quotation_no }))) return;
  try {
    const res = await apiFetch(`/api/quotations/${row.id}`, { method: "DELETE" });
    if (res.ok) {
      showToast(localize("Cotización eliminada"), "success");
      fetchQuotations();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  }
};

onMounted(() => {
  fetchQuotations();
});
</script>
