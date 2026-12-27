# 云端只读镜像部署手册

这套脚本实现的是**门店本地唯一写入 + 云端只读副本**，不是全云部署。
云端每 5 分钟接收一次 PostgreSQL 全量快照，恢复到备用库、校验、原子切库；
登录/会话/审计放在独立 auth 库，不会被切库覆盖。

## 目录内容

- `sync_push.ps1`：门店 Windows 任务计划调用，导出并上传快照。
- `mobile_sync.ps1`：门店拉取手机回款、入账、回写云端状态。
- `sync.env.example.ps1`：门店端配置模板。
- `receive_snapshot.sh`：云端接收、恢复、校验、原子切库、轮换。
- `sync.env.example`：云端接收配置模板。
- `tos-sync-receive.service` / `.timer`：每分钟扫描 incoming。
- `tos-mirror-api.service`：只读 API（127.0.0.1:8001）。
- `mirror.env.example`：API 环境变量模板。
- `nginx-nova-pos.conf`：HTTPS 反代与前端静态托管（证书签发后使用）。
- `nginx-nova-pos-bootstrap.conf`：首次签发证书用的 HTTP-only 配置。
- `nova-pos-sync.sudoers`：允许同步接收器以 `tos` 身份重启镜像 API。
- `install_mirror_server.sh`：Ubuntu 24.04 基础环境（可选，按需改）。

> 上线前逐项核对使用 `docs/CLOUD_DEPLOY_CHECKLIST.md`。

## 0. 前置

- 腾讯云轻量香港 2C4G / 70GB / Ubuntu 24.04。
- 一个子域名，例如 `pos.example.com`，A 记录指向服务器公网 IP。
- 门店 PostgreSQL 16 客户端（`pg_dump` 版本不能低于服务器）。
- 门店能出站访问服务器 22 端口；服务器只开 22/80/443。

## 1. 门店端

> **重要（升级保留）**：`NovaPOS` 升级安装器会删除整个 `C:\NovaPOS\deploy` 目录。
> 云端同步脚本、`sync.env.ps1` 和 SSH key 必须放在安装器不会清理的独立目录
> `C:\NovaPOS-CloudSync\`，并把任务计划指向该目录；否则每次覆盖升级都会同步中断。

1. 把 `sync_push.ps1`、`mobile_sync.ps1` 复制到 `C:\NovaPOS-CloudSync\`，再把 `sync.env.example.ps1` 复制为该目录下的 `sync.env.ps1`，填数据库、服务器、SSH key。
2. 生成专用密钥（不要用个人 key）：

   ```powershell
   ssh-keygen -t ed25519 -f C:\NovaPOS-CloudSync\sync_id_ed25519 -N ""
   ```

   公钥交给服务器 `tos-sync` 用户。
3. 手工跑一次：

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\NovaPOS-CloudSync\sync_push.ps1
   ```

4. 成功后在任务计划里建每 5 分钟任务（动作指向 `C:\NovaPOS-CloudSync\sync_push.ps1`），运行账号要有 PostgreSQL 客户端和密钥读权限。
5. 商品图片：装 rclone，配置 SFTP remote 指向 `/srv/tos-sync/uploads`，把
   `$RcloneRemote` 填成 `nova-sync:/srv/tos-sync/uploads`。不装则只同步数据库。
6. 手机回款：门店安装器会在 `C:\NovaPOS\instance\mobile_sync_token.txt`
   生成同步令牌（升级时自动保留；同时写入 `.env` 的 `TK_MOBILE_SYNC_TOKEN`）。
   把这个值同时填到云端 `/etc/nova-pos/mirror.env` 的 `TK_MOBILE_SYNC_TOKEN`
   和门店 `sync.env.ps1` 的 `$MobileSyncToken`；再在 `sync.env.ps1` 填
   `$CloudBaseUrl`、`$LocalBaseUrl`。`sync_push.ps1` 每次上传后会顺手跑
   `mobile_sync.ps1`；也可以单独建每分钟任务：

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\NovaPOS-CloudSync\mobile_sync.ps1
   ```

## 2. 服务器基础环境

```bash
sudo apt update
sudo apt install -y postgresql postgresql-client python3.12-venv nginx \
  certbot python3-certbot-nginx rsync jq
