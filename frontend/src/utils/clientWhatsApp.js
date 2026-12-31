// @ts-check
// 客户欠款提醒 WhatsApp 共用逻辑：PC 客户详情与移动端客户详情/催收共用同一份文案与号码归一。

import { formatMoney } from "./money";

export function normalizeWhatsAppPhone(phone) {
  const digits = String(phone || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.startsWith("58") ? digits : `58${digits.replace(/^0/, "")}`;
}

/**
 * @param {{ name?: string, store_name?: string, debt?: number|string }} client
 * @param {{ lang?: string, overdueDays?: number, dueDateLabel?: string }} [options]
 */
export function buildClientDebtReminderMessage(client, options = {}) {
  const { lang = "es", overdueDays = 0, dueDateLabel = "" } = options;
  const legalName = String(client?.name || client?.store_name || "").trim();
  const storeName = String(client?.store_name || client?.name || "").trim();
  const debtValue = Number(client?.debt ?? 0);
  const debtText = formatMoney(Number.isFinite(debtValue) ? debtValue : 0);
  const days = Number(overdueDays) > 0 ? Math.round(Number(overdueDays)) : 0;
  const due = String(dueDateLabel || "").trim();

  if (lang === "zh") {
    const dueLine = days
      ? `您的欠款已逾期 ${days} 天。`
      : due
        ? `您的下次到期日是 ${due}。`
        : "";
    const lines = [
      `尊敬的 ${legalName}：`,
      "",
      "我们是 NOVA POS，特此提醒您当前的账户情况。",
      "",
      `客户：${storeName}`,
      `未结余额：${debtText}`,
    ];
    if (dueLine) lines.push("", dueLine);
    lines.push("", "如已付款请忽略此消息。", "", "感谢您的惠顾！");
    return lines.join("\n");
  }

  if (lang === "en") {
    const dueLine = days
      ? `Your balance is ${days} days overdue.`
      : due
        ? `Your next due date is ${due}.`
        : "";
    const lines = [
      `Dear ${legalName},`,
      "",
      "This is NOVA POS reminding you of your current account status.",
      "",
      `Client: ${storeName}`,
      `Outstanding Balance: ${debtText}`,
    ];
    if (dueLine) lines.push("", dueLine);
    lines.push("", "If you have already paid, please ignore this message.", "", "Thank you for your preference!");
    return lines.join("\n");
  }

  const dueLine = days
    ? `Su saldo lleva ${days} días vencido.`
    : due
      ? `Su próximo vencimiento es el ${due}.`
      : "";
  const lines = [
    `*Estimado(a) ${legalName},*`,
    "",
    "Le saluda *NOVA POS*.",
    "Le escribimos para recordarle su estado de cuenta actual.",
    "",
    `*Cliente:* ${storeName}`,
    `*Saldo Pendiente:* ${debtText}`,
  ];
  if (dueLine) lines.push("", dueLine);
  lines.push("", "Si ya realizó el pago, por favor ignore este mensaje.", "", "¡Muchas gracias por su preferencia!");
  return lines.join("\n");
}

export function buildClientWhatsAppUrl(client, options = {}) {
  const phone = normalizeWhatsAppPhone(client?.phone);
  if (!phone) return "";
  const message = buildClientDebtReminderMessage(client, options);
  return `https://wa.me/${phone}?text=${encodeURIComponent(message)}`;
}
