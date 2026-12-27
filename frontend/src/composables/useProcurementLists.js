import { ref, computed, watch, nextTick } from "vue";
import { apiFetch } from "../utils/api";

/**
 * 采购中心订单列表 + 智能补货列表的状态、筛选、分页、勾选与批量作废。
 * 依赖调用方传入弹窗确认、刷新函数和首字段聚焦等回调，避免反向依赖详情弹窗逻辑。
 */
export function useProcurementLists({
  tExt,
  showToast,
  showConfirm,
  canViewSupplierDebt,
  focusFirstField,
  fetchOrders,
}) {
const activeTab = ref("orders");
const orderSearchQuery = ref("");
const orderStartDate = ref("");
const orderEndDate = ref("");
const ordersList = ref([]);
const suppliersList = ref([]);

// 订单状态与分页
const orderSubTab = ref("current");

const orderSubTabItems = computed(() => [
  { value: "current", label: tExt.value.subTabCurrent },
  { value: "history", label: tExt.value.subTabHistory },
]);

const onOrderSubTabChange = (v) => {
  orderSubTab.value = v;
  resetOrderPagination();
  clearOrderSelection();
  nextTick(() => focusFirstField());
};
const selectedOrderIds = ref([]);
const ordersCurrentPage = ref(1);
const ordersPageSize = 10;
const jumpOrdersPageInput = ref(1);

function resetOrderPagination() {
  ordersCurrentPage.value = 1;
  jumpOrdersPageInput.value = 1;
}

function clearOrderSelection() {
  selectedOrderIds.value = [];
}

const displayedOrders = computed(() => {
  let result = ordersList.value;

  // 1. 子Tab过滤
  if (orderSubTab.value === "current") {
    result = result.filter(
      (o) => o.status === "PENDING" || o.status === "PARTIALLY_RECEIVED",
    );
  } else {
    result = result.filter(
      (o) => o.status === "RECEIVED" || o.status === "CANCELLED",
    );
  }

  // 2. 搜索词过滤 (单号或供应商名)
  const q = orderSearchQuery.value?.toLowerCase() || "";
  if (q) {
    result = result.filter(
      (o) =>
        o.po_no?.toLowerCase().includes(q) ||
        o.supplier_name?.toLowerCase().includes(q) ||
        (o.supplier && o.supplier.toLowerCase().includes(q)),
    );
  }

  // 3. 日期过滤
  if (orderStartDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) >= orderStartDate.value,
    );
  if (orderEndDate.value)
    result = result.filter(
      (o) => o.created_at && o.created_at.slice(0, 10) <= orderEndDate.value,
    );

  return result;
});


const ordersTotalPages = computed(
  () => Math.ceil(displayedOrders.value.length / ordersPageSize) || 1,
);
const paginatedOrders = computed(() => {
  const start = (ordersCurrentPage.value - 1) * ordersPageSize;
  return displayedOrders.value.slice(start, start + ordersPageSize);
});

