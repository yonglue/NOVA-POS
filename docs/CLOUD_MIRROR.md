# 云端只读镜像方案

最后核对：2026-12-17

> **状态：第一版核心代码已实现，待部署验证。** `DEPLOY_MODE`、`GET /api/capabilities`、独立认证/审计库、同步与原子切库脚本已进入仓库；历史账号搬迁（启动时 `mirror_auth_sync`）与移动端 Caracas 日界（`veDate`）已实现；会话强踢（按设备管理/踢出）与告警仍留到后续，真实 PostgreSQL 恢复演练需在云端服务器上完成。部署步骤以 `deploy/cloud/README.md` 为准，上线逐项核对用 `docs/CLOUD_DEPLOY_CHECKLIST.md`。

## 1. 结论

本地店是唯一写入点；云端只做**只读副本**，不承载 POS、打印、开钱箱、开单收款等写操作。

- 本地：Windows + 内置 PostgreSQL 16 + License 绑机器指纹，断网仍可营业。
- 云端：一台腾讯云轻量服务器，只放只读镜像库、只读 API、现有前端静态包和同步接收器。
- 老板用手机/电脑通过云端查看经营数据，但所有数据修改仍发生在店里。
- 复用现有移动端页面，不新建移动端工程。

## 2. 服务器

- 腾讯云轻量 · 中国香港
- 2 核 4G / 70GB SSD / 200Mbps
- Ubuntu 24.04 LTS
- 月付约 95 元，先月付验证，稳定后再年付
- 公网只开放 443/22；PostgreSQL 与同步接收器只监听本机/内网

## 3. 已确定、不再讨论的边界

- 不做全云部署。
- 不做物理流复制 / WAL 实时同步。
- 第一版不做多角色权限分级；云端只建一个老板账号，后续需要多人查看时再加 `viewer`。
- 不做小程序，不做开放导出。
- 导出仅老板账号可用。

## 4. 同步

- 本地每 5 分钟执行一次 `pg_dump` 全量导出。
- 压缩后上传云端；云端恢复进备用库，再原子切名。
- 保留 3 份 dump 轮换；云端保留当前库 + 一份回滚库。
- 失败重试 3 次；告警第一版暂缓，页面显示 `data_as_of`，超过 2 小时标红提示数据过期。
- `data_as_of` 取本地 dump 开始时间，不取云端恢复完成时间。
- `uploads/` 不属于 `pg_dump`，需要单独做单向文件同步；否则云端商品图/单据图会 404。

## 4.1 手机回款（老板专属写入口）

云端镜像整体只读，但老板在手机上录回款是一条单独的受控写路径：

1. 手机 `POST /api/mobile/payments` → 云端独立 SQLite `mobile_payments.db`，状态 `PENDING`；不写镜像业务库。
2. 门店 `mobile_sync.ps1` 用 `TK_MOBILE_SYNC_TOKEN` 拉取 `GET /api/mobile/payments/pending`。
3. 门店 `POST /api/mobile/payments/apply` 按 `request_id` 幂等写入正式 `clientpaymentrecord`：FIFO 冲最早到期单，或按手机选的单冲；`shift_id=None`，不生成 `CashMovement`。
4. 成功后 `POST /api/mobile/payments/{request_id}/ack` 把云端状态改为 `APPLIED` 并回传 `MOV-xxxxxx`；业务拒绝则 `reject`，避免无限重试。
5. 手机端只允许老板账号（`admin/super_admin` 或 `TK_MOBILE_PAYMENT_USERS` 指定用户名）；其他账号仍只读。
6. 手机不支持超额回款/找零：金额超过当前欠款直接 400。门店入账时会再次校验，防止云端快照过期。

## 5. 只读隔离三层

1. **数据库**：云端 API 使用独立账号 `tos_ro`，只给 `CONNECT`、`USAGE`、`SELECT`。
2. **API**：`DEPLOY_MODE=mirror` 时只注册读路由；写路由不注册。
   - 额外只允许 `POST /api/auth/login` 与 `PUT /api/auth/password`，它们只写独立 auth 库。
   - 手机回款是唯一例外：`POST /api/mobile/payments` 只写独立 SQLite 收件箱，不写镜像业务库；`ack/reject` 也只改收件箱状态。门店端的 `/api/mobile/payments/apply` 不在云端注册。
   - 不能简单按 `GET` 全部放开：`GET /api/payroll/profiles`、工资条/银行 TXT、各类导出等 GET 会写库，必须排除。
3. **UI**：前端读取 `GET /api/capabilities`，只读时显示顶部横幅、隐藏写入口与设置页签，并拦截写页面切换。

`GET /api/capabilities` 在镜像模式返回：

