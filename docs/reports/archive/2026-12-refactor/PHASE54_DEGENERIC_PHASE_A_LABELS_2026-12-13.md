# 阶段报告：通用化 A 阶段（用户可见文案）

核对时间：2026-12-13

## 目标与边界

全面通用化的**第一步：只改用户看得见的文案**，不动数据库列、API 字段、CSV 模板与测试夹具。

## 本步改动

前端词条表 `phrasebook.js`：9 条 旧编码 相关词条的 **zh/en/es 三语值**改为通用说法
（key 保持不变，调用点零改动，避免大范围改模板）：

| 场景 | 改前 | 改后 |
|---|---|---|
| 标签条码选项 | 旧编码 条码 / 旧编码 barcode / Código en barras (旧编码) | 条码 / Barcode / Código de barras |
| 批量盘点提示 | 扫描 旧编码 编码 | 扫描编码 |
| 盘点搜索提示 | Escanee o busque por 旧编码 | Escanee o busque por código |
| 标签名单说明 | con 旧编码 y cantidad / 旧编码 重复时 | con códigos y cantidad / 编码重复时 |
| 重复提示 | 旧编码 repetido / 旧编码 重复 | Código repetido / 编码重复 |
| 导入说明 | 按 旧编码/品牌更新 | 按编码/品牌更新 |
| POS 空态提示 | 扫描 旧编码 编码 · F2… | 扫描编码 · F2… |

模板字面量：`PartsView` 商品表头 `旧编码` → `Código`。

后端：错误码（`PRODUCT_CODE_BRAND_EXISTS` 等）与占位符 `{legacy_code}` 保留——它们是 API 契约，
用户可见文案本来已是「código/编码/Code」，无需改。

## 范围外（后续阶段）

- `Product.legacy_code` 数据库列与唯一索引 → C 阶段
- API 字段 `legacy_code` 与 `/api/parts` 路径 → B 阶段
- 660 处测试夹具、35 处迁移、47 处 seed、65 份文档 → C/D 阶段
- `precio_mayor2_legacy`、`auto_parts` 插件码 → 评估为历史兼容，暂不动

## 验证

- 前端构建：通过
- Vitest：15 文件 / 43 passed
- 词条表校验：含 旧编码 的 key 均已存在 `es` 覆盖（0 条缺失）
- 主 Playwright：**121 passed**（4.1m）