// 列宽已按实际内容测过：订单号/日期/状态/按钮一列一行，不再折成两三行。
// 供应商列不设固定宽，吃掉剩余空间；超长时表格横向滚动而不是把字挤碎。
const poColumns = computed(() => [
  { key: "po_no", label: tExt.value.colPoNo, headerClass: "px-2.5 w-[136px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "supplier", label: tExt.value.colSupplier, headerClass: "px-2.5", cellClass: "px-2.5 min-w-0" },
  ...(canViewSupplierDebt.value
    ? [{
        key: "debt",
        label: tExt.value.colSupplierDebt,
        align: "right",
        headerClass: "px-2.5 text-right w-[110px] leading-tight whitespace-normal",
        cellClass: "px-2.5 whitespace-nowrap text-danger font-semibold",
      }]
    : []),
  { key: "items", label: tExt.value.colItems, headerClass: "px-2.5 w-[68px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "status", label: tExt.value.colDelivery, headerClass: "px-2.5 w-[164px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "payment", label: tExt.value.colPayment, headerClass: "px-2.5 w-[120px]", cellClass: "px-2.5 whitespace-nowrap" },
  { key: "time", label: tExt.value.colTime, headerClass: "px-2.5 w-[102px]", cellClass: "px-2.5 whitespace-nowrap" },
  {
    key: "actions",
    label: tExt.value.actions,
    align: "center",
    headerClass: "px-2.5 text-center w-[150px]",
    cellClass: "px-2.5 text-center whitespace-nowrap",
  },
]);







watch(ordersCurrentPage, (val) => {
  jumpOrdersPageInput.value = val;
});

const batchCancelOrders = () => {
  const pendingIds = selectedOrderIds.value.filter((id) => {
    const order = ordersList.value.find((o) => o.id === id);
    return order && order.status === "PENDING";
  });
  if (pendingIds.length === 0)
    return showToast("" + tExt.value.emptyCurrent);
  showConfirm(
    tExt.value.confirmVoidTitle,
    tExt.value.confirmVoidMsg,
    async () => {
      let successCount = 0;
      for (const id of pendingIds) {
        try {
          const res = await apiFetch(`/api/purchase-orders/${id}/cancel`, {
            method: "PUT",
          });
          if (res.ok) successCount++;
        } catch (e) {}
      }
      showToast(`${tExt.value.toastBatchVoided} ${successCount}`);
      selectedOrderIds.value = [];
      fetchOrders();
    },
  );
};

// 智能补货状态与分页
const suggestionsList = ref([]);
const selectedSuggestionIds = ref([]);
const suggestionsCurrentPage = ref(1);
const suggestionsPageSize = 10;

const filteredSuggestions = computed(() => {
  const query = orderSearchQuery.value.trim().toLowerCase();
  if (!query) return suggestionsList.value;
  return suggestionsList.value.filter(
    (item) =>
      item.code?.toLowerCase().includes(query) ||
      item.name?.toLowerCase().includes(query) ||
      item.brand?.toLowerCase().includes(query),
  );
});
const suggestionsTotalPages = computed(
  () => Math.ceil(filteredSuggestions.value.length / suggestionsPageSize) || 1,
);
const paginatedSuggestions = computed(() => {
  const start = (suggestionsCurrentPage.value - 1) * suggestionsPageSize;
  return filteredSuggestions.value.slice(start, start + suggestionsPageSize);
});

const resetSuggestionPagination = () => {
  suggestionsCurrentPage.value = 1;
};

watch(orderSearchQuery, () => {
  if (activeTab.value === "suggestions") resetSuggestionPagination();
});

const isAllSuggestionsSelected = computed(() => {
  if (paginatedSuggestions.value.length === 0) return false;
  return paginatedSuggestions.value.every((item) =>
    selectedSuggestionIds.value.includes(item.code),
  );
});

const toggleSelectAllSuggestions = (e) => {
  if (e.target.checked) {
    const currentCodes = paginatedSuggestions.value.map((item) => item.code);
    selectedSuggestionIds.value = Array.from(
      new Set([...selectedSuggestionIds.value, ...currentCodes]),
    );
  } else {
    const currentCodes = paginatedSuggestions.value.map((item) => item.code);
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (code) => !currentCodes.includes(code),
    );
  }
};

const toggleSuggestionSelect = (code) => {
  if (selectedSuggestionIds.value.includes(code))
    selectedSuggestionIds.value = selectedSuggestionIds.value.filter(
      (id) => id !== code,
    );
  else selectedSuggestionIds.value.push(code);
};

// 详情弹窗与表单弹窗状态

  return {
    activeTab,
    orderSearchQuery,
    orderStartDate,
    orderEndDate,
    ordersList,
    suppliersList,
    orderSubTab,
    orderSubTabItems,
    onOrderSubTabChange,
    selectedOrderIds,
    ordersCurrentPage,
    ordersPageSize,
    jumpOrdersPageInput,
    displayedOrders,
    ordersTotalPages,
    paginatedOrders,
    poColumns,
    resetOrderPagination,
    clearOrderSelection,
    batchCancelOrders,
    suggestionsList,
    selectedSuggestionIds,
    suggestionsCurrentPage,
    suggestionsPageSize,
    filteredSuggestions,
    suggestionsTotalPages,
    paginatedSuggestions,
    resetSuggestionPagination,
    isAllSuggestionsSelected,
    toggleSelectAllSuggestions,
    toggleSuggestionSelect,
  };
}
