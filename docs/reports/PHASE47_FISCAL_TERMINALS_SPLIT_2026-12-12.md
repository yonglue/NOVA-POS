# 阶段报告：税控终端与代理拆出子路由（fiscal 1/2）

核对时间：2026-12-12

## 范围

`app/routers/fiscal.py`：**1842 → 1115 行**。
新增 `app/routers/fiscal_terminals.py`（约 760 行）：终端、绑定、代理与串口探测。

迁出 15 个端点（URL 与权限不变）：

- 终端：`GET /api/fiscal/terminals`、`POST /api/fiscal/terminals`、
  `{id}/default`、`{id}/probe`、`terminals/probe`、`serial-ports`、`my-terminal`
- 绑定：`GET/POST /api/fiscal/bindings`、`DELETE /api/fiscal/bindings/{id}`
- 代理：`agents/register`、`agents`、`agents/pairing-key`、`agents/test`、
  `agents/{id}/probe`、`agents/{id}`

对应 payload 模型（Probe/Terminal/Agent*/Binding）一并迁出；`_agent_status`、
`_serialize_agent` 留在新模块内。

## 过程中踩的坑（值得记住）

按行号切代码时**把 `@router.get("/api/fiscal/terminals")` 的装饰器切断了**：函数搬走了，
装饰器留在原文件里，套到了下一个 POST 处理器上。结果 GET `/api/fiscal/terminals`
返回 422（要求 body），但**路径集合比对仍然通过**——因为孤立的装饰器照样注册了这个路径。

教训：仅比对“路径是否存在”不够，还要比对**方法与签名**。这次是靠 `test_fiscal_agent`
的 `["items"]` 断言抓到的。修复：删除孤立装饰器、给新模块补上正确的装饰器。

## 测试补丁目标修正

`tests/test_audit_fix_412.py` 的探测用例打的是 `app.routers.fiscal.build_driver`，
探测已随终端搬到 `fiscal_terminals`，补丁失效（真实去开串口 → 502）。
已改为 `app.routers.fiscal_terminals.build_driver`。

## 验证

- fiscal 相关用例：87 passed（agent/pp9/binding/audit412）。
- 全量后端：**1444 passed，11 skipped，0 failed**（3:19）。
- PostgreSQL 真实库：**1452 passed，3 skipped**（2:37）。
- fiscal 路径集合：26 条，迁移前后逐条一致。
