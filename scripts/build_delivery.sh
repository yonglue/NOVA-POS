#!/bin/bash
# 商业交付一键打包脚本（PostgreSQL 版）

VERSION=$(date +%Y%m%d)
DELIVERY_DIR="TOS_ERP_DELIVERY_v$VERSION"
ZIP_NAME="TOS_ERP_v$VERSION.zip"

echo "🚀 开始构建生产级 Docker 镜像 (PG 版)..."
# 确保在项目根目录执行
cd "$(dirname "$0")/.." || exit 1

# 使用 deploy 目录下的 compose 文件进行构建
docker compose -f deploy/docker-compose.yml build --no-cache

echo "📦 导出镜像为离线文件..."
docker save -o tos-erp-backend.tar tos-erp-backend:v1.0
docker save -o tos-erp-frontend.tar tos-erp-frontend:v1.0
docker save -o postgres-16-alpine.tar postgres:16-alpine

echo "📁 正在生成客户交付目录..."
rm -rf "$DELIVERY_DIR"
mkdir -p "$DELIVERY_DIR"

cp tos-erp-backend.tar tos-erp-frontend.tar postgres-16-alpine.tar "$DELIVERY_DIR"/
cp frontend/nginx.conf "$DELIVERY_DIR"/

# 生成纯净的 docker-compose.yml（移除 build 字段，使用 volumes 挂载持久化）
cat > "$DELIVERY_DIR/docker-compose.yml" << 'EOM'
services:
  db:
    image: postgres:16-alpine
    restart: always
    environment:
      POSTGRES_USER: tos
      POSTGRES_PASSWORD: tos_prod_pw_change_me
      POSTGRES_DB: tos_erp
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tos -d tos_erp"]
      interval: 5s
      timeout: 5s
      retries: 5

  backend:
    image: tos-erp-backend:v1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    volumes:
      - ./uploads:/app/uploads
      - ./backups:/app/backups
    environment:
      - TK_DATABASE_URL=postgresql+psycopg://tos:tos_prod_pw_change_me@db:5432/tos_erp
      - TK_AUTO_CREATE_TABLES=0
      - TK_STRICT_MIGRATION=1
      - TK_STRICT_SECURITY=0
      - TK_ADMIN_USER=admin
      - TK_JWT_SECRET=prod_secret_change_me_in_delivery
    expose:
      - "8000"

  frontend:
    image: tos-erp-frontend:v1.0
    restart: unless-stopped
    ports:
      - "80:80"
    depends_on:
      - backend

volumes:
  pgdata:
EOM

mkdir -p "$DELIVERY_DIR/uploads" "$DELIVERY_DIR/backups"

cat > "$DELIVERY_DIR/README.md" << 'EOM'
# TOS ERP 部署指南 (PostgreSQL 多终端版)

## 1. 环境要求
- 服务器需安装 Docker 和 Docker Compose。

## 2. 导入镜像（必须先执行！）
在终端中执行：
\`\`\`bash
docker load -i tos-erp-backend.tar
docker load -i tos-erp-frontend.tar
docker load -i postgres-16-alpine.tar
\`\`\`

## 3. 启动系统
执行：
\`\`\`bash
docker compose up -d
\`\`\`

## 4. 初始化管理员
浏览器访问 \`http://<服务器IP>\`，系统会自动弹出**欢迎设置**页面。
请设置您的超级管理员账号和密码，即可开始使用。

## 5. 数据备份与恢复
- **数据库**：系统每天会自动在 `backups/` 目录生成 `.sql` 备份文件（通过 `pg_dump`）。
- **上传文件**：保存在 `uploads/` 目录。
EOM

echo "🗜️ 正在压缩交付包..."
zip -r "$ZIP_NAME" "$DELIVERY_DIR" > /dev/null

rm tos-erp-backend.tar tos-erp-frontend.tar postgres-16-alpine.tar
rm -rf "$DELIVERY_DIR"

echo "✅ 交付包生成完毕: $ZIP_NAME"
