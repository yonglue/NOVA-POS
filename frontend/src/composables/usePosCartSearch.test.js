import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { ref, nextTick } from "vue";
import { usePosCartSearch } from "./usePosCartSearch";

function rect(left = 100, top = 90, width = 300) {
  return { left, top, width, bottom: top + 28, height: 28 };
}

function setup() {
  const parts = [
    { id: 1, code: "A001", name: "Leche Entera", brand: "GENERAL" },
    { id: 2, code: "B002", name: "Café Molido", brand: "NESCAFE" },
  ];
  const displayRows = ref([
    { _key: "line-1", _codeQuery: "", _descQuery: "" },
  ]);
  const containerRef = ref(null);
  const codeInputs = new Map();
  const descInputs = new Map();
  return {
    parts,
    displayRows,
    containerRef,
    codeInputs,
    descInputs,
    search: usePosCartSearch({
      getPartsList: () => parts,
      displayRows,
      containerRef,
      codeInputs,
      descInputs,
      headerHeight: 40,
    }),
  };
}

describe("usePosCartSearch", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("输入编码时更新查询、定位下拉并按编码筛选结果", async () => {
    const { displayRows, search } = setup();
    const row = displayRows.value[0];
    search.handleSearchInput(row, "code", {
      target: { value: "A001", getBoundingClientRect: () => rect() },
    });

    expect(search.activeSearchKey.value).toBe("line-1");
    expect(search.activeSearchField.value).toBe("code");
    expect(search.activeSearchQuery.value).toBe("A001");
    expect(search.searchResults.value.map((p) => p.code)).toEqual(["A001"]);
    expect(search.dropdownStyle.value).toEqual({ top: "122px", left: "100px", width: "560px" });
  });

  it("描述字段搜索按名称匹配，并忽略首尾空格", () => {
    const { displayRows, search } = setup();
    const row = displayRows.value[0];
    search.handleSearchInput(row, "desc", {
      target: { value: "  leche  ", getBoundingClientRect: () => rect() },
    });

    expect(search.activeSearchField.value).toBe("desc");
    expect(search.activeSearchQuery.value).toBe("leche");
    expect(search.searchResults.value.map((p) => p.code)).toEqual(["A001"]);
  });

  it("closeSearch 会清空激活行、选中项与字段", () => {
    const { displayRows, search } = setup();
    const row = displayRows.value[0];
    search.handleSearchInput(row, "desc", {
      target: { value: "cafe", getBoundingClientRect: () => rect() },
    });
    search.activeSearchIndex.value = 1;

    search.closeSearch();

    expect(search.activeSearchKey.value).toBeNull();
    expect(search.activeSearchField.value).toBe("code");
    expect(search.activeSearchIndex.value).toBe(0);
    expect(search.activeSearchQuery.value).toBe("");
  });

  it("失焦后在 120ms 且焦点令牌未变化时收起搜索", () => {
    const { displayRows, search } = setup();
    const row = displayRows.value[0];
    search.handleSearchFocus(row, "code", {
      target: { getBoundingClientRect: () => rect() },
    });

    search.handleSearchBlur(row, "code");
    expect(search.activeSearchKey.value).toBe("line-1");
    vi.advanceTimersByTime(119);
    expect(search.activeSearchKey.value).toBe("line-1");
    vi.advanceTimersByTime(1);
    expect(search.activeSearchKey.value).toBeNull();
  });

  it("聚焦新输入框后旧的失焦回调不会误关搜索", () => {
    const { displayRows, search } = setup();
    const row = displayRows.value[0];
    search.handleSearchFocus(row, "code", {
      target: { getBoundingClientRect: () => rect() },
    });
    search.handleSearchBlur(row, "code");
    search.handleSearchFocus(row, "desc", {
      target: { getBoundingClientRect: () => rect() },
    });

    vi.advanceTimersByTime(200);
    expect(search.activeSearchKey.value).toBe("line-1");
    expect(search.activeSearchField.value).toBe("desc");
  });

  it("滚动时输入框仍在容器内会同步下拉位置，离开可视区会收起", async () => {
    const { containerRef, displayRows, codeInputs, search } = setup();
    const row = displayRows.value[0];
    const input = { getBoundingClientRect: () => rect(200, 150, 280) };
    codeInputs.set("line-1", input);
    containerRef.value = { getBoundingClientRect: () => ({ top: 100, bottom: 500 }) };
    search.handleSearchFocus(row, "code", {
      target: { getBoundingClientRect: () => rect(200, 150, 280) },
    });

    search.syncDropdownToInput();
    expect(search.dropdownStyle.value.left).toBe("200px");

    input.getBoundingClientRect = () => rect(200, 20, 280);
    search.syncDropdownToInput();
    expect(search.activeSearchKey.value).toBeNull();
    await nextTick();
  });
});
