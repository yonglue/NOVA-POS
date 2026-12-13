# HANDBOOK — 改代码前必读

最后核对：2026-12-10

## 数据一致性（PG/SQLite 通用）

多步写只能一次 commit，需要主键用 `flush()`：

```python
session.add(order)
session.flush()
for it in items:
    session.add(OrderItem(order_id=order.id, ...))
session.commit()
```

数值变动必须 SQL 级原子，不能先读后写：

```python
changed = session.execute(
    update(Product)
    .where(Product.oem == oem, Product.stock >= qty)
    .values(stock=Product.stock - qty)
)
if changed.rowcount == 0:
    session.rollback()
    raise HTTPException(400, "库存不足")
```

下限钳制（跨方言，勿用 `func.max`，PG 会报错）：

```python
session.execute(
    update(Client)
    .where(...)
    .values(debt=case((Client.debt - amount < 0, 0), else_=Client.debt - amount))
)
```

状态流转用条件原子 UPDATE：

```python
claimed = session.execute(
    update(Order)
    .where(Order.id == oid, Order.status != "REFUNDED")
    .values(status="REFUNDED")
)
if claimed.rowcount == 0:
    raise HTTPException(400, "已退货")
```

`log_action()` 已改为**加入当前事务并 `flush()`**，不自行 commit、不吞异常：调用位置必须是业务写入之后、`commit` 之前，让审计和业务同生共死。审计写不进去就整体回滚。

## 2026-11-21 新增红线

### 1. 日期弹层不能把父弹窗带走

`BaseDateRange.vue` 的日期面板 Teleport 到 body，Reka UI 会把它当成父 `DialogContent` 的外部区域。面板必须带 `data-erp-floating-layer`，`DialogShell.handleInteractOutside` 必须对来自该标记的点击/焦点 `preventDefault()`。

- 点击日期面板里的 `X` → 只关闭日期面板，父弹窗保留
- 点击外部空白 → 日期关闭；是否关闭父弹窗由父弹窗自己的遮罩规则决定
- `Esc` → window capture 关闭日期，并阻止同一次 Esc 继续关闭父弹窗
- 外层 `pointer-events-none` + 面板 `pointer-events-auto` 是“点退出按钮时既能关日期又能执行按钮”的前提

改动后至少用真实 `BaseModal + BaseDateRange` 跑一次：日期 `X`、Esc、外部点击三条路径。

### 2. 可见文案 ≠ 内部枚举

- 侧边栏 / 首页入口保持 `Facturación`
- POS 页面标题、退出按钮用 `Detal` / `Salir de Detal`
- POS 批发按钮用 `Mayor`
- 客户类型 UI 只提供 `Regular`（显示 `Normal`）/ `Mayorista`；内部值 `Regular / Mayorista` 不要改，`Especial/Taller` 仅历史兼容；**不要**把 `Mayorista` 改成 `Mayor`
- `taller_price`、`oem` 是历史字段名，不改

只改用户可见文案时，先确认它是否被后端匹配、权限码、路由或客户数据依赖。

### 3. `seed` 的 profile 名字会骗人

`standard` 现在是 `demo` 的别名：约 4,500 销售 / 150 采购 / 600 SKU / 80 客户；`huge` 是 30,000 销售 / 600 采购 / 1,200 SKU / 200 客户；`small` 是 120 / 30 / 60 / 60。旧文档里的“45 万销售 / 6 万客户”规模已废弃，不要按那个估时间。做 UI/接口 smoke 直接覆盖显式参数：

```bash
.venv/bin/python -m scripts.db_data seed \
  --profile standard \
  --orders 120 \
  --purchase-orders 30 \
  --products-per-category 5 \
  --clients 60 \
  --yes
```

`seed` 会清理未与税控记录外键连通的业务行；若存在关联业务行则拒绝执行。配置/身份表和税控记录保留，避免重复跑 `clear`；范围见 `DATA_TOOLS.md`。

## 2026-12-04 新增红线

### 1. 班次汇总只认 `shift_id`，时间窗只兜底历史

`compute_period_summary` / `build_scope_summary` 在班次视图下：销售、退款、回款、开支、工资付款一律按 `shift_id` 归属；时间窗只用于 `shift_id IS NULL` 的老数据（回款还要叠加 `operator` 匹配）。不要为了“看起来更简单”改回纯时间窗——关账时间只存到秒，同秒成交的单会被 `created_at < end` 直接漏掉，差额恰好等于那张票。

### 2. 关账必须先占坑再算账

`close_shift` / `close_cash_shift` 先 CAS 把班次改成 `CLOSING` 并 commit，再汇总；失败走 `_abort_closing` 退回 `OPEN`。任何“先算完再改状态”的写法都会让临界区里的成交单两边不着：既没进这次汇总，也不再属于可售钱箱。卡死回收看 `CLOSING_STALE_SECONDS`（120 秒）。

