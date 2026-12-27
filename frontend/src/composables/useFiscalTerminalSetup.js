import { ref, computed, watch } from "vue";
import { fiscalTerminalsApi } from "../api/fiscalTerminals";
import { readApiError } from "../utils/api";
import { localize, localizeTemplate } from "./useI18n";
import { getTerminalId } from "../utils/api";

/**
 * 设置页「终端 fiscal」区块：串口/代理终端注册、探测、付款方式编程、重打与默认终端切换。
 */
export function useFiscalTerminalSetup({ showToast }) {
// Terminal fiscal
const fiscalPorts = ref([]);
const fiscalTerminals = ref([]);
const fiscalProbe = ref(null);
const fiscalProbeError = ref("");
const isLoadingFiscalPorts = ref(false);
const isProbingFiscal = ref(false);
const isSavingFiscal = ref(false);
const isProgrammingMethods = ref(false);
const isPrintingProgramReport = ref(false);
const isReprintingLast = ref(false);
const isReprintingNumber = ref(false);
const fiscalReprintType = ref("F");
const fiscalReprintNumber = ref("");
const fiscalReprintEnd = ref("");
const isSettingFiscalDefault = ref(false);
const showFiscalAdvanced = ref(false);
// 支付方式草稿：编号 + 票面名称，保存后随终端一起落库，可一键写进打印机。
const createFiscalMethods = () => [
  { key: "cash_bs", label: "Efectivo Bs", code: "01", name: "EFECTIVO BS" },
  { key: "card", label: "Tarjeta débito", code: "02", name: "TARJETA DEBITO" },
  { key: "card_credit", label: "Tarjeta crédito", code: "03", name: "TARJETA CRED" },
  { key: "pago_movil", label: "Pago Móvil", code: "04", name: "PAGO MOVIL" },
  { key: "transfer", label: "Transferencia", code: "06", name: "TRANSFERENCIA" },
  { key: "credit", label: "Crédito", code: "07", name: "CREDITO" },
  { key: "cash_usd", label: "Efectivo USD", code: "20", name: "EFECTIVO USD" },
  { key: "transfer_usd", label: "Transferencia USD", code: "21", name: "TRANSF USD" },
];

const fiscalForm = ref({
  code: "01",
  name: "Caja 1",
  driver_key: "pp9",
  mode: "training",
  port: "",
  fiscal_serial: "",
  cashier_secret: "",
  agent_url: "",
  agent_key: "",
  upstream_driver_key: "pp9",
  methods: createFiscalMethods(),
  is_default: true,
});

// Agent 型终端：没有本地串口，改填收银机上代理的地址与钥匙。
const isAgentDriver = computed(() => fiscalForm.value.driver_key === "agent");
const isGeneratingKey = ref(false);
const pairingKey = ref("");
// Agent 自报的工位与当前机器码不一致 —— 串机风险，只警告不拦（可能还没启动注册）。
const localTerminalId = (() => {
  try {
    return getTerminalId();
  } catch (e) {
    return "";
  }
})();
const agentTerminalMismatch = computed(() => {
  const reported = fiscalProbe.value?.agent_terminal_id;
  return Boolean(reported && localTerminalId && reported !== localTerminalId);
});

// 切换连接方式（串口 / 代理）后，上一次的探测结果不作数，必须重测。
watch(
  () => fiscalForm.value.driver_key,
  () => {
    fiscalProbe.value = null;
    fiscalProbeError.value = "";
    pairingKey.value = "";
  },
);
const fiscalProbeOk = computed(() => {
  const probe = fiscalProbe.value;
  if (!probe?.ready) return false;
  // Agent 只证明"代理活着且认这把钥匙"，机器状态由代理自己转述，这里不重复判定。
  if (probe.transport === "agent") return true;
  // 训练模式的机器 fiscal_mode=false，但连接是好的，允许保存。
  return Boolean(probe.fiscal_mode || probe.mode === "TRAINING");
});

const fiscalDriverLabel = computed(() => {
  const labels = {
    pp9: "ACLAS PP9 Plus",
    hka80: "FISCAT HKA80",
    agent: "Agente de impresión",
  };
  return localize(labels[fiscalForm.value.driver_key] || "FISCAT HKA80");
});

const fiscalDriverKeyLabel = (key) => {
  const labels = {
    pp9: "ACLAS PP9 Plus",
    hka80: "FISCAT HKA80",
    agent: "Agente de impresión",
    mock: "Mock",
  };
  return localize(labels[key] || key || "-");
};

const fiscalModeLabel = (mode) => {
  const value = String(mode || "").toUpperCase();
  if (!value) return "-";
  if (value.startsWith("TRAIN")) return localize("Entrenamiento (no fiscal)");
  if (value.startsWith("FISC")) return localize("Fiscal (facturación real)");
  return String(mode);
};

const fiscalTerminalPort = (terminal) => terminal?.port || "";

// 终端里存的是 {bucket: code} 和 {code: name}，这里还原成表格草稿。
const fiscalMethodsFromTerminal = (terminal) => {
  const codes = terminal?.payment_methods || {};
  const names = terminal?.payment_method_names || {};
  return createFiscalMethods().map((method) => {
    const code = codes[method.key] || method.code;
    return {
      ...method,
      code: String(code).padStart(2, "0"),
      name: names[String(code).padStart(2, "0")] || method.name,
    };
  });
};

const fiscalTerminalForForm = computed(() =>
  fiscalTerminals.value.find(
    (terminal) => terminal.code === fiscalForm.value.code.trim(),
  ),
);

const fillFiscalForm = (terminal, preserveProbe = false) => {
  fiscalForm.value = {
    code: terminal.code || "01",
    name: terminal.name || "Caja 1",
    driver_key: ["hka80", "agent"].includes(terminal.driver_key)
      ? terminal.driver_key
      : "pp9",
    mode: terminal.mode === "fiscal" ? "fiscal" : "training",
    port: fiscalTerminalPort(terminal),
    fiscal_serial: terminal.fiscal_serial || "",
    cashier_secret: "",
    agent_url: terminal.agent_url || "",
    // 后端不回传 agent_key，留空表示"不修改"
    agent_key: "",
    upstream_driver_key: terminal.upstream_driver_key || "pp9",
    methods: fiscalMethodsFromTerminal(terminal),
    is_default: Boolean(terminal.is_default),
  };
  pairingKey.value = "";
  if (!preserveProbe) {
    fiscalProbe.value = null;
    fiscalProbeError.value = "";
  }
};

const loadFiscalPorts = async () => {
  isLoadingFiscalPorts.value = true;
  try {
    const res = await fiscalTerminalsApi.serialPorts();
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    fiscalPorts.value = data.items || [];
    if (!fiscalForm.value.port && fiscalPorts.value.length) {
      const preferred =
        fiscalPorts.value.find((port) =>
          /28E9:018A|GD32|usbmodem/i.test(
            `${port.hwid || ""} ${port.description || ""}`,
          ),
        ) ||
        fiscalPorts.value.find((port) => port.device.includes("/cu.usbmodem")) ||
        fiscalPorts.value.find((port) => port.device.includes("/cu.")) ||
        fiscalPorts.value[0];
      fiscalForm.value.port = preferred.device;
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isLoadingFiscalPorts.value = false;
  }
};

const loadFiscalTerminals = async ({ preserveProbe = false } = {}) => {
  try {
    const res = await fiscalTerminalsApi.terminals();
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    fiscalTerminals.value = data.items || [];
    const real =
      fiscalTerminals.value.find((terminal) => terminal.is_default) ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "pp9") ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "hka80");
    if (real) fillFiscalForm(real, preserveProbe);
  } catch (e) {
    showToast(localize("Error de red"), "error");
  }
};

