# 应用内自动更新（设置 → Sistema → Actualizaciones）

客户端不需要再手动打开 GitHub 下载安装包：在「设置 → Sistema → Actualizaciones」点一次「Buscar Actualizaciones」，
发现有新版本后可直接在应用内「Descargar actualización → Instalar actualización」，由后端完成下载、SHA256 校验和静默升级。

> 仅 **Windows 安装版**（`NovaPOS.exe` 打包运行且 `NovaPOS-Backend` 服务在跑）提供应用内下载/安装按钮；
> 开发模式、Linux/macOS 或浏览器访问只显示「前往下载 / Ir a la descarga」外链。

## 一、用户看到什么

1. 「Buscar Actualizaciones」返回新版本后，若该 Release 同时包含 `NovaPOS_Setup_<版本>.exe` 与 `SHA256SUMS.txt`，
   卡片会多一个 **「Descargar actualización」（下载更新）** 按钮。
2. 点击后后端在后台下载约 430 MB 的安装包到 `C:\NovaPOS\updates\`，卡片显示进度条 `Descargando actualización... N%`，
   下载完自动进入 `Verificando archivo...` 做 SHA256 校验。
3. 校验通过后按钮变成 **「Instalar actualización」（安装更新）**：
   - 正常情况下本机已有 `instance\pg_super.txt`（见下），不需要输入任何密码；
   - 从更老版本首次升级过来、没有该文件时，卡片会出现一个密码输入框（PostgreSQL 超级用户密码，即安装时填的密码）。
4. 点击安装 → 二次确认 → 全屏遮罩提示「Instalando actualización... no apague esta computadora」。
   安装器会：停止 `NovaPOS-Backend` 服务与桌面窗口 → 自动快照备份 → 替换文件 → 跑 `post_install.bat`
   （保留 `.env`/许可证/救援密码、Alembic 迁移在服务启动时自动执行）→ 重新注册并启动服务。
5. 页面每 3 秒探测 `/api/health`：服务恢复（或版本号变化）后自动刷新；若 8 分钟仍未完成会提示稍后手动刷新。
   桌面窗口被安装器关闭后，等 1–2 分钟重新打开桌面图标即可（数据已是最新版本）。

## 二、后端流程与代码位置

| 环节 | 位置 |
|---|---|
| Release 资源解析（`assets`） | `app/services/update_check.py` → `parse_feed` / `_normalize_assets` |
| 安装包挑选、SHA256、下载、角色识别、计划任务、状态机 | `app/services/auto_update.py` |
| 端点 | `app/routers/system.py` |
| 设置页卡片与确认弹窗 | `frontend/src/components/BackupView.vue` + `frontend/src/composables/useAutoUpdate.js` |
| 安装器写入 `pg_super.txt`、清理计划任务 | `deploy/post_install.bat` |
| 前端词条 | `frontend/src/locales/phrasebook.js` |

### 端点

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| `GET` | `/api/system/update-check` | 登录 | 原更新检查；新增 `assets`（最多 20 项）与 `installer_available` |
| `GET` | `/api/system/update-status` | 登录 | 任务状态 `phase`：`idle/downloading/verifying/ready/installing/error`，加 `supported`、`pg_password_saved` |
| `POST` | `/api/system/update-download` | `db:maintenance` | 强制检查最新正式 Release，启动后台下载；返回状态快照 |
| `POST` | `/api/system/update-install` | `db:maintenance` | 校验已下载文件 SHA256、识别打印角色、创建 SYSTEM 计划任务并启动安装器；写审计 `UPDATE_INSTALL` |

`POST /api/system/update-install` 请求体可选：`{"postgres_password": "..."}`（仅当本机没有 `pg_super.txt` 时需要）。

### 为什么用计划任务启动安装器

安装器升级时第一件事是 `sc stop NovaPOS-Backend` + `taskkill /F /IM NovaPOS.exe`（NSSM 默认连带结束服务进程树）。
如果由后端直接 `Popen` 安装器，安装器会被自己触发的清理一起杀掉。因此后端用 `schtasks` 创建一次性任务：

```
schtasks /Create /TN "NovaPOS-Update" /TR "<安装器> /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PGPASSWORD=... /ROLE=host|client|none [/PRINTHOST=...]"
         /SC ONCE /ST 00:00 /RU SYSTEM /RL HIGHEST /Z /F
