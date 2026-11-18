# HANDBOOK — 改代码前必读

最后核对：2026-11-17

## 数据一致性（PG/SQLite 通用）

多步写只能一次 commit，需要主键用 flush()：

    session.add(order); session.flush()
    for it in items: session.add(OrderItem(order_id=order.id, ...))
    session.commit()

数值变动必须 SQL 级原子，不能先读后写：

    changed = session.execute(
        update(Product).where(Product.oem == oem, Product.stock >= qty)
        .values(stock=Product.stock - qty))
    if changed.rowcount == 0:
        session.rollback(); raise HTTPException(400, "库存不足")

下限钳制（跨方言，勿用 func.max，PG 会报错）：

    session.execute(update(Client).where(...).values(
        debt=case((Client.debt - amount < 0, 0), else_=Client.debt - amount)))

状态流转用条件原子 UPDATE：

    claimed = session.execute(update(Order)
        .where(Order.id == oid, Order.status != "REFUNDED")
        .values(status="REFUNDED"))
    if claimed.rowcount == 0: raise HTTPException(400, "已退货")

log_action() 内部 commit：禁止放多步中间，正确位置是数据写完之后。

## 踩坑总表（22 条）

### A. 通用 12 条（改任何文件都适用）
1. 批量插入补末尾逗号 + node --check
2. 锚点必须唯一
3. v-if/v-else 成对替换
4. 行号定位 > 字符串匹配
5. Python 批量改：全部 replace 成功后再 write_text
6. E2E 绿 + build 过 ≠ 界面无瑕疵
7. log_action 禁止多步中间
8. 库存/欠款/状态必须原子 UPDATE
9. CI 长期红是最贵的债
10. 拆组件先验独立性
11. 改错误提示先修出口
12. 契约改动三步：收敛→并存→删旧

### B. 2026-11-12（3 条）
1. **跨方言 SQL 兼容**：不要用 `func.max(0, x)` 或 `func.greatest(a, b)`。PG 里 `max` 是聚合函数会报错，SQLite 里没有 `greatest`。统一用 SQLAlchemy 的 `case((条件, 值), else_=...)`。
2. **浮点数精度**：前端 JS 算出的价格常带 `10.70156000001` 这类长尾巴，直接传后端会被 Pydantic `condecimal` 422 拦截。前端必须 `Number(val.toFixed(4))` 截断；后端处理金额累加扣减，必须在 SQL 层包一层 `ROUND(..., 2)`。
3. **前端状态覆盖**：如果在 Vue 里用 `watch(() => props.xxx, { immediate: true })` 去监听外部传入的客户 ID 或状态，容易在页面内用户切换选择时，被旧 Props 反向覆盖，导致“选了客户A，结账算到了客户B头上”。POS 这类强交互页面，以当前 Ref 为准。

### C. 2026-11-13（3 条）
1. **i18n 批量替换陷阱**：用正则批量替换 `<th>Text</th>` 或属性时，极易截断单引号（导致 `$tv('Text')` 语法报错）或误伤变量拼接。务必在替换后跑 `npm run build`，遇到 `Error parsing JavaScript expression` 需检查单引号转义。
2. **导入路径层级**：Vue 模板里使用了 `localizeTemplate`，必须在 `<script setup>` 中正确引入，且注意相对路径层级（`../` 或 `../../`）。部分 Vue 组件因缺少 import 导致 `_ctx.localizeTemplate is not a function` 白屏。
3. **配置字典本地化**：表格 `columns` 配置或 `tExt` 字典里的字符串，必须用 `localize("Text")` 包裹，否则切换语言时只有模板变了，表头依然是西班牙语。

### D. 2026-11-14（4 条）
1. **E2E 测试定位器不要依赖样式类名**：改动 UI 样式（如把按钮从蓝色 `bg-accent` 改成绿色 `bg-emerald-50`）会导致 E2E 测试直接崩溃。所有交互元素必须添加专属的 `data-testid`（例如 `data-testid="part-edit-btn"`），Playwright 脚本只认 ID 不认颜色。
2. **E2E 断言中的大小写与国际化陷阱**：
   - 后端返回的枚举值必须与前端脚本严格一致，注意 Python 常量通常是全大写（如 `RECEIVED`, `PENDING`）。
   - 前端表格展示时可能会做国际化映射（如后端 `SALIDA` 渲染为西语 `Descargar de inventario`）。断言时请直接匹配页面上肉眼可见的真实文案，或使用正则表达式容错。
3. **Vue 动态列表的 testid**：在 `v-for` 循环渲染的列表行（如 `<tr>`）上，必须动态绑定 `:data-testid="'row-' + item.id"`，否则测试脚本在商品/订单数量多时，无法精准定位到目标行。
4. **组件透传陷阱**：给 Vue 封装组件（如 `BaseSearchInput`）添加 `data-testid` 时，属性会透传到组件根节点。如果根节点是 `<div>` 而内部有 `<input>`，Playwright 必须使用 `[data-testid="xxx"] input` 才能输入文字；如果根节点直接是 `<input>`，则直接用 `[data-testid="xxx"]` 即可。

## 绝对保护点（禁止 i18n）
1. InventoryAuditView '库存盘点调整'（DB 过滤词）
2. InventoryAuditView 文件名前缀
3. PosView '信用额度'/'Límite'（后端匹配）
4. GastosView 类别枚举 key
5. AuditLogsView actionLabelMap
6. App.vue 语言选项 中文

## 前端规范
- 只用 Token：bg-surface / text-primary / border-line / bg-accent
- 禁止 bg-white / dark:*
- 图标显式 import lucide
- 金额 Decimal；PDF 用 Noto Sans（`assets/fonts/NotoSans-*.ttf`）

## E2E 陷阱
- FastAPI 0.143：路由断言用 app.openapi()["paths"]
- Playwright serviceWorkers: 'block'
- 端口错位会让全部用例 ECONNREFUSED

## 迁移原则
1. 不改历史迁移 revision
2. 只在 head 后追加
3. alembic check 必须干净
4. 方言兼容用 sa.inspect 先探针