sudo useradd --system --create-home --shell /bin/bash tos
sudo useradd --system --create-home --shell /bin/bash tos-sync
sudo mkdir -p /opt/nova-pos /opt/nova-pos/uploads /srv/tos-sync/{incoming,archive,failed,uploads} \
  /var/lib/tos /var/log/nova-pos /etc/nova-pos
sudo chown -R tos:tos /opt/nova-pos /var/lib/tos /var/log/nova-pos
sudo chown -R tos-sync:tos-sync /srv/tos-sync
sudo chmod 750 /srv/tos-sync
sudo chmod 770 /srv/tos-sync/incoming /srv/tos-sync/uploads \
  /srv/tos-sync/archive /srv/tos-sync/failed
sudo chown root:tos /etc/nova-pos
sudo chmod 750 /etc/nova-pos
sudo usermod -aG tos-sync tos
```

PostgreSQL 角色与库（把密码换成随机值）：

```bash
sudo -u postgres psql <<'SQL'
CREATE ROLE tos_admin LOGIN PASSWORD 'CHANGE_ADMIN_PASSWORD' CREATEDB;
GRANT pg_signal_backend TO tos_admin;
CREATE ROLE tos_ro LOGIN PASSWORD 'CHANGE_RO_PASSWORD' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE tos_mirror OWNER tos_admin;
GRANT CONNECT ON DATABASE tos_mirror TO tos_ro;
\c tos_mirror
GRANT USAGE ON SCHEMA public TO tos_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO tos_ro;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tos_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE tos_admin IN SCHEMA public
  GRANT SELECT ON TABLES TO tos_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE tos_admin IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO tos_ro;
SQL
```

## 3. 部署 API 与前端

在开发机构建前端（`cd frontend && npm run build`），然后把代码和 `frontend/dist` 一起同步到服务器（不要带 `.git`、`.venv`、`node_modules`）：

```bash
rsync -a --delete \
  --exclude .git --exclude .venv --exclude node_modules \
  --exclude .env --exclude '.env.*' --exclude instance \
  --exclude uploads --exclude backups --exclude __pycache__ --exclude '*.pyc' \
  --exclude deploy/cloud/sync.env.ps1 \
  --exclude deploy/cloud/sync.env \
  --exclude deploy/cloud/mirror.env \
  ./ user@server:/tmp/nova-pos/
```

然后在服务器上（保留已有 `.venv`，并确保代码/静态包属主是 `tos`）：

```bash
sudo rsync -a --delete --chown=tos:tos --exclude .venv /tmp/nova-pos/ /opt/nova-pos/
sudo -u tos python3 -m venv /opt/nova-pos/.venv
sudo -u tos /opt/nova-pos/.venv/bin/pip install -r /opt/nova-pos/requirements-prod.txt
```

确认 `/opt/nova-pos/frontend/dist/index.html` 存在且属主为 `tos`。

配置环境（以下命令都在服务器 `/opt/nova-pos` 下执行）：

```bash
cd /opt/nova-pos
sudo cp deploy/cloud/mirror.env.example /etc/nova-pos/mirror.env
sudo chmod 600 /etc/nova-pos/mirror.env
sudo editor /etc/nova-pos/mirror.env
```

必须改：`TK_DATABASE_URL` 的只读密码、`TK_MIRROR_OWNER_PASSWORD`、
`TK_JWT_SECRET`、`TK_CORS_ORIGINS`、`TK_MOBILE_SYNC_TOKEN`。`TK_JWT_SECRET` 用
`openssl rand -base64 48` 生成，`TK_MOBILE_SYNC_TOKEN` 用
`openssl rand -hex 32` 生成。数据库/账号密码建议用 `openssl rand -hex 24` 生成，
避免 `@ : / #` 等字符破坏 `TK_DATABASE_URL`；如果必须用特殊字符，要 URL 编码。
`TK_UPLOAD_DIR` 保持模板里的 `/srv/tos-sync/uploads`，否则商品图会 404。
手机回款收件箱默认在 `/var/lib/tos/mobile_payments.db`，不会被镜像切库覆盖。

启动：

```bash
sudo cp deploy/cloud/tos-mirror-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tos-mirror-api
curl -s http://127.0.0.1:8001/api/health
curl -s http://127.0.0.1:8001/api/capabilities
```

