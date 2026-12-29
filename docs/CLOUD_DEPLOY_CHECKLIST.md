# NOVA POS 云端只读镜像 — 上线前检查清单

最后核对：2026-12-28 · 当前版本：`4.12.9`（最新草稿 `v4.12.9-build.48`，待正式发布）

目标形态：**门店本地唯一写入 + 云端只读镜像**。云端只提供手机/电脑查看和老板手机回款收件箱；POS 开单、收款、打印、钱箱仍在门店。详细命令以 `deploy/cloud/README.md` 为准，本文用于上线当天逐项打勾。

## 0. 上线前必须准备好的资源

- [ ] 腾讯云轻量服务器：Ubuntu 24.04 x64，2C4G / 70GB，公网 IP 已记录。
- [ ] 防火墙只放行 `22 / 80 / 443`；PostgreSQL `5432` 和 API `8001` 不对外。
- [ ] 一个子域名（下称 `<domain>`）A 记录指向服务器公网 IP，DNS 已生效；签发证书前关闭 Cloudflare 代理（灰云）。
- [ ] 门店 Windows 主机：PostgreSQL 16 客户端（`pg_dump` 版本不低于服务器）、`C:\NovaPOS` 数据库账号密码、可出站访问服务器 22 端口。
- [ ] 准备好 5 个随机值，不要用出厂占位值：
  - `tos_admin` 数据库密码、`tos_ro` 数据库密码（建议 `openssl rand -hex 24`，避免 URL 特殊字符）
  - `TK_MIRROR_OWNER_PASSWORD`（≥ 8 位，云端老板登录密码）
  - `TK_JWT_SECRET`（`openssl rand -base64 48`）
  - `TK_MOBILE_SYNC_TOKEN`：**直接使用门店 `C:\NovaPOS\instance\mobile_sync_token.txt` 的值**（安装器自动生成、升级保留）；云端 `mirror.env` 与门店 `sync.env.ps1` 的 `$MobileSyncToken` 必须完全一致
- [ ] 门店商品图片同步方案已定：装 rclone 指向 `/srv/tos-sync/uploads`；不装则云端商品图会 404。
- [ ] 老板确认：第一版云端只建一个老板账号、不可导出、只读查看；手机回款单独走受控写入口。

## 1. 开发机发版前检查

在 `/Users/elias/NOVA-POS` 执行：

- [ ] 工作区干净；`feat/unify-record-modals` 可干净合并到 `main`（`git merge-tree --write-tree HEAD origin/main` 无冲突）。
- [ ] 版本号一致：`app/__init__.py`、`frontend/package.json`、`frontend/package-lock.json`、`deploy/NovaPOS.iss` 均为 `4.12.8`。
- [ ] PWA 缓存已更新：`frontend/public/sw.js` 的 `CACHE_VERSION` 为 `v4.12.8`，`frontend/index.html` 与 `frontend/public/manifest.json` 的图标版本参数为 `4.12.8`。
- [ ] 后端镜像相关测试通过：

  ```bash
  .venv/bin/python -m pytest tests/test_cloud_mirror.py tests/test_capabilities_api.py -q
  ```

- [ ] 前端构建和单测通过，且 `frontend/dist/index.html` 是刚构建的：

  ```bash
  cd frontend
  npm run build
  npm run test:unit
  ```

- [ ] 本机确认 `git status` 只包含预期提交；尚未决定是否合并/推送到 `main` 前，不要覆盖远端主分支。
- [ ] **Windows 安装包注意**：仓库里现有 `build_setup/NovaPOS_Setup_4.12.4.exe` 是旧版本产物，不能当作 `4.12.8` 交付；4.12.8 正式安装包见 GitHub Release `v4.12.8-build.32`（Latest）的 `NovaPOS_Setup_4.12.8.exe`（SHA256 `08096d7a…daeb4e2`），已在 Windows 虚拟机实测安装与激活。

## 2. 服务器部署顺序

