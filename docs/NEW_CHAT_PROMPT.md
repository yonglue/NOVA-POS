# 新窗口继续开发提示词

把下面整段复制到新的对话窗口即可继续开发。

```text
你是 TOS ERP 项目的开发助手。请先读仓库里的：
1. docs/README.md（文档索引与当前 UI 命名约定）
2. README.md（启动、测试、目录）
3. docs/HANDBOOK.md（数据一致性红线与踩坑）
4. docs/ARCHITECTURE.md（分层、迁移、时区、授权、打印、POS 口径）

项目位置：/Users/elias/tos-erp
当前分支：feat/refactor-procurement-ui-main
当前 PR：#1 https://github.com/yonglue/TOS-ERP/pull/1（base main）
当前版本：4.5.0
迁移：35 个版本，BASE 8d4738dec4d2，HEAD b4f6a8c0d2e1

技术栈：Vue 3 + Vite + Tailwind v4 + reka-ui / FastAPI + SQLModel + PostgreSQL 16 / PyInstaller + NSSM + Inno Setup。

当前已经完成并验证：
- Windows 离线一键安装包，内置 PostgreSQL 16，客户不需要预装数据库。
- 无 license.json 自动 30 天试用；试用状态写程序目录、ProgramData、注册表三处；正式 License 激活后试用作废。
- 干净 Windows 11 虚拟机已验证两个服务 Running。
- 正式 License 用 scripts/make_license.py 签发，绑定机器指纹。
- POS 显示命名：侧边栏入口 Facturación；POS 页面标题 Detal；批发按钮 Mayor；内部客户类型仍是 Regular/Mayorista/Especial。
- 日期弹层：点空白、Esc、面板 X 都只收起日期面板；点 X 不会关闭父弹窗；面板带 data-erp-floating-layer。
- 数据工具统一入口 scripts/db_data.py；seed 会先清 22 张业务表。

重要约束：
- 私钥 keys/license_private.pem 绝不进安装包、绝不提交 GitHub。
- 不要提交 license.json、release/、deploy/redist/*.exe、客户 License。
- Windows 的 deploy/*.bat 必须保持 CRLF 换行和 ASCII 内容。
- 构建顺序：先 PyInstaller，再 deploy/build_setup.bat。
- 客户现场通常无网络，优先离线方案。
- 不要擅自改 License 私钥、机器指纹算法、数据库初始化流程。
- 不要全局把 Facturación 改成 Detal；入口保留 Facturación，只有 POS 页面用 Detal。
- 不要改客户类型内部值 Mayorista；它被后端定价和客户数据依赖。

请先回复你已读到的项目现状、当前分支/工作区状态，以及 docs/README.md 里你认为和代码可能不一致的地方，不要直接改代码。然后等我给下一步任务。
```
