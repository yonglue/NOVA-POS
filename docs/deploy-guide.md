# TOS ERP 交付部署手册

版本 v1.0 - 2026-11 - 首台客户交付

## 一、交付物清单

客户机要求的文件（放在同一个文件夹，例如 U 盘根目录）：

  TOS-ERP-交付包/
    dist/TOSERP/          Windows 打包产物（约 300MB）
    deploy/               部署脚本目录
    license.json          供应商签发后放入
    docs/deploy-guide.md  本文件

## 二、交付前供应商要做的 5 件事

### 1. Windows 机器上打 exe

必须在 Windows 上打包（Mac 打出来的 exe 是 Mach-O，Windows 跑不了）。

  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\pip install pyinstaller
  cd frontend && npm run build && cd ..
  .venv\Scripts\pyinstaller build.spec --clean --noconfirm

产物在 dist\TOSERP\ 目录，约 300MB。

### 2. 下载 NSSM 2.24

见 deploy/nssm_setup.md。只取 win64/nssm.exe，放到 deploy/ 目录。

### 3. 准备 PG 16 安装包

从 https://www.postgresql.org/download/windows/ 下载 PostgreSQL 16.x。

安装时记住 superuser 密码，install_all.bat 会要求输入。

### 4. 组装交付包

把 dist/、deploy/（含 nssm.exe）、docs/ 复制到 U 盘，命名如 TOS-ERP-交付包/。

### 5. 准备 License 签发流程

见下面「四、License 申请流程」。

## 三、客户机装机步骤

### 步骤 1：安装 PostgreSQL 16

1. 双击 PG 安装包
2. 安装路径默认 C:\Program Files\PostgreSQL\16\
3. 端口默认 5432
4. superuser 密码：设一个强密码并记住
5. 编码选 UTF8
6. 安装完成后不用打开 pgAdmin

### 步骤 2：复制交付包到客户机

把 U 盘里的 TOS-ERP-交付包/ 复制到 C:\TOS-ERP-交付包\。
路径不要有中文和空格。

### 步骤 3：运行一键部署

1. 右键 C:\TOS-ERP-交付包\deploy\install_all.bat，选择「以管理员身份运行」
2. 按提示输入管理员密码（至少 8 位，字母加数字，不要用特殊符号）
3. 输入 PostgreSQL superuser 密码
4. 等待约 2 分钟
5. 看到 TOS ERP INSTALLATION COMPLETE 说明部署完成

### 步骤 4：首次启动会因缺 License 停下

这是正常流程。首次装完没有 License 服务不会启动，需走「四、License 申请流程」。

## 四、License 申请流程

### 客户侧：生成机器码

1. 打开 PowerShell（不需要管理员）
2. 执行：

  powershell -ExecutionPolicy Bypass -File "C:\TOS-ERP\scripts\get_machine_id.ps1"

3. 输出示例：

  机器码: 98EE359E9DBBFCF6
  采集源: machine_guid, baseboard, cpu

4. 把「机器码」16 位字符串发给供应商（微信、邮件、WhatsApp 均可）

### 供应商侧：签发 License

在 Mac（或装有私钥的机器）上执行：

  cd ~/tos-erp
  python scripts/issue_license.py \
    --machine-id 98EE359E9DBBFCF6 \
    --customer "Caracas 日杂批发" \
    --expires 2027-11-08 \
    --out licenses/caracas_2026.license.json

生成后把 licenses/caracas_2026.license.json 发给客户。

### 客户侧：放置 License 并启动

1. 把收到的 license.json 重命名为 license.json，放到 C:\TOS-ERP\license.json
2. 启动服务：

  net start TOS-ERP-Backend

3. 浏览器访问 http://localhost:8000

### 其他 4 台客户端

局域网内 4 台客户端不需要安装任何东西，只需浏览器访问：

  http://主机IP:8000

主机 IP 查询（在主机上执行）：ipconfig，看「IPv4 地址」，例如 192.168.1.100。
客户端访问 http://192.168.1.100:8000 即可。

推荐用 Chrome 或 Edge。首次访问后加入收藏夹。

## 五、日常运维

### 服务管理

Windows 服务名：TOS-ERP-Backend（开机自启）

启动服务：net start TOS-ERP-Backend
停止服务：net stop TOS-ERP-Backend
查看状态：sc query TOS-ERP-Backend

也可以在「服务」管理器（services.msc）里图形化操作。

### 备份位置

1. 内部备份（程序每天 0 点自动）：C:\TOS-ERP\backups\
2. 外部备份（计划任务每天 3 点）：C:\TOS-ERP\backups\tos_erp_YYYYMMDD_HHMMSS.zip

两者都会保留最近 30 天。手动备份：在系统内点「备份管理」菜单。

### 日志位置

服务日志：C:\TOS-ERP\logs\backend.log
NSSM 日志：C:\TOS-ERP\logs\service-stdout.log 和 service-stderr.log
备份日志：C:\TOS-ERP\logs\backup.log

遇到问题时，把这 3 个日志打包发给供应商。

## 六、常见问题

### Q1：服务启动失败，日志显示「License 文件不存在」

正常流程。请走「四、License 申请流程」。拿到 license.json 放到 C:\TOS-ERP\ 后重启服务。

### Q2：服务启动失败，日志显示「License 签名无效」

license.json 损坏或不是本产品签发。请联系供应商重新签发。

### Q3：客户端访问 http://主机IP:8000 打不开

1. 在主机上先试 http://localhost:8000 确认服务本身正常
2. 检查防火墙：主机上执行 netsh advfirewall firewall show rule name="TOS-ERP-8000"
3. 客户端和主机必须在同一个局域网（同一路由器下）
4. 主机 IP 变了（重启路由器可能变）：重新 ipconfig 查

### Q4：忘记管理员密码

联系供应商重置。需提供 license_id（在 C:\TOS-ERP\license.json 里）。

### Q5：备份任务没跑

打开「任务计划程序」，找 TOS-ERP-Backup，右键「运行」测试。
若报错，检查 C:\TOS-ERP\logs\backup.log。

## 七、卸载

### 保留数据（重装/换机）

1. 管理员身份运行 deploy\uninstall_service.bat
2. 删除计划任务：schtasks /Delete /TN "TOS-ERP-Backup" /F
3. C:\TOS-ERP\ 目录保留，里面所有数据都在

### 完全卸载（不再使用）

1. 执行上面「保留数据」的第 1、2 步
2. 备份 C:\TOS-ERP\backups\ 目录（重要！）
3. 删除 C:\TOS-ERP\ 目录
4. 卸载 PostgreSQL 16
5. 删除防火墙规则：netsh advfirewall firewall delete rule name="TOS-ERP-8000"

## 八、联系支持

供应商：[填你的联系方式]
License ID：在 C:\TOS-ERP\license.json 里，以 license_id 字段为准