### 3. 浏览器打印后必须把焦点还给页面

打印降级走隐藏 iframe，`contentWindow.focus()` 会抢走 `activeElement`；`printHtml` 结束后（含 `print()` 抛错）必须调用 `restorePageFocus`。删掉它，收银台所有 F 键都会打进 iframe，页面收不到，只有鼠标点一下才恢复——本地装了打印代理测不出来，CI 才红。

## 2026-12-04 增补红线（税务 / 汇率 / Biopago）

### 1. 税务单必须有建档客户

`FISCAL_INVOICE` 不允许 `consumidor_final` 散客；POS 与开票接口都校验 `client_id`。新增入口不要只靠前端隐藏按钮，服务端必须再挡一次。`consumidor_final` 仅为旧客户端兼容字段，不生效。

### 2. BCV 当天只锁一次

`daily_exchange_rate` 一天一行；当日首次取到官方值即锁定。`Obtener Online` / 自动刷新只更新参考值，不覆盖锁定值；手工保存才覆盖当日行并记操作人。`get_effective_rate()` 需要读写锁定行时必须传 `session`，后台无 session 调用只走进程内缓存。

### 3. Biopago 是 Bs 渠道

所有电子支付（Card POS、Biopago、Pago Móvil、Transfer、Zelle、USDT）的参考号统一选填，不阻塞结账；填写时必须原样落库。
`payment_splits.biopago` 进入班次 `system_biopago / actual_biopago`、Cierre Z 和报表的 Bs 汇总；不计 IGTF；税控开票归入 `card` 桶。新增渠道时要同步：`shift_summary`、`pos_checkout`、`shifts`、`pos.py` 关账/交接、`doc_pdf`、`report_analysis`、前端 `CHANNEL_DEFS` 与 E2E 的关账实盘填写。

### 4. Clientes 不再有二级页

`activeTab=receivables` 只做兼容重定向到 `Clientes → Cobros`；不要在 App.vue 重新挂独立 `ReceivablesView`。

## 2026-12-11 增补红线（拆路由 / 镜像）

### 1. 拆子路由必须三处同时对齐

FastAPI 0.143 起 `include_router()` 只在父 router 的 `routes` 里放一个
`_IncludedRouter` 占位，不再把子路由扁平化。把接口搬进子路由后，凡是靠
`router.routes` 遍历的地方都会静默漏掉它：

- 权限矩阵 `tests/test_permission_endpoint_matrix.py`（已递归下钻，并加了 OpenAPI 覆盖守卫）
- 云端只读镜像 `app/mirror.py`（漏掉就是整个模块在镜像端 404）
- 以后新增的任何路由审计脚本

拆完至少跑 `pytest tests/test_permission_endpoint_matrix.py tests/test_cloud_mirror.py`，
并确认只读守卫路由仍是 114 条。0.143 之前写的遍历代码不要直接复用。

### 2. 没有 argparse 的脚本不能用 --help 探测

`python -m scripts.xxx --help` 在无 argparse 的脚本上不会打印帮助，而是**直接执行**。
2026-12-12 用这种方式验证 `seed_demo_extras` 时，脚本在开发库上跑到了 `cash_daily_settlements`
唯一约束才失败。验证脚本前先看文件末尾有没有 `if __name__ == "__main__"` 和 argparse。

### 3. 按行号切路由时，先确认切点吃进了装饰器

用行号区间搬函数很容易把 `@router.get(...)` 留在原文件——它不会报错，
而是套到下一个处理器上。结果路径还在、签名却错了（例如 GET 变成要求 body 的 422），
而“路径集合比对”完全看不出来。搬完至少跑：该模块的 HTTP 用例、OpenAPI 断言、
以及一次真实 GET/POST 冒烟。2026-12-12 拆 fiscal 时就踩过这一条。

### 3. 子路由不回导主路由

主路由可以反向导入子路由里的处理器/序列化函数（会计、工资都是这个方向），
子路由**不得** `from app.routers.payroll import ...` 之类的回导——那是循环导入。
需要两边共用的纯函数放 `app/services/*_format.py`，别复制第二份。

## 踩坑总表（27 条）

### A. 通用 12 条

1. 批量插入补末尾逗号 + `node --check`
2. 锚点必须唯一
3. `v-if/v-else` 成对替换
4. 行号定位 > 字符串匹配
5. Python 批量改：全部 replace 成功后再 `write_text`
6. E2E 绿 + build 过 ≠ 界面无瑕疵
7. `log_action` 放在业务写之后、commit 之前（同事务，不自行提交）
8. 库存/欠款/状态必须原子 UPDATE
9. CI 长期红是最贵的债
10. 拆组件先验独立性
11. 改错误提示先修出口
12. 契约改动三步：收敛 → 并存 → 删旧