```json
{
  "mode": "mirror",
  "readonly": true,
  "data_as_of": "2026-11-30T10:05:00-04:00",
  "stale": false,
  "stale_after_minutes": 120,
  "age_seconds": 0,
  "last_error": null,
  "can_export": false
}
```

状态由服务端下发，不用构建时开关，避免两个前端包漂移。

## 6. 启动模式

同一份代码支持 `DEPLOY_MODE=local | mirror`，默认 `local`。

mirror 启动时必须跳过：

- Alembic 迁移
- `init_db()` 建表
- 管理员初始化
- 应收应付回填
- 自动备份任务
- License 初始化与只读闸门

mirror 不连本地业务库，连云端只读镜像库；认证与审计连独立认证库。

## 7. 认证与审计

- 认证/审计放独立 SQLite 文件，绝不能放进会被 5 分钟覆盖的镜像库。
- 本地：`C:\NovaPOS\auth\auth.db`
- 云端：`/var/lib/tos/auth.db`
- 一人一号；默认 90 天有效期；支持单点踢出会话。
- 审计保留 90 天。
- 云端账号第一版只建一个老板账号（`role=admin`，仅用于登录只读镜像）；后续需要多人查看时再引入 `viewer` 只读角色。
- 独立认证库首次启动时由 `TK_MIRROR_OWNER_USER / TK_MIRROR_OWNER_PASSWORD` 创建账号；已存在不覆盖密码。

## 8. 前端改动范围

移动端现有页面已经基本是只读查看器，不需要重做，只需补：

1. 登录后读取 `capabilities`，顶部固定“只读 · 数据截至 委内瑞拉 xx:xx / 北京 xx:xx”。
2. “今日/本月”统一按 `America/Caracas` 切日；现有 `MobileReportsView`、`MobileOrderHistoryView` 使用浏览器本地日期，需要修。
3. 移动端首屏补“欠款 Top”和“库存预警”；现有首页已有今日汇总和最近订单。
4. 第一版全部禁用导出（`can_export=false`）；后续再按老板账号单独开。
5. 发布时更新 Service Worker 缓存版本，避免旧前端壳长期缓存。
6. 手机回款：客户详情出现“Registrar cobro”，仅老板账号可见；现金归老板本人，`shift_id=None`，不进钱箱与 cierre；云端先显示 PENDING，门店同步后变 APPLIED。
7. `Mi Perfil` 增加“Mis cobros en efectivo”，USD/Bs 分开统计老板本人收的现金。

电脑端只读页面复用现有页面，但必须隐藏 POS、Caja、采购、工资、商品编辑、客户编辑、打印、开钱箱等写入口。

## 9. 实施顺序

1. **云端只读壳**：手工导入一份数据，mirror 模式能启动，手机端能看，写接口不注册。
2. **同步链路**：5 分钟 dump → 上传 → 恢复 → 切库，先跑通一条完整链路。
3. **认证/审计独立库**：第一版只建老板账号；门店账号已由启动同步搬迁到独立认证库（`app/mirror_auth_sync.py`，保护云端老板账号）；90 天会话、按设备单点踢出留到后续。
4. **前端收口**：只读横幅、写入口隐藏、移动端设置页签隐藏已完成；移动端 Caracas 日界已完成（`frontend/src/utils/veDate.js`）；首屏欠款/库存留到二期。
5. **部署验收**：服务器、TLS、systemd、覆盖升级验证；告警暂缓，页面显示同步时间并在超过 2 小时标红。

## 10. 验收最低标准

- 手机能登录并看到全部只读数据。
- 云端写接口返回 404；只读账号执行 INSERT/UPDATE/DELETE 被拒绝。
- `/api/capabilities` 的 `readonly` 与 `data_as_of` 正确。
- 第一版 `can_export=false`，所有导出入口关闭；写接口返回 404。
- 同步失败不切坏当前库；页面保留最后一次成功数据并标红提示过期。
- 覆盖升级后镜像库、认证库、同步任务与 systemd 配置保留。
- Caracas 23:30 / 北京 11:30 的“今日/本月”边界：上线后在云端环境做一次实测验证（前端工具已实现）。

## 11. 主要风险

- 5 分钟全量 dump 的体积和耗时未在生产库实测；开发库只有 14.8MB，不能代表生产。
- `ALTER DATABASE RENAME` 要求目标库无活动连接，切库会有 2–5 秒只读中断。
- 70GB 磁盘要同时容纳 3 份 dump、当前库、备用库和回滚库。
- 认证库拆出后，本地员工档案需要双写，必须处理一致性。
- 现有导出接口权限不足，必须后端加 owner 校验，不能只靠前端隐藏。
