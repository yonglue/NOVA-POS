# TOS ERP 交付前 Checklist

## 供应商准备（交付前 1 周）
- [ ] Windows 机器上打包：pyinstaller build.spec --clean --noconfirm
- [ ] 下载 NSSM 2.24，取 win64/nssm.exe 放到 deploy/
- [ ] 下载 PostgreSQL 16 Windows 安装包
- [ ] 私钥双备份就位（iCloud + 第二介质），FileVault 已开
- [ ] issue_license.py 能在本机跑通签发（试签一份给测试机）

## 交付包组装
- [ ] dist/TOSERP/（约 300MB，5-6 个文件+_internal/）
- [ ] deploy/ 5 个文件（含 nssm.exe）
- [ ] docs/deploy-guide.md
- [ ] docs/delivery-checklist.md（本文件）
- [ ] 交付包拷到 U 盘，插上客户机试读一次

## 客户机装机（你在现场或远程）
- [ ] PG 16 已安装（superuser 密码客户记住）
- [ ] 交付包已复制到 C:\TOS-ERP-交付包\
- [ ] 管理员身份运行 install_all.bat 成功
- [ ] 服务 TOS-ERP-Backend 已注册（services.msc 可见）
- [ ] 计划任务 TOS-ERP-Backup 已注册（taskschd.msc 可见）
- [ ] 防火墙规则 TOS-ERP-8000 已加

## License 激活
- [ ] 客户跑 get_machine_id.ps1 拿到机器码
- [ ] 你签发 license.json 并发给客户
- [ ] 客户放到 C:\TOS-ERP\license.json
- [ ] net start TOS-ERP-Backend 成功
- [ ] http://localhost:8000 能打开

## 客户端连接（4 台）
- [ ] 主机 ipconfig 拿到局域网 IP
- [ ] 每台客户端浏览器访问 http://主机IP:8000 成功
- [ ] 客户端用管理员账号登录成功
- [ ] 客户端 POS 收银能开单

## 交付验收
- [ ] 客户看到机器码对应本机（License 生效）
- [ ] 客户成功开第一张 POS 单
- [ ] 客户看到备份文件生成（backups\ 目录有 .zip）
- [ ] 客户知道 3 件事：怎么重启服务、日志在哪、忘记密码找谁
- [ ] 联系方式留给客户
