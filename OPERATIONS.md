# OPERATIONS — 交付、装机、运维指南

## Windows 部署与现场运维要点
1. **开机服务打架**：Inno Setup 脚本中必须执行 `sc config TOS-Postgres start= delayed-auto` 并配置崩溃自动重启[cite: 3, 9]。
2. **装机步骤**：安装 PG16（UTF8）→ 复制到 `C:\TOS-ERP-交付包\` → 管理员运行 `deploy\install_all.bat`[cite: 9]。
3. **License 签发**：运行 `scripts/get_machine_id.ps1` 收集机器码，签发后放置于 `C:\TOS-ERP\license.json`[cite: 9]。
