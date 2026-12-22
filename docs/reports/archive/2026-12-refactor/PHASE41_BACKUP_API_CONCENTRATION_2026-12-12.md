# 阶段报告：备份页接口集中（api/ 模块）

核对时间：2026-12-12

## 背景

审计候选「备份页接口集中」：`BackupView.vue`（2470 行）同时承担店铺配置、税控终端、
备份恢复、汇率、清理与商品导入，**28 处 `apiFetch` 直接写在组件里**，路径散落各处。

## 本步范围

新增三个纯传输模块，组件不再拼路径：

| 模块 | 覆盖 |
|---|---|
| `frontend/src/api/backup.js` | status / list / trigger / restoreStatus / uploadRestore / restore |
| `frontend/src/api/fiscalTerminals.js` | 串口、终端列表与保存、probe、agent test、配对密钥、支付方式编程、重打、设默认 |
| `frontend/src/api/system.js` | 版本、局域网信息、改密、清理、BCV 自动/历史；设置读写与 Logo 上传删除 |

设计取舍：

- 模块**返回原始 Response**，不吞错误——原组件有的是“轮询失败重试”，有的是“弹 toast”，
  业务决策留在组件，模块只负责路径与请求形状；
- 组件里只剩商品导入的 XHR（需要上传进度，走 `apiUrl`，不适合 `fetch`）。

顺带修掉一个潜在问题：恢复备份的文件名现在做 `encodeURIComponent`，含空格或 `#` 的文件名
原来会把路径截断。

## 新增单测（11 条）

`src/api/*.test.js`：端点路径、HTTP 方法、请求体序列化、multipart 形状、文件名编码。

## 验证

- Vitest：14 文件 **38 passed**（原 27 + 新增 11）。
- 前端生产构建：通过。
- Sistema E2E：**4 passed**（含“保存后报价与锁汇立即生效”“版本页展示”）。
- Smoke：**18 passed**。
