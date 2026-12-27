import { ref, computed, nextTick, watch } from "vue";
import { apiFetch, readApiError } from "../utils/api";
import { localize, localizeTemplate } from "./useI18n";
import { normalizeQty } from "../utils/quantity";
import { pdfPaperQuery } from "../utils/print/pdfPaper";

/**
 * 采购中心「新建/编辑采购单」与「行内新建供应商」表单逻辑，
 * 以及采购单 A4 PDF 预览的状态管理。
 */
export function usePurchaseOrderForm({
  t,
  tExt,
  showToast,
  hasPermission,
  suppliersList,
  partsList,
  fetchParts,
  fetchSuppliers,
  fetchOrders,
  fetchSuggestions,
  selectedSuggestionIds,
  suggestionsList,
  partForLine,
  lineAllowsDecimal,
  getSupplierName,
}) {
const isCreateModalVisible = ref(false);
const isSubmittingPO = ref(false);
const editingOrderId = ref(null);
const poForm = ref({
  supplier_name: "",
  po_no: "",
  expected_date: "",
  payment_terms_days: 30,
  supplier_invoice_no: "",
  iva_amount_usd: 0,
  igtf_amount_usd: 0,
  notes: "",
  items: [],
});
const showSupplierDropdown = ref(false);
const supplierSearchQuery = ref("");
const supplierPickerRef = ref(null);
const supplierPickerBtnRef = ref(null);

const isSupplierModalVisible = ref(false);
const isSavingSupplier = ref(false);
const newSupplierForm = ref({
  name: "",
  contact_person: "",
  phone: "",
  rif_or_cedula: "",
  address: "",
  payment_terms: 30,
  credit_limit: 5000,
});


const generatePOFromSuggestions = () => {
  if (selectedSuggestionIds.value.length === 0) return;
  poForm.value = { supplier_name: "", po_no: "", items: [] };
  selectedSuggestionIds.value.forEach((code) => {
    const item = suggestionsList.value.find((s) => s.code === code);
    if (item) {
      poForm.value.items.push({
        code: item.code,
        name: item.name,
        brand: item.brand || "GENERAL",
        quantity: item.suggested_qty,
        unit_price: item.cost_price || 0,
        base_unit_allows_decimal: Boolean(
          partForLine({ code: item.code, brand: item.brand })
            ?.base_unit_allows_decimal,
        ),
        searchQuery: "",
        showDropdown: false,
      });
    }
  });
  showSupplierDropdown.value = false;
  isCreateModalVisible.value = true;
  
  // 🚀 交互闭环：关闭弹窗后清空选中，并重新拉取补货数据
  // (注意：这里只是重置UI状态，实际提交采购单由后续弹窗内逻辑处理)
  selectedSuggestionIds.value = [];
  if (typeof fetchSuggestions === 'function') {
    fetchSuggestions();
  }
};

const addPOLine = () => {
  poForm.value.items.push({
    code: "",
    name: "",
    brand: "",
    quantity: 1,
    unit_price: 0,
    base_unit_allows_decimal: false,
    searchQuery: "",
    showDropdown: false,
  });
};

const removePOLine = (index) => {
  poForm.value.items.splice(index, 1);
};

const openCreateModal = () => {
  editingOrderId.value = null;
  poForm.value = {
    supplier_name: "",
    po_no: "",
    expected_date: "",
    payment_terms_days: 30,
    supplier_invoice_no: "",
    iva_amount_usd: 0,
    igtf_amount_usd: 0,
    notes: "",
    items: [],
  };
  addPOLine();
  showSupplierDropdown.value = false;
  supplierSearchQuery.value = "";
  isCreateModalVisible.value = true;
  // 打开弹窗后焦点落到"Proveedor"选择按钮（第一步就是选供应商）
  nextTick(() => supplierPickerBtnRef.value?.focus({ preventScroll: true }));
};

// P4：供应商行内直接开单。不切 tab，直接弹建单框预填供应商与账期。
const openCreateModalForSupplier = (sup) => {
  if (!sup) return;
  openCreateModal();
  poForm.value.supplier_name = sup.name || "";
  if (sup.payment_terms !== undefined && sup.payment_terms !== null) {
    poForm.value.payment_terms_days = Number(sup.payment_terms);
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = false;
};

const filteredSuppliers = computed(() => {
  let result = suppliersList.value || [];
  const q = supplierSearchQuery.value?.toLowerCase().trim() || "";
  if (q) {
    result = result.filter(
      (s) =>
        s.name?.toLowerCase().includes(q) ||
        s.contact_person?.toLowerCase().includes(q) ||
        s.phone?.includes(q),
    );
  }
  return result;
});

const selectSupplier = (sup) => {
  poForm.value.supplier_name = sup.name;
  if (sup.payment_terms !== undefined && sup.payment_terms !== null) {
    poForm.value.payment_terms_days = Number(sup.payment_terms);
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = false;
  nextTick(() => supplierPickerBtnRef.value?.focus({ preventScroll: true }));
};

const toggleSupplierPicker = () => {
  if (showSupplierDropdown.value) {
    showSupplierDropdown.value = false;
    return;
  }
  supplierSearchQuery.value = "";
  showSupplierDropdown.value = true;
  fetchSuppliers();
  // 展开后光标直接进下拉里的搜索框，不用再点一下
  nextTick(() => {
    document.querySelector("[data-supplier-search] input")?.focus({ preventScroll: true });
  });
};

const onSupplierOutsideClick = (event) => {
  if (!showSupplierDropdown.value) return;
  if (supplierPickerRef.value?.contains(event.target)) return;
  showSupplierDropdown.value = false;
};

const openPartDropdown = (item) => {
  poForm.value.items.forEach((i) => {
    if (i !== item) i.showDropdown = false;
  });
  item.showDropdown = !item.showDropdown;
  item.searchQuery = "";
  if (item.showDropdown) {
    // 展开商品下拉后光标直接进下拉搜索框
    nextTick(() => {
      document.querySelector("[data-part-search] input")?.focus({ preventScroll: true });
    });
  }
};

const getFilteredParts = (query) => {
  if (!query || !query.trim()) return partsList.value.slice(0, 10);
  const q = query.toLowerCase().trim();
  return partsList.value
    .filter(
      (p) =>
        p.code.toLowerCase().includes(q) || p.name.toLowerCase().includes(q),
    )
    .slice(0, 20);
};

const selectPartForItem = (item, part) => {
  item.code = part.code;
  item.name = part.name;
  item.brand = part.brand;
  item.unit_price = part.cost_price || part.price || 0;
  item.base_unit_allows_decimal = Boolean(part.base_unit_allows_decimal);
  item.showDropdown = false;
};

/* ───── 缺失商品：复用商品批量建档弹窗并回填采购行 ───── */
const bulkCreateVisible = ref(false);
const bulkCreateInitialRows = ref([]);
const bulkCreateContext = ref(null);
const bulkTargetLineIndex = ref(-1);

const openBulkFromLine = (item, index) => {
  item.showDropdown = false;
  bulkTargetLineIndex.value = index;
  const query = String(item.searchQuery || "").trim();
  if (query) {
    const looksLikeCode = query.length >= 3 && !query.includes(" ");
    bulkCreateInitialRows.value = [
      looksLikeCode ? { code: query, name: "", brand: "GENERAL" } : { code: "", name: query, brand: "GENERAL" },
    ];
  } else {
    bulkCreateInitialRows.value = [];
  }
  bulkCreateContext.value = {
    title: localize("Crear producto desde Orden de Compra"),
    subtitle: localize("Los productos creados en Inventario se vincularán automáticamente a las líneas de esta orden."),
    badge: query ? localizeTemplate("Buscando: {q}", { q: query }) : localize("Nueva orden"),
  };
  bulkCreateVisible.value = true;
};

const fillPOLineFromCreatedPart = (line, part) => {
  line.code = part.code;
  line.name = part.name;
  line.brand = part.brand || "GENERAL";
  line.unit_price = Number(part.cost_price || part.price || 0);
  line.base_unit_allows_decimal = Boolean(part.base_unit_allows_decimal ?? partForLine(part)?.base_unit_allows_decimal);
  line.searchQuery = "";
  line.showDropdown = false;
};

const handleBulkCreated = async (created = []) => {
  const products = (created || []).filter(Boolean);
  if (!products.length) return;
  await fetchParts();
  let queue = [...products];
  const targetIndex = bulkTargetLineIndex.value;
  const target = poForm.value.items[targetIndex];
  const targetQuery = String(target?.searchQuery || "").trim().toUpperCase();
  const canFillTarget =
    target &&
    (!target.code || String(target.code).trim().toUpperCase() === targetQuery);
  if (canFillTarget) {
    fillPOLineFromCreatedPart(target, queue[0]);
    queue = queue.slice(1);
  }
  for (const product of queue) {
    const line = {
      code: "",
      name: "",
      brand: "",
      quantity: 1,
      unit_price: 0,
      base_unit_allows_decimal: false,
      searchQuery: "",
      showDropdown: false,
    };
    fillPOLineFromCreatedPart(line, product);
    poForm.value.items.push(line);
  }
  poForm.value.items.forEach((line) => { line.showDropdown = false; });
  bulkTargetLineIndex.value = -1;
};

const poSubtotalAmount = computed(() => {
  return poForm.value.items.reduce(
    (sum, item) =>
      sum + (Number(item.quantity) || 0) * (Number(item.unit_price) || 0),
    0,
  );
});
const totalPOAmount = computed(
  () =>
    poSubtotalAmount.value +
    (Number(poForm.value.iva_amount_usd) || 0) +
    (Number(poForm.value.igtf_amount_usd) || 0),
);

const openSupplierModal = () => {
  showSupplierDropdown.value = false;
  newSupplierForm.value = {
    name: "",
    contact_person: "",
    phone: "",
    rif_or_cedula: "",
    address: "",
    payment_terms: 30,
    credit_limit: 5000,
  };
  isSupplierModalVisible.value = true;
};

const saveNewSupplier = async () => {
  if (!newSupplierForm.value.name.trim())
    return showToast("" + tExt.value.toastNoName);
  if (isSavingSupplier.value) return;
  isSavingSupplier.value = true;
  try {
    const res = await apiFetch("/api/suppliers", {
      method: "POST",
      body: JSON.stringify(newSupplierForm.value),
    });
    if (res.ok) {
      const data = await res.json();
      showToast("" + tExt.value.toastSupCreated);
      await fetchSuppliers();
      poForm.value.supplier_name = data.name;
      isSupplierModalVisible.value = false;
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar", "error");
  } finally {
    isSavingSupplier.value = false;
  }
};

const openEditOrder = async (order) => {
  try {
    const res = await apiFetch(`/api/purchase-orders/${order.id}`);
    if (!res.ok) throw new Error("load_failed");
    const detail = await res.json();
    const rawItems = Array.isArray(detail.items) ? detail.items : [];
    editingOrderId.value = order.id;
    poForm.value = {
      supplier_name: detail.supplier_name || getSupplierName(detail.supplier_id) || "",
      po_no: detail.po_no || "",
      expected_date: detail.expected_date || "",
      payment_terms_days: detail.payment_terms_days ?? 30,
      supplier_invoice_no: detail.supplier_invoice_no || "",
      iva_amount_usd: Number(detail.iva_amount_usd) || 0,
      igtf_amount_usd: Number(detail.igtf_amount_usd) || 0,
      notes: detail.notes || "",
      items: rawItems.map((item) => ({
        code: item.code || "",
        name: item.name || "",
        brand: item.brand || "GENERAL",
        quantity: Number(item.quantity) || 1,
        unit_price: Number(item.unit_price) || 0,
        searchQuery: "",
        showDropdown: false,
        searchResults: [],
      })),
    };
    if (poForm.value.items.length === 0) addPOLine();
    showSupplierDropdown.value = false;
    supplierSearchQuery.value = "";
    isCreateModalVisible.value = true;
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al cargar la orden");
  }
};

const submitPO = async () => {
  const finalSupplierName = poForm.value.supplier_name.trim() || "Default";
  const validItems = poForm.value.items.filter((i) => i.code && i.quantity > 0);
  if (validItems.length === 0) return showToast(t.value?.common_extra?.updateError || "Error al actualizar");

  isSubmittingPO.value = true;
  try {
    const payload = {
      supplier_name: finalSupplierName,
      po_no: poForm.value.po_no.trim() || null,
      expected_date: poForm.value.expected_date || null,
      payment_terms_days:
        poForm.value.payment_terms_days === "" ||
        poForm.value.payment_terms_days === null
          ? null
          : Number(poForm.value.payment_terms_days),
      supplier_invoice_no: poForm.value.supplier_invoice_no.trim() || null,
      iva_amount_usd: Number(poForm.value.iva_amount_usd) || 0,
      igtf_amount_usd: Number(poForm.value.igtf_amount_usd) || 0,
      notes: poForm.value.notes.trim() || null,
      items: validItems.map((i) => ({
        code: i.code,
        name: i.name,
        brand: i.brand,
        quantity: normalizeQty(i.quantity, {
          allowDecimal: lineAllowsDecimal(i),
          min: 1,
        }),
        unit_price: Number(i.unit_price),
      })),
    };
    const isEditing = Boolean(editingOrderId.value);
    const res = await apiFetch(
      isEditing ? `/api/purchase-orders/${editingOrderId.value}` : "/api/purchase-orders",
      {
        method: isEditing ? "PUT" : "POST",
        body: JSON.stringify(payload),
      },
    );
    if (res.ok) {
      showToast(isEditing ? "Orden de compra actualizada" : "" + tExt.value.toastPoCreated);
      editingOrderId.value = null;
      isCreateModalVisible.value = false;
      fetchOrders();
      fetchSuppliers();
      fetchSuggestions();
    }
  } catch (e) {
    showToast(t.value?.common_extra?.updateError || "Error al actualizar");
  } finally {
    isSubmittingPO.value = false;
  }
};


const pdfPreviewVisible = ref(false);
const pdfPreviewUrl = ref("");
const pdfPreviewName = ref("");
const pdfPreviewTitle = ref("");
let pdfPreviewObjectUrl = "";

const releasePdfPreview = () => {
  if (pdfPreviewObjectUrl) URL.revokeObjectURL(pdfPreviewObjectUrl);
  pdfPreviewObjectUrl = "";
  pdfPreviewUrl.value = "";
};

watch(pdfPreviewVisible, (open) => {
  if (!open) releasePdfPreview();
});

const printA4PurchaseOrder = async (order) => {
  const id = Number(order?.id ?? order?.po_id);
  if (!Number.isInteger(id) || id <= 0) {
    showToast(localize("No se pudo identificar la orden."), "error");
    return;
  }
  try {
    const copy = hasPermission("data:cost_view") ? "full" : "receipt";
    const res = await apiFetch(`/api/purchase-orders/${id}/pdf?copy=${copy}${pdfPaperQuery()}`);
    if (!res.ok) throw new Error(await readApiError(res));
    const blob = await res.blob();
    releasePdfPreview();
    pdfPreviewObjectUrl = URL.createObjectURL(blob);
    pdfPreviewUrl.value = pdfPreviewObjectUrl;
    pdfPreviewName.value = `orden_compra_${order?.po_no || id}_${copy}.pdf`;
    pdfPreviewTitle.value = `${localize("Orden de compra")} ${order?.po_no || id}`;
    pdfPreviewVisible.value = true;
  } catch (e) {
    showToast(e.message || localize("Error al imprimir"), "error");
  }
};

  return {
    isCreateModalVisible,
    isSubmittingPO,
    editingOrderId,
    poForm,
    showSupplierDropdown,
    supplierSearchQuery,
    supplierPickerRef,
    supplierPickerBtnRef,
    isSupplierModalVisible,
    isSavingSupplier,
    newSupplierForm,
    generatePOFromSuggestions,
    openCreateModal,
    openCreateModalForSupplier,
    addPOLine,
    removePOLine,
    filteredSuppliers,
    selectSupplier,
    toggleSupplierPicker,
    onSupplierOutsideClick,
    openPartDropdown,
    getFilteredParts,
    selectPartForItem,
    bulkCreateVisible,
    bulkCreateInitialRows,
    bulkCreateContext,
    bulkTargetLineIndex,
    openBulkFromLine,
    fillPOLineFromCreatedPart,
    handleBulkCreated,
    poSubtotalAmount,
    totalPOAmount,
    openSupplierModal,
    saveNewSupplier,
    openEditOrder,
    submitPO,
    pdfPreviewVisible,
    pdfPreviewUrl,
    pdfPreviewName,
    pdfPreviewTitle,
    releasePdfPreview,
    printA4PurchaseOrder,
  };
}
