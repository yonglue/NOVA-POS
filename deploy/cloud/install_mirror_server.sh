#!/usr/bin/env bash
# Ubuntu 24.04 基础环境（可选）。只装系统依赖、用户、目录和数据库角色；
# 不复制代码、不写业务配置、不启动服务。
# 用法：
#   sudo DB_ADMIN_PASSWORD='...' DB_RO_PASSWORD='...' bash install_mirror_server.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "请用 root/sudo 运行"
    exit 1
fi
: "${DB_ADMIN_PASSWORD:?请设置 DB_ADMIN_PASSWORD}"
: "${DB_RO_PASSWORD:?请设置 DB_RO_PASSWORD}"

apt update
apt install -y postgresql postgresql-client python3.12-venv nginx \
    certbot python3-certbot-nginx rsync jq curl

id -u tos >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash tos
id -u tos-sync >/dev/null 2>&1 || useradd --system --create-home --shell /bin/bash tos-sync

mkdir -p /opt/nova-pos /opt/nova-pos/uploads /srv/tos-sync/{incoming,archive,failed,uploads} \
    /var/lib/tos /var/log/nova-pos /etc/nova-pos
chown -R tos:tos /opt/nova-pos /var/lib/tos /var/log/nova-pos
chown -R tos-sync:tos-sync /srv/tos-sync
chmod 750 /srv/tos-sync
chmod 770 /srv/tos-sync/incoming /srv/tos-sync/uploads \
    /srv/tos-sync/archive /srv/tos-sync/failed
chown root:tos /etc/nova-pos
chmod 750 /etc/nova-pos
usermod -aG tos-sync tos

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='tos_admin'" | grep -q 1; then
    sudo -u postgres psql -v ON_ERROR_STOP=1 \
        -c "CREATE ROLE tos_admin LOGIN PASSWORD '$DB_ADMIN_PASSWORD' CREATEDB;"
fi
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "GRANT pg_signal_backend TO tos_admin;" >/dev/null
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='tos_ro'" | grep -q 1; then
    sudo -u postgres psql -v ON_ERROR_STOP=1 \
        -c "CREATE ROLE tos_ro LOGIN PASSWORD '$DB_RO_PASSWORD' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
fi

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='tos_mirror'" | grep -q 1; then
    sudo -u postgres createdb -O tos_admin tos_mirror
fi

sudo -u postgres psql -v ON_ERROR_STOP=1 -d tos_mirror <<'SQL'
GRANT CONNECT ON DATABASE tos_mirror TO tos_ro;
GRANT USAGE ON SCHEMA public TO tos_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO tos_ro;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tos_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE tos_admin IN SCHEMA public
  GRANT SELECT ON TABLES TO tos_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE tos_admin IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO tos_ro;
SQL

echo "基础环境完成。下一步按 README.md 部署代码、配置 /etc/nova-pos/*.env 和 systemd。"
