import { t, localize } from "../../composables/useI18n";
// src/utils/pos/receipt.js
import { localeDateTime } from "../date";

export function generateReceiptHtml(data) {
  const fmt = (v) => (Number(v) || 0).toFixed(2);

  // 动态读取公司信息（如果没传，使用默认兜底）
  const companyName = data.company_name || "TOS ERP";
  const companyRif = data.rif || "J-00000000-0";
  const companyAddress = data.address || "Valera, Trujillo - Venezuela";
  const companyPhone = data.phone || "+58 271-0000000";

  // 渲染商品明细
  const itemsHtml = (data.items || [])
    .map(
      (item) => `
    <tr style="border-bottom: 1px solid #eee;">
      <td style="padding: 8px 0; text-align: left;">
        <div style="font-weight: bold; color: #000;">${item.name || item.oem || t("common_ext.productFallback")} (${item.quantity} ${item.unit_label || ""})</div>
        ${item.oem ? `<div style="font-size: 10px; color: #666; font-family: monospace;">${item.oem}</div>` : ""}
      </td>
      <td style="padding: 8px 0; text-align: center; color: #333;">${item.quantity} ${item.unit_label || ""}</td>
      <td style="padding: 8px 0; text-align: right; font-weight: bold;">$${fmt(item.price * item.quantity)}</td>
    </tr>
  `
    )
    .join("");

  // 渲染支付方式
  const payHtml = Object.entries(data.payment || {})
    .map(([key, val]) => {
      if (!val) return "";
      const labels = {
        cardPos: "Punto de Venta",
        pagoMovil: "Pago Movil",
        cashBs: "Efectivo Bs",
        cashUsd: "Efectivo USD",
        zelle: "Zelle",
        usdt: "USDT",
        mixto: "Pago Mixto",
        transferBs: "Transferencia Bs",
      };
      const isBs = ["cardPos", "pagoMovil", "cashBs", "transferBs"].includes(key);
      return `<div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
        <span style="color: #666;">${localize(labels[key] || key)}:</span>
        <span style="font-weight: bold;">${isBs ? "Bs." : "$"}${fmt(val)}</span>
      </div>`;
    })
    .join("");

  // 判断是否欠款（移动端传来的订单可能是挂账）
  const total = data.total_usd || 0;
  const paid = data.paid_amount_usd || total; // 默认全付
  const debt = total - paid;

  return `
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="utf-8">
        <style>
          /* 重置与基础字体 */
          * { box-sizing: border-box; margin: 0; padding: 0; }
          body { 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; 
            font-size: 12px; 
            width: 80mm; 
            margin: 0 auto; 
            color: #000; 
            background: #fff;
            padding: 10px;
          }
          
          /* 排版工具类 */
          .text-center { text-align: center; }
          .font-bold { font-weight: bold; }
          .font-black { font-weight: 900; }
          .text-muted { color: #666; }
          .text-rose { color: #e11d48; }
          .text-emerald { color: #059669; }
          
          /* 表格 */
          table { width: 100%; border-collapse: collapse; }
          th { 
            border-bottom: 2px solid #000; 
            padding-bottom: 6px; 
            font-size: 10px; 
            text-transform: uppercase; 
            color: #666;
          }
          
          /* 虚线分割线 */
          .divider { border-top: 1px dashed #ccc; margin: 12px 0; }
          
          /* 打印时移除边距 */
          @media print { 
            body { width: 100%; padding: 0; margin: 0; } 
            @page { margin: 5mm; }
          }
        </style>
      </head>
      <body>
        <!-- 抬头区 -->
        <div class="text-center" style="margin-bottom: 15px;">
          <div class="font-black" style="font-size: 20px; letter-spacing: 1px;">${companyName}</div>
          <div class="text-muted" style="font-size: 10px; margin-top: 4px;">RIF: ${companyRif}</div>
          <div class="text-muted" style="font-size: 10px;">${companyAddress}</div>
          <div class="text-muted" style="font-size: 10px;">Tel: ${companyPhone}</div>
        </div>
        
        <div class="divider"></div>
        
        <!-- 交易信息 -->
        <div style="font-size: 11px; margin-bottom: 8px;">
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("Pedido:")}</span> <span class="font-bold">${data.order_no || "N/A"}</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("Fecha:")}</span> <span>${data.date || localeDateTime(new Date())}</span>
          </div>
          <div style="display: flex; justify-content: space-between;">
            <span class="text-muted">${localize("Cliente:")}</span> <span class="font-bold">${data.client_name || localize("Cliente General")}</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-top: 4px;">
            <span class="text-muted">${localize("Cajero:")}</span> <span>${data.cashier || "Admin"}</span>
          </div>
        </div>
        
        <div class="divider"></div>
        
        <!-- 商品列表 -->
        <table>
          <thead>
            <tr>
              <th style="text-align: left;">${localize("Descripción")}</th>
              <th style="text-align: center;">${localize("Cant")}</th>
              <th style="text-align: right;">${localize("Total")}</th>
            </tr>
          </thead>
          <tbody>
            ${itemsHtml}
          </tbody>
        </table>
        
        <div class="divider"></div>
        
        <!-- 金额汇总 -->
        <div style="font-size: 11px;">
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("Subtotal:")}</span> <span>$${fmt(data.base_usd)}</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("IVA:")}</span> <span>$${fmt(data.tax_usd)}</span>
          </div>
          
          <div class="font-black" style="display: flex; justify-content: space-between; font-size: 16px; margin: 10px 0; padding-top: 8px; border-top: 1px solid #000;">
            <span>${localize("TOTAL USD:")}</span> <span>$${fmt(total)}</span>
          </div>
          
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("Total Bs:")}</span> <span class="font-bold">Bs. ${fmt(data.total_bs)}</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-bottom: 4px;">
            <span class="text-muted">${localize("Tasa BCV:")}</span> <span>${fmt(data.exchange_rate)} Bs/$</span>
          </div>

          <!-- 如果存在欠款（部分付款） -->
          ${
            debt > 0.01
              ? `
            <div style="display: flex; justify-content: space-between; margin-top: 6px; font-weight: bold; color: #059669;">
              <span>${localize("Pagado:")}</span> <span>$${fmt(paid)}</span>
            </div>
            <div style="display: flex; justify-content: space-between; font-weight: bold; color: #e11d48;">
              <span>${localize("Deuda:")}</span> <span>$${fmt(debt)}</span>
            </div>
          `
              : ""
          }
        </div>
        
        <div class="divider"></div>
        
        <!-- 支付方式明细 -->
        <div style="font-size: 11px;">
          <div class="font-bold" style="margin-bottom: 6px;">${localize("Métodos de Pago:")}</div>
          ${payHtml}
          ${
            data.change > 0
              ? `<div style="display: flex; justify-content: space-between; margin-top: 6px; font-weight: bold;">
                  <span>${localize("Vuelto:")}</span> <span>$${fmt(data.change)}</span>
                 </div>`
              : ""
          }
        </div>
        
        <div class="divider"></div>
        
        <!-- 底部致谢 -->
        <div class="text-center" style="margin-top: 20px; margin-bottom: 20px;">
          <div class="font-bold" style="font-size: 12px;">${localize("¡Gracias por su compra!")}</div>
          <div class="text-muted" style="font-size: 10px; margin-top: 4px;">${localize("Generado por TOS ERP")}</div>
        </div>
      </body>
    </html>
  `;
}
