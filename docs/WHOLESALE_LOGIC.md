# 批发（Mayor）与挂单池逻辑

最后核对：2026-12-13　基线：`feat/unify-record-modals`

本文分两部分：**一、当前代码已实现的口径**（读代码得出的事实）；**二、本轮讨论确定的变更**（2026-12-10 已全部落地，保留为验收口径）。两者不要混读。

---

## 一、当前代码口径（已实现）

### 1. 模式判定

批发唯一的开关是订单字段 `sale_mode`，取值 `"detal"` / `"mayor"`。**不靠客户类型判断**。

### 2. 取价

`app/services/pos_checkout.py:pick_catalog_price`

| 场景 | 取哪一档 |
|---|---|
| `sale_mode=mayor` + 客户档位 / 手选 `price_tier` | 按档位取 `mayorista_price` / `taller_price` / `mayor3_price`；≤0 回退 `price` |
| `sale_mode=mayor` + 无档位（默认 Normal） | `price` |
| `sale_mode=detal` / `fiscal` | 固定 `price`；不看客户类型，也不接受手选档位 |

Mayor 默认 Normal，选客户后前端按客户档位整单重算；Detal / Facturación 永远 Normal。同一客户在 Detal 和 Mayor 下可能拿到不同价格，**这是设计意图**，不是 bug。

### 3. 折扣与改价

- Detal / Facturación 默认 0 折扣；Mayor 默认取客户档案 `discount_percent`。临时覆盖需 `pos:discount` 权限（`resolve_discount_percent`）。
- 手工改价：以服务端目录价为唯一真相，整单一次管理员确认（`assert_manual_price_approval`，需 `price_override_pin`）。
- 折后低于成本：必须有授权岗位或店长/管理员密码（`assert_price_redlines`）。

### 4. 挂账准入（`app/routers/pos.py:344-380`）

| 条件 | 行为 |
|---|---|
| Detal 且有余额 > 0.009 | 400 `POS_DETAL_PAYMENT_REQUIRED`，零售不许欠款 |
| 税控正单（`FISCAL`）且有余额 | 400 `FISCAL_CREDIT_NOT_ALLOWED`，钱没到账不能先开票 |
| Mayor 且有余额 | 必须有客户，且客户有 `payment_terms`，否则 400 `POS_MAYOR_TERMS_REQUIRED` |

### 5. 单号

`app/services/numbering.py:make_order_no`：`mayor` → `MY-XXXX-XXXX`，其余 → `TK-XXXX-XXXX`，两套序列独立。

### 6. IGTF

只在 `document_kind=FISCAL` 时按外币现金部分计 3%，其余一律 `0.00`（`pos.py:287` 附近）。批发内部单不计。

### 7. 统计

`app/services/shift_summary.py:271` 按 `sale_mode=mayor` 单独汇总：

- `wholesale_sales_usd` 批发销售总额
- `wholesale_credit_usd` 批发挂账额

与零售分开计数，不合并。

### 8. 前端

`frontend/src/components/pos/WholesaleOrderView.vue`：独立视图，`mode="mayor"`，价格标签 `Precio al mayor`，支持部分付款与多收找零，余额显示 `Saldo a crédito`，客户无账期时直接拦截，CTA 固定 `Confirmar pedido a crédito`，退出前有未保存二次确认。

---

## 二、本轮确定的变更（2026-12-10 已实现）

> 2026-12-13 复核：税控只在 `Facturación` 出票、结账默认 `NOT_REQUIRED`、挂单按 `sale_mode` 分池均已在代码中确认；下面保留为验收口径。

### 1. 税控机只在 Facturación 出票

- 摘掉 `PosView.vue:2753` 在 `isFiscalCheckout` 时自动调 `/api/fiscal/orders/{id}/invoice` 的整段。
- Detal / Mayor 结账一律不开税控票；`Presupuestos` 下 Detal 结账默认只出 80mm 内部小票，Mayor 结账默认只出 A4 订单/送货单 PDF；历史两边都保留两种补发入口。
- 税控出票入口收敛为：**Facturación**（结款后开票）+ **维护中心**（X 报告、补打）。

### 2. 开票状态不再由 POS 自动产生

- 结账默认 `billing_status = NOT_REQUIRED`，不自动进待开票队列。
- 事后补开：在 Facturación 输入单号拉单、开票，标 `INVOICED_LATER`（常量已存在）。
- `PENDING` 机制保留，但只作为「人工要求开票」的标记，不再默认打标。

### 3. IGTF 在 Detal / Mayor 不计

既然这两条路径不出 fiscal 票，IGTF 恒为 0，不需要「补开时再算一次」，也不保留开关。现存代码本就如此，只需保证结账不再产生 `FISCAL` 单。

> 会计提醒：委内瑞拉 IGTF 按外币现金收款征收，不看是否开票。系统按上述口径不计，是否仍需申报由会计判断。

### 4. 挂单池

**按模式隔离的两个独立池，互不可见。**

| 项 | 规格 |
|---|---|
| 数据 | 复用现有 `HeldOrder` 表，按 `sale_mode` 分池 |
| Detal 池入口 | POS Detal、客户收款页（Cobros）、Facturación |
| Mayor 池入口 | 只有批发界面（`WholesaleOrderView`） |
| 共享范围 | 全店共享，不分终端、不分收银员、不分班次 |
| 取回权限 | 任意当班收银员可取任意人的挂单 |
| 并发控制 | 取回即原子占位（`ACTIVE → TAKEN`），两人同抢只能一人成功 |
| 取回后改单 | 完全可改：增删商品、改数量，价格与库存重新校验 |
| 收款规则 | 必须一次结清，不允许部分收款后继续挂 |
| 作废权限 | 任意当班收银员可作废任意挂单 |
| 作废审计 | **必须**记录操作员、时间、单号、金额、明细行数 |
| 跨班次 | 上一班挂的单，下一班照样可见可取 |
| Facturación 结款 | 需同时具备收银与财政双权限；无开班钱箱时拒绝 |
| 结款产物 | 生成 `TK-` / `MY-` 单、扣库存、进当前班次；Presupuestos 下 Detal 默认出 80mm 内部小票、Mayor 默认出 A4 订单/送货单 PDF，历史都保留两种补发 |

排除项：客户赊账单（批发挂账已进应收账本）不进挂单池。

---

## 三、落地顺序（已完成）

1. 挂单池查询：确认现有查询是否带操作员过滤，去掉，改为按 `sale_mode` 分池。
2. 加状态位与原子占位，堵住双收。
3. 三个 Detal 入口接挂单池；Mayor 侧只接批发视图。
4. 摘掉 POS 自动开票，改默认 `NOT_REQUIRED`。
5. Facturación 增加「从 Detal 挂单池取单结款 + 当场开票」路径。
6. 作废审计写入。

## 四、风险与待确认

- **合规**：销售发生即出票是 SENIAT 要求。全部改为事后手工开，等于每笔延迟开票，遇检查或顾客当场索票有风险。这是业务决策，非技术问题。
- **部分收款**：本文按「必须一次结清」定稿（与 Detal 不许欠款一致）。若要让 Mayor 挂单支持「先收一部分、余额继续挂」，需单独放开。
- **权限口径**：Facturación 双权限方案会让会计岗位上的人无法独立结款，需确认岗位配置能配合。
- **对象范围**：本文只覆盖单店。多门店（各店独立挂单池、独立 RIF）尚未设计。
