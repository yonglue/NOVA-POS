# Resumen IVA 演示数据（2026-10 / 2026-11）

这批文件来自**独立演示库**，不是正式账套数据，也不会写入正式库。用于展示新报表的字段、合计和导出格式。

## 演示口径

- 销售：2026-10 底税 300、IVA 48；2026-11 底税 500、IVA 80。
- 采购：2026-10 底税 200、IVA 32；2026-11 底税 400、IVA 64。
- 采购 IVA 在本账套不可抵扣，因此 `Resumen IVA` 只并列展示，不冲减销售 IVA。
- Bs 按每张单据成交时的 BCV 汇率折算后汇总，未按当前汇率重算。
- 供应商 `PROVEEDOR DEMO TOS (TEST)`，RIF `J-40123456-7`。

## 文件

- `resumen-iva.xlsx / csv / pdf`：月度 IVA 汇总，含 10 月、11 月和合计行。
- `libro-compras.xlsx / csv / pdf`：采购台账明细，含供应商 RIF、底税、IVA 和 USD/Bs。
- `libro-ventas.xlsx / csv / pdf`：销售台账明细，含发票与 IVA。
- `resumen-iva.png`：`Resumen IVA` 页面截图。

正式录单时，用真实供应商 RIF、发票号和底税/IVA 替换演示值即可。
