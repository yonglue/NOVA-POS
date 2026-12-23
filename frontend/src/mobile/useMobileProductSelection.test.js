import { describe, expect, it, vi, beforeEach } from "vitest";
import { nextTick, ref } from "vue";
import { useMobileProductSelection } from "./useMobileProductSelection";

const mockApiFetch = vi.fn();
const mockIsMobileOnline = ref(true);

vi.mock("../utils/api", () => ({
  apiFetch: (...args) => mockApiFetch(...args),
}));

vi.mock("./offline", () => ({
  get isMobileOnline() {
    return mockIsMobileOnline;
  },
}));

vi.mock("../composables/useI18n", () => ({
  localize: (text) => text,
  localizeTemplate: (template, vars = {}) =>
    Object.entries(vars).reduce(
      (acc, [key, value]) => acc.replaceAll(`{${key}}`, String(value)),
      template,
    ),
}));

describe("useMobileProductSelection", () => {
  beforeEach(() => {
    mockApiFetch.mockReset();
    mockIsMobileOnline.value = true;
  });

  it("toggles selection mode, selects items, and delegates detail open outside selection mode", () => {
    const parts = ref([
      { id: 1, name: "A", stock: 0 },
      { id: 2, name: "B", stock: 3 },
    ]);
    const canManageProducts = ref(true);
    const showToast = vi.fn();
    const onOpenDetail = vi.fn();
    const selection = useMobileProductSelection({
      parts,
      canManageProducts,
      showToast,
      onOpenDetail,
    });

    selection.handlePartCardClick(parts.value[0]);
    expect(onOpenDetail).toHaveBeenCalledWith(parts.value[0]);

    selection.enterSelectionMode();
    expect(selection.selectionMode.value).toBe(true);
    selection.handlePartCardClick(parts.value[0]);
    expect(selection.selectedIds.value).toEqual([1]);
    expect(selection.isPartSelected(parts.value[0])).toBe(true);
    expect(selection.allLoadedSelected.value).toBe(false);

    selection.toggleSelectAll();
    expect(selection.selectedIds.value).toEqual([1, 2]);
    expect(selection.allLoadedSelected.value).toBe(true);
    expect(selection.selectedStockCount.value).toBe(1);
    expect(selection.batchDeleteMessage.value).toContain("Los productos con stock se omitirán");

    selection.toggleSelectAll();
    expect(selection.selectedIds.value).toEqual([]);
  });

  it("prunes selectedIds when parts list changes", async () => {
    const parts = ref([
      { id: 1, name: "A", stock: 0 },
      { id: 2, name: "B", stock: 0 },
    ]);
    const selection = useMobileProductSelection({
      parts,
      canManageProducts: ref(true),
      showToast: vi.fn(),
    });

    selection.enterSelectionMode();
    selection.toggleSelectAll();
    expect(selection.selectedIds.value).toEqual([1, 2]);

    parts.value = [{ id: 2, name: "B", stock: 0 }];
    await nextTick();
    expect(selection.selectedIds.value).toEqual([2]);
  });

  it("blocks batch delete confirmation while offline and handles deleted/archived/failed results", async () => {
    const parts = ref([
      { id: 1, name: "A", stock: 0 },
      { id: 2, name: "B", stock: 0 },
      { id: 3, name: "C", stock: 0 },
    ]);
    const showToast = vi.fn();
    const onRefreshAfterDelete = vi.fn().mockResolvedValue(undefined);
    const selection = useMobileProductSelection({
      parts,
      canManageProducts: ref(true),
      showToast,
      onRefreshAfterDelete,
    });

    selection.enterSelectionMode();
    selection.toggleSelectAll();

    mockIsMobileOnline.value = false;
    selection.openBatchDeleteConfirm();
    expect(selection.batchDeleteConfirmOpen.value).toBe(false);
    expect(showToast).toHaveBeenCalledWith(
      "Sin conexión: eliminar productos requiere conexión.",
      "error",
    );

    mockIsMobileOnline.value = true;
    selection.openBatchDeleteConfirm();
    expect(selection.batchDeleteConfirmOpen.value).toBe(true);

    mockApiFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: "deleted" }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: "archived" }) })
      .mockResolvedValueOnce({ ok: false });

    await selection.confirmBatchDelete();

    expect(selection.selectionMode.value).toBe(false);
    expect(selection.selectedIds.value).toEqual([]);
    expect(parts.value.map((item) => item.id)).toEqual([3]);
    expect(onRefreshAfterDelete).toHaveBeenCalledTimes(1);
    expect(showToast).toHaveBeenLastCalledWith(
      "Eliminación completa: 1 eliminados, 1 archivados, 1 fallidos",
      "error",
    );
  });
});