const loadFiscalSetup = async () => {
  await loadFiscalPorts();
  await loadFiscalTerminals();
};

const probeFiscalAgent = async () => {
  const baseUrl = fiscalForm.value.agent_url.trim();
  if (!baseUrl) {
    return showToast(localize("Escriba la dirección del agente"), "error");
  }
  isProbingFiscal.value = true;
  fiscalProbe.value = null;
  fiscalProbeError.value = "";
  try {
    const res = await fiscalTerminalsApi.testAgent({
      base_url: baseUrl,
      // 留空则后端用该终端已存的 key 试连，避免把明文 key 反复送到浏览器
      agent_key: fiscalForm.value.agent_key || null,
      terminal_code: fiscalForm.value.code.trim() || null,
    });
    if (!res.ok) {
      fiscalProbeError.value = await readApiError(res);
      return;
    }
    const data = await res.json();
    if (data.status !== "ok") {
      fiscalProbeError.value = `${data.code}: ${data.message}`;
      return;
    }
    fiscalProbe.value = { ...data, ready: true, transport: "agent" };
  } catch (e) {
    fiscalProbeError.value = localize("Error de red");
  } finally {
    isProbingFiscal.value = false;
  }
};

const probeFiscal = async () => {
  if (isAgentDriver.value) {
    return probeFiscalAgent();
  }
  if (!fiscalForm.value.port) {
    return showToast(localize("Seleccione un puerto serial"), "error");
  }
  isProbingFiscal.value = true;
  fiscalProbe.value = null;
  fiscalProbeError.value = "";
  try {
    const res = await fiscalTerminalsApi.probe({
      port: fiscalForm.value.port,
      driver_key: fiscalForm.value.driver_key,
      mode: fiscalForm.value.mode,
      cashier_secret: fiscalForm.value.cashier_secret || null,
      fiscal_serial: fiscalForm.value.fiscal_serial || null,
    });
    if (!res.ok) {
      fiscalProbeError.value = await readApiError(res);
      return;
    }
    fiscalProbe.value = await res.json();
    if (fiscalProbe.value?.identity?.machine_registration) {
      fiscalForm.value.fiscal_serial =
        fiscalProbe.value.identity.machine_registration;
    }
  } catch (e) {
    fiscalProbeError.value = localize("Error de red");
  } finally {
    isProbingFiscal.value = false;
  }
};

