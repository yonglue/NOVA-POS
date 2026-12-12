# 阶段报告：POS 班次操作拆分与主路由装配化（POS 收口）

核对时间：2026-12-12

## 范围

`app/routers/pos.py`：**1292 → 57 行**，成为纯装配 + 应收逾期看板。
新增 `app/routers/pos_shifts.py`（1255 行）：开班、交接、现场点钞、日结与关账。

迁出 23 个端点，URL 与权限码不变：

- 班次：`current`、`current/reclaim`、`open`、`cashiers`、`open-proxy`、
  `current/opening-float`、`current/movements`（GET/POST）、`current/close`、
  `shifts/open`、`{id}/opening-float`、`{id}/movements`、`{id}/close`
- 日结：`terminal-day`、`terminal-day/rebuild`、`cash-close`、`cash-close/close`、
  `cash-close/summary.pdf`、`day-close`、`day-close/pdf`
- 交接：`shift-handover`

## 红线逐条核对

1. **关账先占坑再算账**：`close_shift` / `close_cash_shift` 先 CAS 改 `CLOSING` 并提交，
   失败走 `_abort_closing` 退回 `OPEN`；`CLOSING_STALE_SECONDS` 回收逻辑未动。
2. **班次汇总只认 `shift_id`**：时间窗仅兜底 `shift_id IS NULL` 的老数据。
3. **实盘渠道**：`_validate_actual_channels` 逐渠道校验，差异按渠道入账。
4. 跨人/跨钱箱代理操作必须 `store` 数据范围（`_require_store_scope`）。
5. 关账授权：管理员本人或管理员密码（`_authorize_shift_close`）。

## 装配结构

`pos.py` 现在只有：docstring、导入、6 个 `include_router`、应收逾期端点。

## 顺手修掉的测试耦合

`tests/test_pos_payment_reference.py` 用 `pos_router.fx` 打汇率补丁、
`tests/test_audit_fix_group1.py` 打 `app.routers.pos.fx.get_effective_rate`。
下单搬到 `pos_orders.py` 后这两个目标失效，已改为 `app.routers.pos_orders.fx`。
`tests/test_audit_fix_412.py` 的关账授权单测打 `pos_router.shifts` 并直接调用
`_verify_close_authorization`，已改为从 `app.routers.pos_shifts` 取。

## 验证

- 路由集合：拆分前后 **114 条只读守卫路由完全一致**。
- 全量后端：**1413 passed，11 skipped，0 failed**（3:06）。
- 主 Playwright：**121 passed**（4.2m，含开班/日结/关账流程）。
- 镜像注册路由 124 条，不变。