### B. 2026-11-12（3 条）

1. **跨方言 SQL 兼容**：不要用 `func.max(0, x)` / `func.greatest(a, b)`；统一 `case((条件, 值), else_=...)`。
2. **浮点数精度**：前端 `Number(val.toFixed(4))`；后端金额累加/扣减 SQL 包 `ROUND(..., 2)`。
3. **前端状态覆盖**：POS 不用 `watch(props, { immediate: true })` 反向覆盖当前选择的客户；以当前 Ref 为准。

### C. 2026-11-13（3 条）

1. **i18n 批量替换陷阱**：正则替换容易截断单引号或误伤拼接；替换后必须 `npm run build`。
2. **导入路径层级**：模板用了 `localizeTemplate` 必须正确 import；否则白屏 `_ctx.localizeTemplate is not a function`。
3. **配置字典本地化**：表格 `columns` / `tExt` 字符串必须 `localize("Text")` 包裹。

### D. 2026-11-14（4 条）

1. **E2E 定位器不要依赖样式类名**：交互元素加专属 `data-testid`。
2. **E2E 断言大小写/i18n**：枚举值注意 `RECEIVED` / `PENDING`；前端可能显示西语，断言用可见文案或正则。
3. **Vue 动态列表 testid**：`v-for` 行用 `:data-testid="'row-' + item.id"`。
4. **组件透传陷阱**：`BaseSearchInput` 的 testid 落在根节点，内部 input 要用 `[data-testid="xxx"] input`。

### E. 2026-11-21（3 条）

1. **Teleport 弹层与 Reka UI**：Teleport 到 body 的自定义弹层不是 Reka 的 DismissableLayer 分支，父 Dialog 会把它当外部点击；要加 `data-erp-floating-layer` 并在 `DialogShell` 里忽略。
2. **改 POS 文案先分清入口和内部值**：入口 `Facturación`、页面 `Detal`、批发按钮 `Mayor` 是显示层；`Mayorista` 是客户类型/定价枚举。只改显示层。
3. **日期弹层关闭顺序**：`pointerdown` capture 关闭日期，`keydown` capture 关闭 Esc，并 `preventDefault + stopPropagation`；否则同一次 Esc 会继续关父弹窗。

### F. 2026-12-11（2 条）

1. **拆完路由，monkeypatch 目标要跟着走**：测试里 `monkeypatch.setattr("app.routers.payroll.xxx", ...)`
   打的是“导入该函数的模块”，不是函数原本所在的 service。函数搬到子路由后补丁静默失效，
   用例会从“预期失败”变成“意外成功”。拆完先 `grep 旧模块路径` 一遍测试。
2. **子路由 = 遍历盲区**：`include_router()` 在父 router 里只留 `_IncludedRouter` 占位。
   任何 `for route in router.routes` 都拿不到子路由的 APIRoute；要么递归
   `route.original_router`，要么别用这个遍历。拆完路由记得跑权限矩阵 + 镜像测试。

## 绝对保护点（禁止 i18n）

1. `InventoryAuditView` “库存盘点调整”（DB 过滤词）
2. `InventoryAuditView` 文件名前缀
3. `PosView` “信用额度” / “Límite”（后端匹配）
4. `GastosView` 类别枚举 key
5. `AuditLogsView` `actionLabelMap`
6. `App.vue` 语言选项“中文”

## 前端规范

- 只用 Token：`bg-surface` / `text-primary` / `border-line` / `bg-accent`
- 禁止 `bg-white` / `dark:*`（状态色半透明叠加例外）
- 图标显式 import lucide
- 金额走 `utils/money.js`；日期走 `utils/date.js`
- 新文案进 `locales/phrasebook.js`，否则 zh/en 漏西语
- 详细规范见 `FRONTEND_GUIDELINES.md`

## E2E 陷阱

- FastAPI 路由断言用 `app.openapi()["paths"]`
- Playwright `serviceWorkers: 'block'`
- 本地跑 E2E 时打印代理（8899）是开着的，碰不到浏览器打印降级；要测这条路径用 `page.routeWebSocket('ws://127.0.0.1:8899', ws => ws.close())`，否则本地全绿、CI 才红
- 端口错位会让全部用例 `ECONNREFUSED`

## 迁移原则

1. 不改历史迁移 revision
2. 只在 head 后追加
3. `alembic check` 必须干净
4. 方言兼容用 `sa.inspect` 先探针
5. 当前 HEAD `e1d2c3b4a596`（107 个迁移）；改迁移后同步 `ARCHITECTURE.md` / `README.md`
