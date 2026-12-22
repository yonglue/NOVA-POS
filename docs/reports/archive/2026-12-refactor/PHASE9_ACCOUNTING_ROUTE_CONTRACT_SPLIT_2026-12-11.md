# 阶段报告：会计路由请求契约拆分

核对时间：2026-12-11

## 完成范围

- 新增 `app/services/accounting_contract.py`
- 移出会计税务路由的 Pydantic 请求模型：
  - TaxProfilePayload
  - TaxBookGeneratePayload
  - TaxBookLockPayload
  - TaxBookReissuePayload
  - WithholdingPayload
  - WithholdingIntegrationPayload
  - ZReportPayload
- 路由继续导入并使用原类型名，调用方契约不变。

## 验证

- 会计、税务账本、代扣、Z报告回归：43 passed。
- 新契约模块和会计路由语法编译通过。

## 未完成

- 未把所有会计端点拆成独立子路由文件。
- 未拆分导入文件和导出端点实现。