const saveFiscalTerminal = async () => {
  if (!fiscalProbeOk.value) {
    return showToast(localize("Primero debe probar la máquina fiscal"), "error");
  }
  isSavingFiscal.value = true;
  try {
    const payload = {
      code: fiscalForm.value.code.trim(),
      name: fiscalForm.value.name.trim() || fiscalDriverLabel.value,
      driver_key: fiscalForm.value.driver_key,
      mode: fiscalForm.value.mode,
      fiscal_serial: fiscalForm.value.fiscal_serial.trim(),
      payment_methods: Object.fromEntries(
        fiscalForm.value.methods
          .filter((method) => method.code.trim())
          .map((method) => [method.key, method.code.trim().padStart(2, "0")]),
      ),
      is_default: Boolean(fiscalForm.value.is_default),
    };
    // connection_type 由后端按 driver 能力决定，前端不再硬写 serial
    if (isAgentDriver.value) {
      payload.agent_url = fiscalForm.value.agent_url.trim();
      payload.upstream_driver_key = fiscalForm.value.upstream_driver_key;
      // 只有真的填了新钥匙才发送；留空表示沿用库里的
      if (fiscalForm.value.agent_key) {
        payload.agent_key = fiscalForm.value.agent_key;
      }
    } else {
      payload.port = fiscalForm.value.port.trim();
    }
    if (fiscalForm.value.cashier_secret) {
      payload.cashier_secret = fiscalForm.value.cashier_secret;
    }
    const res = await fiscalTerminalsApi.saveTerminal(payload);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    await loadFiscalTerminals({ preserveProbe: true });
    showToast(localize("Terminal fiscal guardado"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSavingFiscal.value = false;
  }
};

const generatePairingKey = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de generar la clave"), "error");
  }
  isGeneratingKey.value = true;
  try {
    const res = await fiscalTerminalsApi.pairingKey(terminal.id);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    pairingKey.value = data.agent_key || "";
    // 新钥匙立刻回填到表单，再保存时不会被旧值覆盖
    fiscalForm.value.agent_key = pairingKey.value;
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isGeneratingKey.value = false;
  }
};

const copyPairingKey = async () => {
  try {
    await navigator.clipboard.writeText(pairingKey.value);
    showToast(localize("Clave copiada"), "success");
  } catch (e) {
    showToast(localize("No se pudo copiar"), "error");
  }
};

const fiscalMethodsPayload = () =>
  fiscalForm.value.methods
    .filter((method) => method.code.trim() && method.name.trim())
    .map((method) => ({
      code: method.code.trim().padStart(2, "0"),
      name: method.name.trim().toUpperCase().slice(0, 14),
    }));

const programFiscalMethods = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de grabar los medios de pago"), "error");
  }
  const methods = fiscalMethodsPayload();
  if (!methods.length) {
    return showToast(localize("No hay medios de pago para grabar"), "error");
  }
  isProgrammingMethods.value = true;
  try {
    const res = await fiscalTerminalsApi.programPaymentMethods(terminal.id, methods);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const data = await res.json();
    await loadFiscalTerminals({ preserveProbe: true });
    showToast(
      localizeTemplate("Medios de pago grabados: {count}", { count: methods.length }),
      "success",
    );
    if (data?.report_error) {
      showToast(data.report_error, "warning");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProgrammingMethods.value = false;
  }
};