以下命令在服务器 `/opt/nova-pos` 或仓库根目录执行；每个配置里的 `pos.example.com` 都要替换成真实 `<domain>`。

### 2.1 基础环境与数据库

- [ ] 按 `deploy/cloud/README.md` §2 安装依赖、创建 `tos` / `tos-sync` 用户与目录（或先单独上传 `deploy/cloud/install_mirror_server.sh` 再执行）。
- [ ] 创建 PostgreSQL 角色与数据库：`tos_admin`（CREATEDB + `pg_signal_backend`）、`tos_ro`（只读）、`tos_mirror`（owner `tos_admin`）。
- [ ] 确认 `tos` 已在 `tos-sync` 组：`id tos` 包含 `tos-sync`。

### 2.2 同步代码与安装依赖

- [ ] 开发机已构建 `frontend/dist`，按 `deploy/cloud/README.md` §3 的 `rsync` 命令同步到 `/tmp/nova-pos/`；不要带 `.git`、`.env`、`instance`、`uploads`、`backups`。
- [ ] 服务器端同步时保留 `.venv` 并修正属主：

  ```bash
  sudo rsync -a --delete --chown=tos:tos --exclude .venv /tmp/nova-pos/ /opt/nova-pos/
  sudo -u tos python3 -m venv /opt/nova-pos/.venv
  sudo -u tos /opt/nova-pos/.venv/bin/pip install -r /opt/nova-pos/requirements-prod.txt
  ```

- [ ] `/opt/nova-pos/frontend/dist/index.html` 存在，属主 `tos`。

### 2.3 配置镜像 API

- [ ] 复制 `deploy/cloud/mirror.env.example` 到 `/etc/nova-pos/mirror.env`，权限 `600`。
- [ ] 逐项核对并替换所有 `CHANGE_ME` / `pos.example.com`：

  ```bash
  sudo grep -nE 'CHANGE_ME|pos\.example\.com' /etc/nova-pos/mirror.env
  ```

  应为空输出。

- [ ] 关键值确认：
  - `TK_DEPLOY_MODE=mirror`
  - `TK_DATABASE_URL` 使用 `tos_ro`（不是 `tos_admin`），密码已 URL 编码或使用纯 hex
  - `TK_AUTH_DATABASE_URL=sqlite:////var/lib/tos/auth.db`
  - `TK_SYNC_STATE_FILE=/var/lib/tos/sync_state.json`
  - `TK_UPLOAD_DIR=/srv/tos-sync/uploads`
  - `TK_MOBILE_DB_PATH=/var/lib/tos/mobile_payments.db`
  - `TK_CORS_ORIGINS=https://<domain>`
  - `TK_TRUST_PROXY=1`、`TK_ENABLE_API_DOCS=0`、`TK_STRICT_SECURITY=1`
  - `TK_MIRROR_OWNER_PASSWORD`、`TK_JWT_SECRET`、`TK_MOBILE_SYNC_TOKEN` 已设置
- [ ] 启动 API 并检查：

  ```bash
  sudo cp deploy/cloud/tos-mirror-api.service /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now tos-mirror-api
  curl -fsS http://127.0.0.1:8001/api/health
  curl -fsS http://127.0.0.1:8001/api/capabilities
  ```

  首次同步前，`capabilities` 应为 `mode=mirror`、`readonly=true`、`can_export=false`，`data_as_of=null`、`stale=true` 属正常。

### 2.4 Nginx 与 HTTPS（按新顺序）

- [ ] 先加载 HTTP-only 配置（不能直接加载带证书路径的 HTTPS 配置，否则 `nginx -t` 会失败）：

  ```bash
  cd /opt/nova-pos
  sudo mkdir -p /var/www/html
  sudo cp deploy/cloud/nginx-nova-pos-bootstrap.conf /etc/nginx/sites-available/nova-pos
  sudo ln -sf /etc/nginx/sites-available/nova-pos /etc/nginx/sites-enabled/nova-pos
  sudo nginx -t && sudo systemctl reload nginx
  ```