schtasks /Run /TN "NovaPOS-Update"
```

- `/RU SYSTEM /RL HIGHEST`：以系统最高权限运行，不需要 UAC 交互；
- `/Z`：运行后自删；`post_install.bat` 末尾还有 `schtasks /Delete /TN "NovaPOS-Update" /F` 兜底；
- 安装器会把完整过程写进 `C:\NovaPOS\logs\post_install.log`；
- 安装参数与「无人值守安装」完全一致，详见 `docs/UNATTENDED_INSTALL.md`。

## 三、安全设计

- **安装包来源**：只使用 GitHub 最新**正式** Release（`/releases/latest`，Draft 不参与），从该 Release 的 `assets` 中取
  `NovaPOS_Setup_<版本>.exe` 和 `SHA256SUMS.txt`；两者缺一不提供应用内安装（前端只留外链）。
- **强制 SHA256**：下载先写 `*.part` 临时文件，下载完成对落盘文件重新计算 SHA256，与 `SHA256SUMS.txt` 中对应条目比对；
  不一致直接删文件并报 `checksum_mismatch`，不进入 `ready`，不能安装。已存在且校验通过的同名文件会复用，不重复下载。
- **PostgreSQL 超级用户密码**：`post_install.bat` 每次安装/升级后用 PowerShell 将 `%PG_PASS%`（安装器的 `/PGPASSWORD=` 或向导里填的密码）
  写入 `C:\NovaPOS\instance\pg_super.txt`（无 BOM UTF-8），并用 `icacls` 去掉继承，仅授予 `Administrators` 与 `SYSTEM` 完全控制。
  后端服务以 `LocalSystem` 运行，只有它能读；普通收银员/分机账号读不到、API 也不返回。
  该密码只用于把 `/PGPASSWORD=` 传给本机安装器（`post_install.bat` 用它把 `tos_erp` 业务账号密码重置为新随机值并执行迁移）。
  旧安装没有此文件时，页面会临时让管理员输入一次，密码只在内存中用于构造本次安装参数，不落盘、不进日志/审计内容。
- **打印角色不可识别时不升级**：`print-agent` 目录存在但 `agent.config.json` 与 `instance/print_diag.json` 都判断不出 host/client 时返回
  `print_role_unknown`，宁可让用户走外链手动装，也不冒险把打印代理配置清掉。
- **互斥与防重**：同一时间只允许一个下载或安装任务（`busy`）；安装任务 10 分钟未导致服务重启（多半安装器启动即失败）
  会自动回到 `ready` 允许重试；安装前再次核对落盘文件 SHA256。
- **审计**：成功启动安装会写操作日志 `UPDATE_INSTALL`（操作人、目标版本）。

## 四、打印角色与静默参数

| 本机情况 | `/ROLE=` | 其他参数 |
|---|---|---|
| 没有 `print-agent` 目录 | `none` | — |
| `print-agent/agent.config.json` 中 `relayEnabled: true` | `host` | — |
| `instance/print_diag.json` 中 `role: client` 且 `hostAddress` 是合法 IPv4 | `client` | `/PRINTHOST=<hostAddress>` |
| 其他（配置缺失/损坏/IP 不合法） | 拒绝安装，返回 `print_role_unknown` / `print_host_invalid` | — |

## 五、错误码与排查

| 错误码 | 含义 / 处理 |
|---|---|
| `auto_update_unsupported` | 非 Windows 安装版（开发机 / 浏览器直连），只能用外链下载 |
| `update_check_unavailable` | 连不上更新源（检查网络/GitHub，或 `TK_UPDATE_CHECK_*` 配置） |
| `no_update_available` | 当前已是最新版本（可能刚被重新检查发现版本追平） |
| `installer_unavailable` / `checksums_unavailable` | 该 Release 缺安装包或 `SHA256SUMS.txt`，走外链下载 |
| `checksum_failed` / `checksum_missing` | 校验文件下载失败或里面没有该安装包条目 |
| `checksum_mismatch` | 下载文件与 SHA256 不符（网络/磁盘问题），文件已删除，重新下载即可 |
| `download_failed` | 下载中断/超时，重新点下载即可 |
| `busy` | 已有下载或安装任务进行中 |
| `not_ready` | 尚未下载完成就点了安装 |
| `pg_password_missing` | 本机无 `pg_super.txt` 且请求没带密码 |
| `pg_password_invalid` | 密码包含双引号/换行等无法安全拼进命令行的字符 |
| `print_role_unknown` / `print_host_invalid` | 打印角色/主机 IP 识别失败，用外链手动安装（安装时勾选打印代理） |
| `installer_missing` | `updates\` 里的安装包被删或损坏，重新下载 |
| `schedule_failed` / `schedule_run_failed` / `command_too_long` | 计划任务创建/运行失败；看 `schtasks /Query /TN NovaPOS-Update` 与系统事件 |

排查入口：

- `C:\NovaPOS\updates\`：已下载的安装包与 `*.part` 临时文件；
- `schtasks /Query /TN "NovaPOS-Update" /V /FO LIST`：更新计划任务是否残留；
- `C:\NovaPOS\logs\post_install.log`：安装器/post_install 的真实执行日志；
- `C:\NovaPOS\instance\pg_super.txt`：是否存在、ACL 是否仅 `Administrators` + `SYSTEM`
  （`icacls C:\NovaPOS\instance\pg_super.txt`）；
- 更新任务状态：`GET /api/system/update-status`。

## 六、已知限制与升级路径

- 应用内自动更新从 **4.12.9 起**的安装版生效：旧版本（4.12.8 及更早）本身没有该功能，第一次升级仍需手动运行
  4.12.9 安装包（或仍用外链下载后覆盖安装）；装到 4.12.9 后 `post_install.bat` 会写入 `pg_super.txt`，之后的版本即可应用内一键升级。
- 必须发布**正式 Release**（推送 `v4.*` tag，见 `packaging/README.md` 的 Release flow），Draft 不会被客户端看到；
  Release 必须同时带 `NovaPOS_Setup_<版本>.exe` 和 `SHA256SUMS.txt`（现有 CI 产物已包含）。
- 安装时桌面窗口会被关闭、服务中断约 1–3 分钟（取决于数据库大小与备份耗时）；分机电脑上已打开的浏览器页面会在服务恢复后自动刷新。
- 不代做系统级自动登录/自启等额外动作：安装完成后桌面图标照常打开即可。

## 七、当前验证状态

- 单元测试：`tests/test_auto_update.py`（资源挑选、SHA256 计算与误配拒绝、断点复用、角色识别、参数校验、
  schtasks 命令构造、状态机超时重试、端点鉴权与审计、`post_install.bat` 配套改动）已通过；
  `tests/test_update_check.py` 确认新增 `assets` 字段不破坏既有更新检查。
- 前端测试：`frontend/src/composables/useAutoUpdate.test.js`（状态拉取、下载轮询、错误码、安装请求）已通过。
- 前端构建 `npm run build` 通过。
- **尚待 Windows 真机验收**：实际从旧版下载 430 MB 安装包 → SHA256 通过 → 安装器停服务升级 → 服务自动恢复这一整条链路
  需要在 Windows 机器上按 `docs/WINDOWS_INSTALL_ACCEPTANCE.md` 第 11 节实测。