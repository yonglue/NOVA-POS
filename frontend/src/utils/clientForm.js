// 客户表单共享逻辑：PC ClientFormModal 与移动端 MobileClientEditSheet 共用同一套字段、RIF 归一化和提交 payload。

export const CLIENT_RIF_TYPES = ["V", "E", "J", "G"];
export const CLIENT_TAX_AGENT_TYPES = ["NONE", "SPE", "STATE", "PRECIOUS_METALS"];

export function createBlankClientForm() {
  return {
    name: "",
    client_code: "",
    store_name: "",
    client_type: "Normal",
    phone: "",
    address: "",
    rif_type: "V",
    rif_number: "",
    rif_or_cedula: "",
    notes: "",
    credit_limit: 0,
    discount_percent: 0,
    payment_terms: 30,
    tax_agent_type: "NONE",
    spe_valid_until: "",
    is_special_taxpayer: false,
  };
}

export function normalizeClientTaxAgentType(value, legacySpecial = false) {
  const raw = String(value || "").trim().toUpperCase().replace(/ /g, "_");
  if (CLIENT_TAX_AGENT_TYPES.includes(raw)) return raw;
  if (raw === "ORDINARY" || raw === "ORDINARIO") return "NONE";
  return legacySpecial ? "SPE" : "NONE";
}

export function splitClientRif(value, initial = {}) {
  if (initial.rif_type || initial.rif_number) {
    const initialType = String(initial.rif_type || "").toUpperCase();
    return {
      rif_type: CLIENT_RIF_TYPES.includes(initialType) ? initialType : "V",
      rif_number: String(initial.rif_number || ""),
    };
  }
  const raw = String(value || "").trim().toUpperCase();
  const match = raw.match(/^([VEJG])-?(\d{8,9})(?:-(\d))?$/);
  if (match) {
    return {
      rif_type: match[1],
      rif_number: match[3] ? `${match[2]}-${match[3]}` : match[2],
    };
  }
  return {
    rif_type: "V",
    rif_number: raw.replace(/^[VEJG]?[-\s]*/, "").replace(/[^\d-]/g, ""),
  };
}

export function normalizeClientRifNumber(value) {
  return String(value || "")
    .toUpperCase()
    .replace(/[^\d-]/g, "")
    .replace(/-+/g, "-")
    .replace(/^-/, "")
    .slice(0, 10);
}

export function buildClientFormFromProfile(initial = {}) {
  const rif = splitClientRif(initial.rif_or_cedula || initial.rif || "", initial);
  const taxAgentType = normalizeClientTaxAgentType(
    initial.tax_agent_type,
    Boolean(initial.is_special_taxpayer),
  );
  return {
    ...createBlankClientForm(),
    ...initial,
    ...rif,
    tax_agent_type: taxAgentType,
    spe_valid_until: initial.spe_valid_until || "",
  };
}

export function buildClientPayload(form, { requireTaxIdentity = false } = {}) {
  const source = form || {};
  const rifTypeRaw = String(source.rif_type || "").toUpperCase();
  const rifType = CLIENT_RIF_TYPES.includes(rifTypeRaw) ? rifTypeRaw : "V";
  const rifNumber = String(source.rif_number || "").trim();
  const rif = rifNumber ? `${rifType}-${rifNumber}` : "";

  if (requireTaxIdentity && source.tax_agent_type !== "NONE" && !rif) {
    return { error: "Indique el RIF del cliente para facturación fiscal." };
  }
  if (rifNumber && !/^\d{8,9}(-\d)?$/.test(rifNumber)) {
    return {
      error: "Formato de RIF inválido: 8-9 dígitos, con guion de verificación opcional.",
    };
  }

  const { rif_type, rif_number, ...rest } = source;
  const numberOrZero = (value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : 0;
  };
  return {
    payload: {
      ...rest,
      credit_limit: numberOrZero(rest.credit_limit),
      discount_percent: numberOrZero(rest.discount_percent),
      payment_terms: numberOrZero(rest.payment_terms),
      rif_or_cedula: rif,
      is_special_taxpayer: source.tax_agent_type !== "NONE",
      spe_valid_until:
        source.tax_agent_type === "SPE" ? source.spe_valid_until || null : null,
    },
  };
}