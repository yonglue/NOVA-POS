import { computed, nextTick, ref } from "vue";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../utils/searchUtils";

/** PosCartTable 行内商品搜索：下拉定位、结果过滤、聚焦/输入/失焦处理。 */
export function usePosCartSearch({
  getPartsList,
  displayRows,
  containerRef,
  codeInputs,
  descInputs,
  headerHeight,
}) {
  const activeSearchKey = ref(null);
  const activeSearchField = ref("code");
  const activeSearchIndex = ref(0);
  const searchFocusToken = ref(0);
  const dropdownPos = ref({ top: 0, left: 0, width: 560 });
  const dropdownListRef = ref(null);

  const activeRow = computed(
    () => displayRows.value.find((row) => row._key === activeSearchKey.value) || null,
  );
  const activeSearchQuery = computed(() => {
    const row = activeRow.value;
    if (!row) return "";
    return String(
      activeSearchField.value === "desc" ? row._descQuery : row._codeQuery,
    ).trim();
  });

  const searchResults = computed(() => {
    if (!activeSearchQuery.value) return [];
    const fields =
      activeSearchField.value === "desc"
        ? ["name", "brand", "code"]
        : PRODUCT_SEARCH_FIELDS;
    return filterBySmartSearch(
      getPartsList() || [],
      activeSearchQuery.value,
      fields,
      12,
    );
  });

  const dropdownStyle = computed(() => ({
    top: `${dropdownPos.value.top}px`,
    left: `${dropdownPos.value.left}px`,
    width: `${dropdownPos.value.width}px`,
  }));

  const positionDropdown = (inputEl) => {
    const rect = inputEl?.getBoundingClientRect?.();
    if (!rect) return;
    const width = Math.min(Math.max(rect.width, 560), 760, window.innerWidth - 24);
    const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
    let top = rect.bottom + 4;
    if (top + 320 > window.innerHeight) {
      top = Math.max(12, rect.top - 324);
    }
    dropdownPos.value = { top, left, width };
  };

  const activeSearchInput = () => {
    const row = activeRow.value;
    if (!row) return null;
    return activeSearchField.value === "desc"
      ? descInputs.get(row._key)
      : codeInputs.get(row._key);
  };

  const closeSearch = () => {
    activeSearchKey.value = null;
    activeSearchIndex.value = 0;
    activeSearchField.value = "code";
  };

  // 搜索结果使用 fixed 定位；表格滚动/横向拖动时要跟着当前输入框一起移动，
  // 而不是固定在视口某处。输入框滚出表格可视区时直接收起。
  const syncDropdownToInput = () => {
    if (!activeSearchKey.value) return;
    const input = activeSearchInput();
    const container = containerRef.value;
    if (!input || !container) {
      closeSearch();
      return;
    }
    const inputRect = input.getBoundingClientRect();
    const containerRect = container.getBoundingClientRect();
    const visibleTop = containerRect.top + headerHeight;
    if (inputRect.top < visibleTop || inputRect.top > containerRect.bottom) {
      closeSearch();
      return;
    }
    positionDropdown(input);
  };

  const scrollActiveResultIntoView = () => {
    nextTick(() => {
      const list = dropdownListRef.value;
      const item = list?.querySelectorAll(".search-item")[activeSearchIndex.value];
      if (!list || !item) return;
      const itemTop = item.offsetTop;
      const itemBottom = itemTop + item.offsetHeight;
      const viewTop = list.scrollTop;
      const viewBottom = viewTop + list.clientHeight;
      if (itemTop < viewTop) list.scrollTop = itemTop;
      else if (itemBottom > viewBottom) list.scrollTop = itemBottom - list.clientHeight;
    });
  };

  const handleSearchFocus = (row, field, event) => {
    searchFocusToken.value += 1;
    activeSearchKey.value = row._key;
    activeSearchField.value = field;
    activeSearchIndex.value = 0;
    if (String(field === "desc" ? row._descQuery : row._codeQuery).trim()) {
      positionDropdown(event.target);
    }
  };

  const handleSearchInput = (row, field, event) => {
    if (field === "desc") row._descQuery = event.target.value;
    else row._codeQuery = event.target.value;
    activeSearchKey.value = row._key;
    activeSearchField.value = field;
    activeSearchIndex.value = 0;
    positionDropdown(event.target);
    scrollActiveResultIntoView();
  };

  const handleSearchBlur = (row, field) => {
    const token = searchFocusToken.value;
    setTimeout(() => {
      if (
        token === searchFocusToken.value &&
        activeSearchKey.value === row._key &&
        activeSearchField.value === field
      ) {
        closeSearch();
      }
    }, 120);
  };

  return {
    activeSearchKey,
    activeSearchField,
    activeSearchIndex,
    searchFocusToken,
    dropdownPos,
    dropdownListRef,
    activeRow,
    activeSearchQuery,
    searchResults,
    dropdownStyle,
    syncDropdownToInput,
    closeSearch,
    scrollActiveResultIntoView,
    handleSearchFocus,
    handleSearchInput,
    handleSearchBlur,
  };
}
