// @ts-check
// PDF 单据（订单 / 报价单 / 采购单）出纸纸张偏好：a4（默认）/ a5 / letter。
// 存在 localStorage，打印请求通过 ?paper= 传给后端；后端按同一纸张解析模板。
const KEY = "novapos_pdf_paper";
const VALID = ["a4", "a5", "letter"];

export function getPdfPaper() {
  try {
    const value = localStorage.getItem(KEY);
    return VALID.includes(value) ? value : "a4";
  } catch {
    return "a4";
  }
}

export function setPdfPaper(value) {
  const paper = VALID.includes(value) ? value : "a4";
  try {
    localStorage.setItem(KEY, paper);
  } catch {
    /* 隐私模式等忽略 */
  }
  return paper;
}

/** 拼到已有 query 后面：a4 不下发参数，只有非默认纸张才追加 &paper= */
export function pdfPaperQuery() {
  const paper = getPdfPaper();
  return paper && paper !== "a4" ? `&paper=${paper}` : "";
}
