# 阶段报告：POS 下单算钱下沉与路由拆分

核对时间：2026-12-12

## 做了什么（方案 B）

不是整段搬家，而是先把 `create_pos_order` 里**算钱**的部分拆成纯函数，再把路由搬走：

1. 新增 `app/services/pos_order_calculation.py`：`compute_order_totals()` 接收已解析的
   货值、汇率、客户与支付拆分，返回 `OrderTotals`（含 IGTF、总额、实收、找零、
   欠款、归一化拆分、付款状态、账期）。
2. 路由块由 **168 行内联计算** 变成一次调用 + 变量解包。
3. 下单端点迁到 `app/routers/pos_orders.py`（439 行），主路由只做装配。

`app/routers/pos.py`：**2262 → 1721 行**。

## 口径逐条保留

- IGTF 只对外币现金计征，税基是扣零后的净现金；客户端声明值只做一致性校验。
- 现金通道一致性门禁：声明现金但拆分里没有对应现金 → 400 `IGTF_CASH_CHANNEL_MISMATCH`。
- 税控正单必须全额收清（`FISCAL_CREDIT_NOT_ALLOWED`），且该检查排在 Detal 之前。
- Detal 不允许挂账；Mayor 挂账必须有账期（单据级优先、否则客户档案）。
- 挂账额度预校验按 `客户当前欠款 + 本单欠款` 比较额度。
- 分币残差（≤0.009）并入最大现金渠道，不落成永久欠款。
- 旧版 Fiado 请求按零实收处理。

## 新增单测（9 条）

`tests/test_pos_order_calculation.py` 直接覆盖纯函数边界：
全额现金、Detal 欠款拒绝、Mayor 挂账、缺账期、超额度、旧 Fiado、
税控挂账错误码优先、现金通道不匹配、IGTF 服务端重算。

这些用例**不需要**启动 FastAPI 或数据库，跑完 0.02s。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- POS + 新增单测 + 权限矩阵：392 passed。
- 全量后端：**1413 passed，11 skipped，0 failed**（新增 9 条）。
- 主 Playwright：**121 passed**（4.0m，含 pos-detal / pos-shortcuts 全流程）。
- 镜像注册路由 124 条，不变。
