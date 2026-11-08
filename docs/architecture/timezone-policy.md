# 时区策略（Timezone Policy）

> 本文档定义所有日期/时间字段的时区口径。先读这个再动日期相关代码。

## 一、三种口径

### 口径 A：委内瑞拉业务时间（VE naive）
- 定义：UTC-4 本地时间，存成不带时区的 datetime 或 YYYY-MM-DD 字符串
- 生成：`datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)`
- 用途：所有面向用户的日期展示、按日聚合、逾期计算
- 字段：Order.created_at、Order.due_date、Expense.expense_date、CashRegisterSession.closed_at、StaffUser.created_at、AuditLog.created_at

### 口径 B：UTC 时间（UTC naive）
- 生成：`datetime.now(timezone.utc).replace(tzinfo=None)`
- 用途：库存流水、审计追踪等需要绝对时序的场景
- 字段：InventoryTransaction.timestamp、PurchaseOrder.created_at、Supplier.updated_at

### 口径 C：本地（禁止使用）
- `datetime.now()` 不带参数 = 取决于服务器部署时区
- 状态：代码中已清除。CI 和生产会得到不同结果，是最隐蔽的 bug 源

## 二、决策树

- 用户看到"哪一天"（列表、报表、逾期）→ 口径 A（VE）
- 严格时间顺序（流水排序、审计先后）→ 口径 B（UTC）
- 纯技术用途（临时文件名、缓存 key）→ 口径 B（UTC）
- 用户手动指定（如 expense_date）→ 存原始值，不加工

## 三、跨口径查询规则

不同口径的字段不能直接比较。必须比较时显式转换：

```python
# 错：拿"今天"（A）直接和 created_at（B，UTC）比
today_start = datetime.now().replace(hour=0, ...)

# 对：先确认 created_at 是哪种口径
today_start = datetime.now(_VENEZUELA_TZ).replace(hour=0, ..., tzinfo=None)
// 错
new Date().toISOString().split('T')[0]

// 对
new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' })

## 五、Pydantic 模型的坑

payload 模型的 default_factory 会覆盖实体模型的 default_factory。
新增日期字段时 payload 和 entity 两处都要改，只改一处无效。

## 六、真实案例（2026-11-07）

1. 历史记录查不到刚下的单：前端用浏览器本地时区算今天，CI 是 UTC 算成明天
2. 财务报表当天漏算开支：ExpenseCreatePayload.expense_date 用 UTC，覆盖了模型里已改的 VE
3. CI 测试通过但生产错：测试用 UTC 造数据，和修复前代码碰巧对齐，但与生产不符

## 六点五、双日期字段的语义（重要）

有些业务对象同时需要「什么时候发生」和「什么时候录入」，两者不是 bug，是两件事。典型：`Expense`。

| 字段 | 口径 | 语义 | 谁用 |
|---|---|---|---|
| `expense_date` | VE（YYYY-MM-DD） | 这笔钱**归属**哪个业务日（用户可手动指定） | 财务报表按业务日聚合；列表排序 |
| `created_at` | UTC（naive） | 记录**录入系统**的时间 | 日结按实际现金流归属；审计 |

**为什么不能合并**：

- 员工今天补录上月的发票：`expense_date = 上月`、`created_at = 今天`
- 月度报表：应该归到**上月**
- 日结：应该出现在**今天**（今天的钱真出去了）

**规则**：如果新增的模型有两种时间语义，用两个字段 + 两个口径，**不要试图用一个字段表达两件事**。查询时明确自己需要哪个视角。

---

## 七、新增日期字段 checklist

- 属于口径 A（业务）还是 B（技术）
- default_factory 用了正确时区
- payload 模型也用了同一时区
- 前端格式化指定了时区
- 报表/筛选查询和字段同口径
- 有测试覆盖时区行为

## 八、相关文件

- app/models.py — _VENEZUELA_TZ 定义
- app/routers/reports.py — 今天的构造
- app/routers/expenses.py — payload 时区案例
- frontend/src/components/pos/PosHistoryModal.vue — 前端时区案例