## 4. Nginx 与 HTTPS

先把两个文件里的 `pos.example.com` 换成真实子域名。证书签发前 DNS 要解析到本机，Cloudflare 代理先关（灰云）。

第一次启动 Nginx 时还没有证书，不能直接加载 TLS 配置；先启 HTTP-only 配置，用 webroot 签发证书，再切到 HTTPS 配置：

```bash
cd /opt/nova-pos
sudo mkdir -p /var/www/html
sudo cp deploy/cloud/nginx-nova-pos-bootstrap.conf /etc/nginx/sites-available/nova-pos
sudo ln -sf /etc/nginx/sites-available/nova-pos /etc/nginx/sites-enabled/nova-pos
sudo nginx -t
sudo systemctl reload nginx
sudo certbot certonly --webroot -w /var/www/html -d pos.example.com

# 证书签发成功后换成正式 HTTPS 配置
sudo cp deploy/cloud/nginx-nova-pos.conf /etc/nginx/sites-available/nova-pos
sudo nginx -t
sudo systemctl reload nginx
```

两份配置的 80 端口都保留 `/.well-known/acme-challenge/`，`certbot.timer` 之后自动续期不会因 301 跳到 HTTPS 而失败。

## 5. 同步接收

```bash
cd /opt/nova-pos
sudo cp deploy/cloud/sync.env.example /etc/nova-pos/sync.env
sudo chown root:tos /etc/nova-pos/sync.env
sudo chmod 640 /etc/nova-pos/sync.env
sudo editor /etc/nova-pos/sync.env   # 确认库名、目录、DB_OWNER、PG 账号

# 切库时需要停/启 tos-mirror-api；同步脚本以 tos 身份运行，必须安装这条 sudoers 规则
sudo install -o root -g root -m 440 deploy/cloud/nova-pos-sync.sudoers /etc/sudoers.d/nova-pos-sync
sudo visudo -cf /etc/sudoers.d/nova-pos-sync
sudo -l -U tos | grep -q 'tos-mirror-api'

sudo cp deploy/cloud/tos-sync-receive.service /etc/systemd/system/
sudo cp deploy/cloud/tos-sync-receive.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tos-sync-receive.timer
```

`tos-sync` 用户的 `~/.ssh/authorized_keys` 放门店公钥，权限 600/700。第一次由门店跑一次 `sync_push.ps1` 把快照送到 `/srv/tos-sync/incoming/`（或手工放一份快照），然后：

```bash
sudo systemctl start tos-sync-receive.service
sudo tail -f /var/log/nova-pos/sync.log
```

成功标志：日志出现“切库成功”，`/var/lib/tos/sync_state.json` 有 `data_as_of`，
`/api/capabilities` 返回 `readonly: true` 且时间正确。

## 6. 验收

- `curl https://pos.example.com/api/health` 200。
- `curl https://pos.example.com/api/capabilities` 的 `readonly=true`、`data_as_of` 正确。
- 手机登录，页面顶部显示“只读 · 数据截至……”。
- 任选一天，云端订单数、销售额、库存、应收与店内一致。
- 写接口返回 404（例如 `POST /api/parts`）。
- 停掉门店同步，超过 120 分钟页面标红。
- `systemctl restart tos-mirror-api` 后能自动恢复。
- `systemctl restart postgresql` 后 API 能恢复。

## 7. 回滚

切库保留 `tos_mirror_prev`。如果新库有问题：

```bash
sudo systemctl stop tos-mirror-api
sudo -u postgres psql -c 'ALTER DATABASE "tos_mirror" RENAME TO "tos_mirror_bad";'
sudo -u postgres psql -c 'ALTER DATABASE "tos_mirror_prev" RENAME TO "tos_mirror";'
sudo systemctl start tos-mirror-api
```

确认无误后再删除 `tos_mirror_bad`。

## 安全注意

- 不要提交 `sync.env.ps1`、`mirror.env`、SSH 私钥。
- `tos_ro` 只能 SELECT；不要在 API 环境里用 `tos_admin`。
- `/api/capabilities` 是公开只读状态接口，不返回业务数据。
- 云端不跑 Alembic；镜像库结构必须与门店快照一致，版本不一致会拒绝切库。
- 单台 2C4G 无高可用；这是只读镜像，接受 2–5 秒切库中断。
