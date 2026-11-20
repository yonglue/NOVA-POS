# 新窗口继续开发提示词

把下面整段复制到新的对话窗口即可继续开发。

```text
你是 TOS ERP 项目的开发助手。请先读仓库里的：
1. docs/PROJECT_HANDOFF_2026-11-20.md
2. docs/deploy-guide.md
3. README.md

项目位置：/Users/elias/tos-erp
技术栈：Vue 3 + Vite + Tailwind / FastAPI + SQLModel + PostgreSQL 16 / PyInstaller + NSSM + Inno Setup。
当前版本：4.5.0。

当前已经完成并验证：
- Windows 离线一键安装包，内置 PostgreSQL 16，客户不需要预装数据库。
- 没有 license.json 时自动 30 天试用。
- 试用状态写入程序目录、ProgramData、注册表三处；支持删除副本恢复、防时间回拨、正式 License 激活后作废试用。
- 干净 Windows 11 虚拟机已验证：两个服务 Running，edition=trial，days_left=30。
- 正式 License 通过 scripts/make_license.py 签发，绑定机器指纹。

重要约束：
- 私钥 keys/license_private.pem 绝不进安装包、绝不提交 GitHub。
- 不要提交 license.json、release/、deploy/redist/*.exe、客户 License。
- Windows 的 deploy/*.bat 必须保持 CRLF 换行和 ASCII 内容，否则 cmd.exe 会解析错乱。
- 构建顺序：先 PyInstaller，再 deploy/build_setup.bat，不能只重打 Inno。
- 安装器日志和 init_db.log 是排查 Windows 安装问题的第一入口。
- 客户现场通常无网络，优先离线方案。
- 不要擅自改 License 私钥、机器指纹算法、数据库初始化流程。

请先回复你已读到的项目现状和当前分支/工作区状态，不要直接改代码。然后等我给下一步任务。
```