- [ ] 用 webroot 方式签发证书：

  ```bash
  sudo certbot certonly --webroot -w /var/www/html -d <domain>
  ```

- [ ] 换成正式 HTTPS 配置：

  ```bash
  sudo cp deploy/cloud/nginx-nova-pos.conf /etc/nginx/sites-available/nova-pos
  sudo nginx -t && sudo systemctl reload nginx
  curl -fsS https://<domain>/api/health
  ```

- [ ] 确认 `certbot renew --dry-run` 成功（80 端口保留 ACME challenge 路径，续期不会被 301 破坏）。

### 2.5 同步接收器与权限

- [ ] 复制 `sync.env.example` 到 `/etc/nova-pos/sync.env`，属主 `root:tos`、权限 `640`，核对 `PGUSER=tos_admin`、库名和目录。
- [ ] 安装切库所需 sudoers 规则（**缺这条，接收脚本无权停/启 API，会每次取消切库**）：

  ```bash
  sudo install -o root -g root -m 440 deploy/cloud/nova-pos-sync.sudoers /etc/sudoers.d/nova-pos-sync
  sudo visudo -cf /etc/sudoers.d/nova-pos-sync
  sudo -l -U tos | grep 'tos-mirror-api'
  ```

- [ ] 启用接收服务与 timer：

  ```bash
  sudo cp deploy/cloud/tos-sync-receive.service /etc/systemd/system/
  sudo cp deploy/cloud/tos-sync-receive.timer /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now tos-sync-receive.timer
  ```

- [ ] 把门店公钥写入 `/home/tos-sync/.ssh/authorized_keys`（`tos-sync:tos-sync`，`.ssh` 700、文件 600）。

## 3. 门店 Windows 端配置与首次同步

> **注意**：升级安装器会删除 `C:\NovaPOS\deploy` 整个目录。门店同步文件统一放
> `C:\NovaPOS-CloudSync\`（复制 `sync_push.ps1`、`mobile_sync.ps1` 进去），避免升级后同步中断。

- [ ] 在门店主机生成专用密钥（不要用个人 key）：

  ```powershell
  ssh-keygen -t ed25519 -f C:\NovaPOS-CloudSync\sync_id_ed25519 -N ""
  ```

  把 `sync_id_ed25519.pub` 内容交给服务器 `tos-sync` 用户。

- [ ] 复制 `deploy/cloud/sync.env.example.ps1` 为 `C:\NovaPOS-CloudSync\sync.env.ps1`，填写：
  - `$PgDump` / `$Psql` 指向 PostgreSQL 16 的 `bin`
  - `$DbHost/$DbPort/$DbName/$DbUser/$DbPassword`（`tos_erp` 实际连接）
  - `$RemoteHost=<server-ip>`、`$RemoteUser=tos-sync`、`$RemoteDir=/srv/tos-sync/incoming`、`$SshKey=C:\NovaPOS-CloudSync\sync_id_ed25519`
  - `$CloudBaseUrl=https://<domain>`、`$LocalBaseUrl=http://127.0.0.1:8000`
  - `$MobileSyncToken` 填门店 `C:\NovaPOS\instance\mobile_sync_token.txt` 的内容，并与云端 `TK_MOBILE_SYNC_TOKEN` 一致
  - 如需同步商品图片：装 rclone，配置 SFTP remote，填 `$Rclone` 和 `$RcloneRemote`
- [ ] 先手工执行一次并确认成功：

  ```powershell
  powershell -ExecutionPolicy Bypass -File C:\NovaPOS-CloudSync\sync_push.ps1
  ```

- [ ] 服务器接收并切库成功：

  ```bash
  sudo systemctl start tos-sync-receive.service
  sudo tail -f /var/log/nova-pos/sync.log    # 应看到“切库成功”
  sudo cat /var/lib/tos/sync_state.json      # 应有 data_as_of
  ```

