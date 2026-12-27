// @ts-check
import { apiFetch } from "../utils/api"

/** @typedef {import("./schema").components["schemas"]["FiscalTerminalPayload"]} FiscalTerminalPayload */
/** @typedef {import("./schema").components["schemas"]["FiscalProbePayload"]} FiscalProbePayload */
/** @typedef {import("./schema").components["schemas"]["FiscalAgentTestPayload"]} FiscalAgentTestPayload */
/** @typedef {import("./schema").components["schemas"]["FiscalPaymentMethodsPayload"]} FiscalPaymentMethodsPayload */
/** @typedef {import("./schema").components["schemas"]["FiscalReprintPayload"]} FiscalReprintPayload */

/**
 * 税控终端接口的唯一入口。
 *
 * 只负责路径与请求形状；是否解读错误、要不要刷新列表仍由调用方决定。
 * 请求体类型来自后端 /openapi.json（src/api/schema.d.ts，npm run api:types 重新生成）。
 */
export const fiscalTerminalsApi = {
  serialPorts: () => apiFetch("/api/fiscal/serial-ports"),

  terminals: () => apiFetch("/api/fiscal/terminals"),

  /** @param {FiscalTerminalPayload} payload */
  saveTerminal: (payload) =>
    apiFetch("/api/fiscal/terminals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  /** @param {FiscalProbePayload} payload */
  probe: (payload) =>
    apiFetch("/api/fiscal/terminals/probe", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  /** @param {FiscalAgentTestPayload} payload */
  testAgent: (payload) =>
    apiFetch("/api/fiscal/agents/test", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  /** @param {number} terminalId */
  pairingKey: (terminalId) =>
    apiFetch("/api/fiscal/agents/pairing-key", {
      method: "POST",
      body: JSON.stringify({ fiscal_terminal_id: terminalId }),
    }),

  /**
   * @param {number} terminalId
   * @param {FiscalPaymentMethodsPayload["methods"]} methods
   * @param {{ printReport?: boolean }} [options]
   */
  programPaymentMethods: (terminalId, methods, { printReport = true } = {}) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/payment-methods`, {
      method: "POST",
      body: JSON.stringify({ methods, print_report: printReport }),
    }),

  /**
   * @param {number} terminalId
   * @param {FiscalReprintPayload} [body]
   */
  reprint: (terminalId, body = {}) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/reprint`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  /** @param {number} terminalId */
  setDefault: (terminalId) =>
    apiFetch(`/api/fiscal/terminals/${terminalId}/default`, { method: "POST" }),
}
