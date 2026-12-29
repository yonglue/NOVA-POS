import { describe, it, expect, vi, beforeEach } from "vitest";

const localizeMock = vi.fn((value) => {
  const map = {
    "Exportó informe de ganancias": "导出了利润报表",
    completo: "完整",
    "Exportó informe de ganancias (mensual)": "导出了利润报表（月度）",
  };
  return map[value] ?? value;
});
const localizeTemplateMock = vi.fn((template, params) => {
  const map = { "Exportó informe de ganancias (mensual)": "导出了利润报表（月度）" };
  const source = map[template] ?? template;
  return String(source).replace(/\{(\w+)\}/g, (_, key) => params[key] ?? "");
});

vi.mock("../composables/useI18n", () => ({
  localize: (...args) => localizeMock(...args),
  localizeTemplate: (...args) => localizeTemplateMock(...args),
}));

const { formatAuditDetail } = await import("./auditDetails");

describe("formatAuditDetail", () => {
  beforeEach(() => {
    localizeMock.mockClear();
    localizeTemplateMock.mockClear();
  });

  it("按模板和参数渲染，并把 _i18n 参数值先本地化", () => {
    const result = formatAuditDetail({
      detail_template: "Recepción {status_label_i18n}: {po_no}",
      detail_params_json: JSON.stringify({
        status_label_i18n: "completo",
        po_no: "PO-001",
      }),
      details: "Recepción completo: PO-001",
    });
    expect(localizeMock).toHaveBeenCalledWith("completo");
    expect(localizeTemplateMock).toHaveBeenCalledWith(
      "Recepción {status_label_i18n}: {po_no}",
      { status_label_i18n: "完整", po_no: "PO-001" },
    );
    expect(result).toBe("Recepción 完整: PO-001");
  });

  it("参数 JSON 非法时按空参数处理", () => {
    formatAuditDetail({
      detail_template: "Exportó informe de ganancias (mensual)",
      detail_params_json: "{bad json",
      details: "",
    });
    expect(localizeTemplateMock).toHaveBeenCalledWith(
      "Exportó informe de ganancias (mensual)",
      {},
    );
  });

  it("旧数据没有模板时回退 details 文本并本地化利润报表文案", () => {
    const result = formatAuditDetail({
      detail_template: null,
      detail_params_json: null,
      details: "Exportó informe de ganancias",
    });
    expect(localizeTemplateMock).not.toHaveBeenCalled();
    expect(result).toBe("导出了利润报表");
  });

  it("空日志返回空字符串", () => {
    expect(formatAuditDetail(null)).toBe("");
    expect(formatAuditDetail({})).toBe("");
  });
});