const printFiscalProgramReport = async () => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de imprimir el reporte"), "error");
  }
  isPrintingProgramReport.value = true;
  try {
    // 打印编程报告不需要改名称，发送一条同名覆盖即可触发报告。
    const methods = fiscalMethodsPayload();
    const res = await fiscalTerminalsApi.programPaymentMethods(
      terminal.id,
      methods.length ? methods : [],
    );
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Reporte de programación enviado"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isPrintingProgramReport.value = false;
  }
};

const reprintFiscal = async ({ withNumber }) => {
  const terminal = fiscalTerminalForForm.value;
  if (!terminal) {
    return showToast(localize("Guarde el terminal antes de reimprimir"), "error");
  }
  const body = { doc_type: fiscalReprintType.value };
  if (withNumber) {
    const number = fiscalReprintNumber.value.trim();
    const end = fiscalReprintEnd.value.trim();
    if (!number) {
      return showToast(localize("Indique el número a reimprimir"), "error");
    }
    body.number = number;
    if (end) body.end_number = end;
  }
  const flag = withNumber ? isReprintingNumber : isReprintingLast;
  flag.value = true;
  try {
    const res = await fiscalTerminalsApi.reprint(terminal.id, body);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    showToast(localize("Reimpresión enviada a la máquina"), "success");
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    flag.value = false;
  }
};

const reprintFiscalLast = () => reprintFiscal({ withNumber: false });
const reprintFiscalNumber = () => reprintFiscal({ withNumber: true });

const makeFiscalDefault = async (terminal) => {
  if (!terminal || terminal.is_default) return;
  isSettingFiscalDefault.value = true;
  try {
    const res = await fiscalTerminalsApi.setDefault(terminal.id);
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    await loadFiscalTerminals();
    showToast(
      localizeTemplate("Terminal predeterminado: {code}", { code: terminal.code }),
      "success",
    );
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isSettingFiscalDefault.value = false;
  }
};

const restoreMockTerminal = async () => {
  const mock = fiscalTerminals.value.find(
    (terminal) => terminal.driver_key === "mock" || terminal.code === "MOCK-01",
  );
  if (!mock) {
    return showToast(localize("No hay terminal Mock registrado"), "error");
  }
  await makeFiscalDefault(mock);
  const currentMock = fiscalTerminals.value.find(
    (terminal) => terminal.driver_key === "mock" || terminal.code === "MOCK-01",
  );
  if (currentMock?.is_default) {
    const real =
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "pp9") ||
      fiscalTerminals.value.find((terminal) => terminal.driver_key === "hka80");
    if (real) fillFiscalForm(real);
  }
};

  return {
    fiscalPorts,
    fiscalTerminals,
    fiscalProbe,
    fiscalProbeError,
    isLoadingFiscalPorts,
    isProbingFiscal,
    isSavingFiscal,
    isProgrammingMethods,
    isPrintingProgramReport,
    isReprintingLast,
    isReprintingNumber,
    fiscalReprintType,
    fiscalReprintNumber,
    fiscalReprintEnd,
    isSettingFiscalDefault,
    showFiscalAdvanced,
    createFiscalMethods,
    fiscalForm,
    isAgentDriver,
    isGeneratingKey,
    pairingKey,
    localTerminalId,
    agentTerminalMismatch,
    fiscalProbeOk,
    fiscalDriverLabel,
    fiscalDriverKeyLabel,
    fiscalModeLabel,
    fiscalTerminalPort,
    fiscalMethodsFromTerminal,
    fiscalTerminalForForm,
    fillFiscalForm,
    loadFiscalPorts,
    loadFiscalTerminals,
    loadFiscalSetup,
    probeFiscal,
    probeFiscalAgent,
    saveFiscalTerminal,
    generatePairingKey,
    copyPairingKey,
    fiscalMethodsPayload,
    programFiscalMethods,
    printFiscalProgramReport,
    reprintFiscal,
    reprintFiscalLast,
    reprintFiscalNumber,
    makeFiscalDefault,
    restoreMockTerminal,
  };
}
