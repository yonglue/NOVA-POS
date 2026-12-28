import { ref } from "vue";
import { apiFetch } from "../utils/api";

/** 供应商未付单据弹窗与账龄截止日。 */
export function useSupplierUnpaidDocs({ fetchAgingRows }) {
  const agingAsOf = ref(
    new Date().toLocaleDateString("en-CA", { timeZone: "America/Caracas" }),
  );
  const unpaidDocsVisible = ref(false);
  const unpaidDocsLoading = ref(false);
  const unpaidDocsSupplier = ref(null);
  const unpaidDocsData = ref(null);

  const openUnpaidDocs = async (supplier) => {
    unpaidDocsSupplier.value = supplier;
    unpaidDocsData.value = null;
    unpaidDocsVisible.value = true;
    unpaidDocsLoading.value = true;
    try {
      const params = new URLSearchParams({ as_of: agingAsOf.value });
      const res = await apiFetch(`/api/suppliers/aging-report?${params.toString()}`);
      if (res && res.ok) {
        const arr = await res.json();
        if (Array.isArray(arr)) {
          const found = arr.find((x) => x.supplier_id === supplier.id);
          unpaidDocsData.value = found || null;
        }
      }
    } catch (e) {
      unpaidDocsData.value = null;
    } finally {
      unpaidDocsLoading.value = false;
    }
  };

  const onAgingAsOfChange = () => {
    if (unpaidDocsVisible.value && unpaidDocsSupplier.value) {
      openUnpaidDocs(unpaidDocsSupplier.value);
    }
    // 汇总卡的「逾期」跟着截止日走
    fetchAgingRows();
  };
  return {
    agingAsOf,
    unpaidDocsVisible,
    unpaidDocsLoading,
    unpaidDocsSupplier,
    unpaidDocsData,
    onAgingAsOfChange,
    openUnpaidDocs,
  };
}
