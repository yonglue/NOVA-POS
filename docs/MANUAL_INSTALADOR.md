# NOVA POS 交付手册（给自己用）

版本 4.11.4 起适用。只记必须做的事，细节查 `docs/deploy-guide.md`。

## 1. 打包前（Windows 构建机）

1. 拉最新 `main`，确认 `app/__init__.py` 版本号。
2. 跑 `deploy\build_setup.bat` 出 exe。
3. 打包后**不要**手动改安装目录里的任何文件。

## 2. 装机

1. 双击 `NovaPOS_Setup_x.x.x.exe`。
2. 只输 PostgreSQL 的 `postgres` 密码（4.11.4 起不再问管理员密码）。
3. 看到安装完成。

装完目录里应该有两个东西：

- `instance\setup_required` —— 强制客户首次打开进 Setup。
- `superadmin.txt` —— 救场账号 `superadmin` + 随机密码。

## 3. 交付给客户

1. 让他浏览器打开 `http://localhost:8000`。
2. 他在 Setup 页自己填用户名和密码（≥8 位）。
3. 提醒他：`superadmin.txt` 要收好，删了找不回。

## 4. 救场

客户忘了自己的密码：

1. 用 `superadmin.txt` 里的账号密码登录。
2. 进用户管理，给他改密码。

连 superadmin 也进不去：`POST /api/auth/reset-admin`，用 `.env` 里的 `TK_MASTER_PIN` + 新密码。

## 5. 升级

直接覆盖安装，`.env`、数据库、`license.json`、`backups`、`uploads` 都保留。安装器会先查库里有没有账号：有就跳过 Setup 标记，客户照常用原来的号登录；只有空库（全新装）才写标记。

## 6. 出事看哪里

- 服务起不来：`C:\NovaPOS\logs\service-stderr.log`、`backend.log`
- 装机器报错：`C:\NovaPOS\logs\post_install.log`
- 备份没跑：`backups\` 目录和计划任务 `NovaPOS-Backup`

## 7. 只在开发/演示机用的清库

```bash
.venv/bin/python scripts/factory_reset.py --hard
```

会清掉全部 54 张表（含税控）和上传/备份文件，然后回到“客户首装”状态。客户机永远不要跑这个。