- [ ] 建 Windows 任务计划：
  - 每 5 分钟：运行 `sync_push.ps1`（运行账号要能读 SSH key、访问 PostgreSQL 客户端）
  - 每分钟（或跟随 5 分钟任务）：运行 `mobile_sync.ps1`
  - 观察 `C:\NovaPOS\logs\sync_push.log` 无连续失败

## 4. 上线验收（必须逐项通过）

- [ ] 健康检查：`curl -fsS https://<domain>/api/health` 返回 200，version 为 `4.12.8`。
- [ ] 能力接口：`curl -fsS https://<domain>/api/capabilities`：`mode=mirror`、`readonly=true`、`can_export=false`、`data_as_of` 非空、`stale=false`。
- [ ] 只读隔离：`POST https://<domain>/api/parts` 返回 404，响应含 `MIRROR_READ_ONLY`。
- [ ] 数据库只读：用 `tos_ro` 连接执行建表或 INSERT 必须被 PostgreSQL 拒绝（例如 `CREATE TABLE should_fail(x int);` 报 `permission denied`）。
- [ ] 手机浏览器登录老板账号，顶部显示“Solo lectura / 数据截至 …”，写入口/设置页签不可用。
- [ ] 与门店同一天对比：订单数、销售额、库存、应收金额一致。
- [ ] 商品图片：打开任意商品图 `/uploads/...` 返回 200（验证 rclone 同步）。
- [ ] 同步失败不切坏当前库：可临时改错门店配置/断开同步验证页面仍保留上次数据，超过 120 分钟后顶部标红（可延后到稳定后演练）。
- [ ] `sudo systemctl restart tos-mirror-api` 后 `/api/health` 恢复；`sudo systemctl restart postgresql` 后 API 恢复。
- [ ] 手机回款闭环（若启用）：手机录一笔小额回款 → 云端显示 `PENDING` → 门店跑 `mobile_sync.ps1` → 门店生成 `clientpaymentrecord`（`MOV-…`）→ 云端变 `APPLIED`；重复跑脚本不重复入账；客户欠款只减一次。
- [ ] 检查日志无持续报错：`journalctl -u tos-mirror-api -n 100`、`/var/log/nova-pos/sync.log`。

## 5. 回滚

新快照库有问题时，`tos_mirror_prev` 保留上一份：

```bash
sudo systemctl stop tos-mirror-api
sudo -u postgres psql -c 'ALTER DATABASE "tos_mirror" RENAME TO "tos_mirror_bad";'
sudo -u postgres psql -c 'ALTER DATABASE "tos_mirror_prev" RENAME TO "tos_mirror";'
sudo systemctl start tos-mirror-api
```

确认无误后再删除 `tos_mirror_bad`。首次上线前没有 `tos_mirror_prev`，不要执行回滚 SQL。

## 6. 已知限制（第一版接受即可，不要现场临时改）

- 云端只读，不做全云 POS；POS/收款/打印/钱箱/采购/工资等写操作仍在门店。
- 每 5 分钟全量快照，切库会有 2–5 秒只读中断；单机 2C4G 无高可用。
- 云端不跑 Alembic；门店和云端必须使用同一版本的数据库结构，版本不一致时接收脚本拒绝切库。
- 导出入口关闭（`can_export=false`）；手机回款仅老板账号可用。
- “今日/本月”已在移动端按 `America/Caracas` 切日（`veDate`），上线后需在 Caracas 23:30 / 北京 11:30 做边界回归；历史账号搬迁已由启动同步覆盖；会话强踢（按设备列会话）与告警仍留到后续。
- 现有 `build_setup/NovaPOS_Setup_4.12.4.exe` 不是 4.12.8 安装包；4.12.8 正式交付用 GitHub Release `v4.12.8-build.32` 的 `NovaPOS_Setup_4.12.8.exe`（已 Windows 虚拟机实测）。