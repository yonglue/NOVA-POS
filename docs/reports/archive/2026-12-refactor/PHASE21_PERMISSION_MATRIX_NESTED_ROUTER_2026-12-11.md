# 阶段报告：权限矩阵子路由下钻与镜像路由修复

核对时间：2026-12-11

## 现象

全量后端唯一红灯：`test_role_templates_cover_all_readonly_guarded_routes`
写死期望 114 条只读守卫路由，实际只解析到 110 条。

## 根因（不是常量漂移）

- FastAPI 0.143 起 `include_router()` 不再把子路由扁平化进父 `router.routes`，
  只放一个 `_IncludedRouter` 占位。
- 权限矩阵按 `app.routes → original_router.routes` 两层遍历，遇到占位直接跳过。
- 本轮工资条拆分把 4 条 `payroll:view` GET 路由移进 `payroll_payslips.py`，
  它们于是静默退出矩阵：代码里权限还在，测试却不再覆盖。
- 差集已核实：`payslip`、`payslip80`、`payslip/issues`、`periods/{id}/pdf`。

## 连带发现：镜像端整段掉路由

- `app/mirror.py::include_router` 同样只遍历直接 APIRoute。
- 会计主路由拆成三个子路由后，云端只读镜像会**一条会计接口都不注册**（实测 0 条）。
- 工资条子路由同理，`payslip/issues` 这种允许只读的接口也会消失。

## 修复

- `tests/test_permission_endpoint_matrix.py`：新增 `_iter_router_routes()` 递归下钻，
  处理 `_IncludedRouter` 的 prefix 与 include 级依赖；权限守卫遍历和角色矩阵遍历共用。
- 新增 `test_flattened_route_tree_covers_every_openapi_path`：以 `app.openapi()` 为准，
  任何没被展开的路由直接点名，不再只靠一个数字常量兜底。
- `app/mirror.py`：新增 `_iter_apiroutes()` 递归展开，镜像端恢复子路由的只读接口
  （实测会计 8 条、工资条 1 条）。
- 顺手清理：`payroll.py` 删除拆分后失效的 `PAYSLIP_TEMPLATE_*` 常量与 `FileResponse` 导入；
  `payroll_payslips.py` 补回 `actor: Actor` 注解。

## 验证

- 权限矩阵：292 passed（原 291，新增一条 OpenAPI 覆盖守卫）。
- 全量后端：1401 passed，11 skipped，0 failed。
- 前端单元：10 文件 22 passed；生产构建成功。
- Playwright：主 121、Smoke 18、Reportes 4，合计 143 passed（当前工作区完整重跑）。

## 结论

- 原 P0 不是“改个数字”，而是拆分把接口从权限矩阵里静默摘掉了；数字断言挡住了它。
- 以后拆路由必须同步确认三处：权限矩阵、OpenAPI 覆盖面、镜像白名单。
