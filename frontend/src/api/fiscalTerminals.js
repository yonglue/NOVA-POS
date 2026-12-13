import { apiFetch } from "../utils/api"

/**
 * 税控终端接口的唯一入口。
 *
 * 只负责路径与请求形状；是否解读错误、要不要刷新列表仍由调用方决定。
 */
export const fiscalTerminalsApi = {
  serialPorts: () => apiFetch("/api/fiscal/serial-ports"),

  terminals: () => apiFetch("/api/fiscal/terminals"),

  saveTerminal: (payload) =>
    apiFetch("/api/fiscal/terminals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  probe: (payload) =>
    apiFetch("/api/fiscal/terminals/probe", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  testAgent: (payload) =>
    apiFetch("/api/fiscal/agents/test", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  pairingKey: (terminalId) =>
    apiFetch("/api/fiscal/agents/pairing-key", {
      method: "POST",
      body: JSON.stringify({ fiscal_terminal_id: terminalId }),
    }),

  programPaymentMethods: (terminalId, methods, { printReport = true } = {}) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/payment-methods`, {
      method: "POST",
      body: JSON.stringify({ methods, print_report: printReport }),
    }),

  reprint: (terminalId, body = {}) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/reprint`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  setDefault: (terminalId) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/default`, { method: "POST" }),
}
