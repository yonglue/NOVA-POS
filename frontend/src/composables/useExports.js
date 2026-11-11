import { apiUrl } from "../utils/api";
import { apiDownload } from "../utils/download";

export function useExports() {
  const exportTransactionsExcel = (params = {}) => {
    const query = new URLSearchParams();
    if (params.q) query.append("q", params.q);
    if (params.txType && params.txType !== "ALL") {
      query.append("tx_type", params.txType);
    }
    if (params.startDate) query.append("start_date", params.startDate);
    if (params.endDate) query.append("end_date", params.endDate);
    if (params.minAmount) query.append("min_amount", params.minAmount);
    if (params.maxAmount) query.append("max_amount", params.maxAmount);
    
    const qs = query.toString();
    const url = `/api/export/transactions${qs ? '?' + qs : ''}`;
    return apiDownload(url, "TOS_Transactions.csv");
  };
  const exportPartsExcel = () =>
    apiDownload("/api/export/parts", "TOS_Parts_Catalog.csv");
  const exportClientsExcel = () =>
    apiDownload("/api/export/clients", "TOS_Clients_Directory.csv");
  const downloadDatabaseBackup = () =>
    apiDownload("/api/backup/download", "tos_backup.db");
  const downloadPartsTemplate = () =>
    window.open(apiUrl("/api/export/template/parts"), "_blank");
  return {
    exportTransactionsExcel,
    exportPartsExcel,
    exportClientsExcel,
    downloadDatabaseBackup,
    downloadPartsTemplate,
  };
}
