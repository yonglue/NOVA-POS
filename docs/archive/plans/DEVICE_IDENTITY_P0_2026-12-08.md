# 设备身份与 /pos 深链 · P0 落地记录

- 日期：2026-12-08
- 分支：`fix/p0-retail-price-guard`
- 范围：Web/Edge 入口的 `/pos` 深链 + 服务端设备注册/绑定底座
- 不含：Windows WebView2 独立 exe 壳、安装器静默注册、班次接管（F/G 组）

## 一、已完成

| 项 | 落地 |
|---|---|
| `/pos` 深链 | 浏览器打开 `/pos`（可带 `?t=caja1`）登录后直接进 POS；无 `pos:access` 回退默认页 |
| 设备表 | `pos_device`，含 `device_id / fingerprint / hostname / register_code / status / bound_*` |
| 迁移 | `a1b2c3d4e5f7_pos_device_identity.py`，SQLite/PostgreSQL 均可升降级 |
| 注册 | `POST /api/pos/device/enroll`，同一 `install_id` 幂等返回同一 `device_id` |
| 绑定 | `POST /api/pos/devices/{device_id}/bind`，终端号重复返回 409 |
| 释放 | `POST /api/pos/devices/{device_id}/release`，设备回 `PENDING`，终端号可复用 |
| 停用 | `POST /api/pos/devices/{device_id}/disable` |
| 列表 | `GET /api/pos/devices`，返回设备、已占用终端号、待绑定数量 |
| 请求头 | `X-Device-Id` + `X-Install-Id`；绑定后终端号由服务端推导 |
| 显式覆盖 | URL 带 `?t=` 时前端加 `X-Terminal-Override: 1`；仅此时允许覆盖绑定，并写 `TERMINAL_OVERRIDE` 审计 |
| 未绑定拦截 | `PENDING / DISABLED / UNKNOWN / MISMATCH` 请求 `/api/pos/*` 返回 403，注册与设备管理接口放行 |
| 前端 | 登录后自动注册、请求自动带设备头、未绑定横幅、设置 > 设备 列表/绑定/释放/停用 |
| 回归 | `tests/test_pos_device_identity.py` 11 项；既有班次测试 31 项通过 |

## 二、状态矩阵

| 请求状态 | 终端号 | POS 是否可用 |
|---|---|---|
| 无 `X-Device-Id`（旧浏览器） | `X-Terminal-Id` | 可用，保持兼容 |
| 设备 `PENDING` | 空 | 403 `DEVICE_NOT_BOUND` |
| 设备 `BOUND` | 绑定的 `register_code` | 可用 |
| 设备 `BOUND` + 显式 `?t=` | `?t=` 的值 | 可用，写覆盖审计 |
| 设备 `DISABLED` | 空 | 403 `DEVICE_DISABLED` |
| 设备号不存在 | 空 | 403 `DEVICE_UNKNOWN` |
| 指纹不匹配 | 空 | 403 `DEVICE_FINGERPRINT_MISMATCH` |

## 三、现场使用顺序

1. 收银机浏览器打开 `http://主机:8000/pos`（或桌面壳加载同一地址）。
2. 登录后设备自动注册，顶部出现“设备待绑定”横幅。
3. 管理员进 `Configuración > Dispositivos`，给该设备填 `caja1` 并绑定。
4. 回到 POS 点横幅“重试”，或刷新页面；之后终端号固定为 `caja1`。
5. 换机：旧设备“释放”，新设备注册后绑定同一 `caja` 号。

> 纯浏览器 fallback 的安装实例值存在 localStorage，清站点数据会重新注册，需要管理员再绑一次；桌面壳通过 `device.json` 注入 `device_id` + `install_id` 后不随浏览器缓存漂移。

## 四、尚未做

- Windows 独立 WebView2 exe 壳（窗口、图标、DPI、连不上异常页、`device.json`）。
- 安装器注册/静默参数（`Setup_Client.exe`、`/SERVER= /REGISTER=`）。
- 班次接管 F/G 组（坏机换机、两段报告、一次清点）。
- 现场文档与客服话术（E 组）。
