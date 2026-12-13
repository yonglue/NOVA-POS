# NOVA POS 4.12.5 — Release Notes

状态：**安装包已在 Windows 10 实机验证**（静默安装 + 服务自启 + 试用 30 天）。4.12.4 未对外发布，4.12.5 是首个包含下列打包修复的版本。

## 修复的阻断问题（4.12.4 无法装成功的原因）

- **冻结包自启第二个服务**：`app/main.py` 末尾的条件是 `__name__ == '__main__' or getattr(sys, 'frozen', False)`，打包后任何一次 `import app.main` 都会再跑一遍 `uvicorn.run(..., port=8000)`。结果是 `NovaPOS.exe --service` 必退 exit 3、`TK_PORT` 完全失效、端口固定被 8000 抢死。现在只在直接当脚本运行时启动。
- **静默安装无法提供 postgres 密码**：`/VERYSILENT` 下向导页没人填，安装器弹框 `Please enter the PostgreSQL superuser password.` 后直接中止。安装器新增 `/PGPASSWORD=xxx` 参数，IT 可无人值守部署。
- **postgres 密码带 `!` 导致建库失败**：`deploy/post_install.bat` 开了 `setlocal enabledelayedexpansion`，`MyStrong!Pass` 这类密码里的 `!` 会被 cmd 吃掉，报 `password authentication failed for user "postgres"`，整个安装回滚。赋值挪到延迟展开之前。

## 授权与试用

- **机器指纹不再随运行环境漂移**：`app/license/fingerprint.py` 原来用 `["powershell", ...]` 走 PATH 采集主板/CPU，GUI（用户登录）和服务（LocalSystem）的 PATH 不同，采到的源就不同，同一台机器会算出两个 `machine_id`，被判「换机」。改成固定用 `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`。
- **试用状态容错**：`app/license/trial.py` 增加了状态格式版本（`schema: 2`）。旧版签出的状态用当前密钥解不开时按首次安装处理，不再把升级客户锁成只读；带版本号却校验不过的仍然按篡改处理。校验机器时允许用状态里记录的采集源重算，采集源数量变化不再误判。
- 新增两条回归测试：`test_legacy_state_without_schema_restarts_trial`、`test_machine_id_drift_keeps_trial_alive`。

## 升级（覆盖安装）路径修复

实机从 4.12.4 覆盖升级到 4.12.5 时抓到两个只在升级场景出现的问题：

- **升级后被强制重走首次 Setup**：`deploy/post_install.bat` 用 `for /f` 调 `psql` 统计已有账号，但 `%PG_BIN%`（`C:\Program Files\PostgreSQL\16\bin`）没加引号，cmd 把它截成 `C:\Program`，查询静默失败 → 账号数按 0 处理 → 每次升级都写回 `instance\setup_required`，客户登录被拉去重新建管理员。现在 psql 路径加引号、结果经临时文件读回，并新增「本次是升级就不写标记」的判定。
- **升级后 superadmin 救场口令失效**：`post_install.bat` 每次都重算随机 `SUPER_PASS` 并覆盖 `.env` 与 `superadmin.txt`，但 `app/main.py` 对已存在的救场账号不重设密码，文件里就成了错口令。现在升级时沿用旧 `.env` 里的 `TK_SUPERADMIN_PASSWORD`，不再轮换。

## 已知未覆盖

- print-agent 的安装步骤（`/TASKS` 含 `printagent`）没在实机验过，需要有 POS-80 热敏机的机器再跑一遍。
- 桌面模式（双击 exe 开窗口）仍然硬编码 `127.0.0.1:8000`，只有 `--service` 认 `TK_PORT`；与安装器注册的服务端口一致，暂未改。