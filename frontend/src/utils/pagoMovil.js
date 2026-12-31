import { apiFetch } from "./api";

/**
 * Pago Móvil 参考号工具：标准化、格式校验、本机离线防重与后端预检。
 * 所有函数只处理本地数据/本地服务；NOVA POS 不调用任何银行接口。
 */

const STORAGE_KEY = "novapos_pago_movil_refs_v1";
const MAX_LOCAL_REFS = 500;

export function normalizePagoMovilReference(value) {
  return String(value ?? "")
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "");
}

export function validatePagoMovilReference(value) {
  const raw = String(value ?? "").trim();
  const normalized = normalizePagoMovilReference(raw);
  if (!raw || !normalized) {
    return {
      valid: false,
      code: "required",
      normalized,
      message: "Indique el número de referencia de Pago Móvil.",
    };
  }
  if (normalized.length < 4 || normalized.length > 24) {
    return {
      valid: false,
      code: "format",
      normalized,
      message:
        "La referencia de Pago Móvil debe tener entre 4 y 24 caracteres alfanuméricos.",
    };
  }
  return { valid: true, code: "", normalized, message: "" };
}

function readLocalRegistry() {
  if (typeof localStorage === "undefined") return {};
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    return parsed && typeof parsed === "object" && !Array.isArray(parsed)
      ? parsed
      : {};
  } catch {
    return {};
  }
}

export function hasLocalPagoMovilReference(reference) {
  const normalized = normalizePagoMovilReference(reference);
  if (!normalized) return null;
  const registry = readLocalRegistry();
  return registry[normalized] || null;
}

export function rememberLocalPagoMovilReference(reference, orderNo = "") {
  const normalized = normalizePagoMovilReference(reference);
  if (!normalized || typeof localStorage === "undefined") return;
  try {
    const registry = readLocalRegistry();
    registry[normalized] = {
      order_no: String(orderNo || ""),
      at: new Date().toISOString(),
    };
    const keys = Object.keys(registry);
    if (keys.length > MAX_LOCAL_REFS) {
      keys
        .sort((a, b) => String(registry[a]?.at || "").localeCompare(String(registry[b]?.at || "")))
        .slice(0, keys.length - MAX_LOCAL_REFS)
        .forEach((key) => delete registry[key]);
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(registry));
  } catch {
    /* 本地存储不可用时仍由后端防重兜底 */
  }
}

export function clearLocalPagoMovilReferences() {
  if (typeof localStorage === "undefined") return;
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

/**
 * 向后端只读预检参考号。
 * 返回 { valid, duplicate, normalized, order, code, message, unavailable }。
 * 网络失败/离线时 unavailable=true，由调用方决定是否继续离线入队；
 * 真正落单时后端仍会强制校验并防重。
 */
export async function checkPagoMovilReference(reference) {
  const local = validatePagoMovilReference(reference);
  if (!local.valid) {
    return {
      valid: false,
      duplicate: false,
      normalized: local.normalized,
      order: null,
      code: local.code,
      message: local.message,
      unavailable: false,
    };
  }
  try {
    const res = await apiFetch(
      `/api/pos/pago-movil/check-reference?reference=${encodeURIComponent(
        String(reference ?? "").trim(),
      )}`,
      { silent: true },
    );
    if (!res.ok) {
      return {
        valid: true,
        duplicate: false,
        normalized: local.normalized,
        order: null,
        code: null,
        message: null,
        unavailable: true,
      };
    }
    const data = await res.json();
    return { unavailable: false, ...data };
  } catch {
    return {
      valid: true,
      duplicate: false,
      normalized: local.normalized,
      order: null,
      code: null,
      message: null,
      unavailable: true,
    };
  }
}
