import { ref } from "vue";

/** App.vue 流水页签的筛选状态与加载请求参数。 */
export function useTransactionFilters({ fetchTransactions }) {
  const txCurrentTab = ref("ALL");
  const txSearchQuery = ref("");
  const txStartDate = ref("");
  const txEndDate = ref("");

  const buildParams = (overrides = {}) => ({
    page: 1,
    type: txCurrentTab.value === "ALL" ? "" : txCurrentTab.value,
    q: txSearchQuery.value,
    startDate: txStartDate.value,
    endDate: txEndDate.value,
    ...overrides,
  });

  const onTransactionsChangeTab = (tab) => {
    txCurrentTab.value = tab;
    fetchTransactions(buildParams());
  };

  const onTransactionsChangePage = (page) => {
    fetchTransactions(buildParams({ page }));
  };

  const onTransactionsSearchChange = (params) => {
    txSearchQuery.value = params.q;
    txStartDate.value = params.startDate;
    txEndDate.value = params.endDate;
    fetchTransactions(buildParams());
  };

  const loadInventoryTransactions = () => {
    txCurrentTab.value = "ALL";
    fetchTransactions({ page: 1, type: "" });
  };

  return {
    txCurrentTab,
    txSearchQuery,
    txStartDate,
    txEndDate,
    onTransactionsChangeTab,
    onTransactionsChangePage,
    onTransactionsSearchChange,
    loadInventoryTransactions,
  };
}
