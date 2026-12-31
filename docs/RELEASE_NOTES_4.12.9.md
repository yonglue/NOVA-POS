# NOVA POS 发布说明：4.12.9

> 更新日期：2026-12-31
> 版本基准：`app/__init__.py`、`frontend/package.json`、`frontend/package-lock.json` 均为 `4.12.9`；`frontend/public/sw.js` 为 `CACHE_VERSION = 'v4.12.9-r9'`。
> 状态：**最新草稿构建 `v4.12.9-build.54`（2026-12-31，目标提交 `eb6b7abb`，安装包 432,712,231 bytes / SHA256 `7A92043A71EA642F8FF0C6D5D1C57D98A12194758EB0E1DC7F606C22EE281351`）已生成，包含 2026-12-30/31 全部合并与收口改动；正式发布前仍需完成交互式全新安装、真实热敏出纸与正式 Release 自动更新链路验收**（步骤见 `docs/WINDOWS_INSTALL_ACCEPTANCE.md`）。
> 注意：旧草稿 `v4.12.9-build.48`（目标 `ea5fef6f`）不包含 2026-12-30/31 合并与收口改动，**不可作为本批最终交付包**；后续验收与发布以 `v4.12.9-build.54` 为准。

## 升级路径（重要）

- **4.12.8 及更早版本第一次必须手动安装 `NovaPOS_Setup_4.12.9.exe` 覆盖升级**，旧版本身没有应用内更新功能。
- 装到 4.12.9 后，后续版本可在「设置 → Sistema → Actualizaciones」内检查、下载、校验并静默安装。
- 覆盖安装会保留 `.env`、`license.json`、`backup_key`、`logs`、`backups`、`uploads` 与救援密码，并自动生成 `backups\pre-upgrade-*` 数据库快照。
- 当前安装包支持 **Windows 10/11 x64**；Windows 7 不在现有 Python 3.12 + PostgreSQL 16 + WebView2 安装包支持范围内。

## 重点更新

### Windows 交付与自动更新
- 新增应用内自动更新：检查正式 Release、后台下载 `NovaPOS_Setup_<版本>.exe`、SHA256 校验、进度状态机、`schtasks` SYSTEM 静默升级、打印角色（host/client/none）自动保留、更新审计。
- 新增无人值守安装参数：`/PGPASSWORD=`、`/ROLE=host|client|none`、`/PRINTHOST=`、`/DIR=`；缺参数在安装前失败并写入日志。
- 打包流水线补强：版本号单一来源与 CI 强制一致性校验、PostgreSQL 16 离线安装、WebView2 引导兜底、print-agent 载荷、可选 Authenticode 签名钩子、`SHA256SUMS.txt`、诊断包。
- 新增 `scripts/bump_version.py`：一键同步 7 处版本位置；推送 `v4.*` tag 自动构建并发布正式 Release，手动触发只生成 Draft。
- 升级保留救援密码；`post_install.bat` 写入受 ACL 保护的 `instance\pg_super.txt`（仅 Administrators + SYSTEM 可读）供后续自动更新使用。

### 打印与模板
- 打印格式编辑器大幅重构：拆分面板与预览桥接、支持撤销/重做、拖拽列宽、自由排版（A4/A5/Letter/标签）、多页分页与溢出提示、画布缩放/平移、套打偏移校准、内置预设库。
- 新增整店打印模板包导出/导入与复核校验。
- 修复 58mm 回落、金额兜底、标签开关、iframe 清理、小票折扣展示与非税控文案清理。
- 虚拟机验收修复：桌面端与安装器 WebView2 检测注册表 GUID 写错导致误判「未安装」并重复拉起引导程序；`post_install.bat` / `install_all.bat` 的 `icacls` 改用 SID（`*S-1-5-32-544` / `*S-1-5-18`），修复西语等本地化 Windows 下 `superadmin.txt`、`.env`、`pg_super.txt` ACL 未收紧；修复 `/PRINTHOST=` 参数解析少截一位导致分机静默安装必失败；打印代理 PowerShell 脚本统一 UTF-8 BOM 避免中文注释在 PowerShell 5.1 下语法报错；客户端缺少 `Generic / Text Only` 驱动时沿用已有同名队列驱动；打印代理启动后等待 8899/中继端口就绪再跑自检；每轮安装重置打印角色/自检日志避免旧错误混入摘要。

### POS、业务与安全修复
- POS 开班弹窗支持直接认领钱箱。
- 修复离线结账成功后支付面板未关闭、分摊未清空、客户名被清空的问题，并补回归测试。
- 修复报价单打印 `copies` NameError、非有限汇率/金额校验、分页上限、附件与 Logo 魔数校验。
- 安全修复：阻断跨表重名提权、强制建号密码长度、补齐 PIN 失败与权限审计、税控代理注册限流、作废审计与恢复顺序修正。

### 发版前优化与口径拍板（2026-12-29）
- 客户页三页签布局打磨、应收工具条 1024 宽自动换行不再横向溢出、Chart 移除未使用 `TitleComponent`、生产依赖 `npm audit` 0 漏洞。
- **已关班次签字冻结**：关班时写入展示快照（汇总、范围、应收、差额），已关班次详情、日结与打印回读快照，关班后补单不再让数字漂移；审计页仍同时显示签账、重算与实盘三栏。
- **金额文案委内瑞拉格式**：接口提示与审计详情中的人读金额统一为 `1.234,56`；CSV/XLSX 导出、PDF/税控与打印模板保持原格式。
- **审计详情多语言**：审计日志改存西语源模板 + 参数，界面按中/英/西当前语言渲染（开发阶段不兼容旧数据，旧行回退原文）。

### 前端工程质量
- 接入 ESLint、`@tanstack/vue-query`、OpenAPI TypeScript 类型与 `typecheck`。
- 清理 `vue/no-mutating-props`（40 处）并升为 error；移除 `BaseInput` 的 `new Function`，替换为安全算术解析器。
- 23 个原生表格迁移到 `BaseTable`；拆分设置、采购、收银、批发、工资、审计、报表、App 等超大文件，并补齐 composable 单测。
- 当前校验基线：前端单测 131 文件 / 550 用例通过（2026-12-31），E2E smoke 18 用例通过。

### 稳定性与性能收口（2026-12-31）
- **图表轻量替换**：移除 ECharts，改为项目内轻量 SVG 折线面积图、财务趋势柱线图与支付占比环形图；总 JS 1254.3→1079.8 KB，移除 `vendor-echarts` 分块与依赖。
- **支付配置事务边界**：默认支付方式初始化改为 `ON CONFLICT` 幂等补齐且不在调用方业务事务内 `commit`；内置 Cashea 渠道增加 `builtin_key` 唯一约束与去重迁移（Alembic head `d2f4a6b8c0e1`），冷库并发首次初始化只保留一条记录；IGTF 开关读取用 savepoint 隔离异常，不再回滚外层收银/订单事务。
- **前端加载与预缓存**：Service Worker 预缓存排除 Pos 子弹层、打印模板编辑器与财税收银子块，预缓存 756.2→674.4 KB（191→179 文件），预算封顶 700 KB 并增加懒加载资源泄漏门禁；`FiscalCashierView` 的票据队列组件改为异步加载。
- **验收记录**：GitHub Actions CI 与 E2E 均通过（`a9e75b12`）；本地旧库副本从 `f7e6d5c4b3a2` 升级到 `d2f4a6b8c0e1` 通过且 `alembic check` 无漂移；副本启动健康检查、支付渠道/支付方式读取及一笔 `Cash_USD` 收银下单冒烟通过（演练库已清理，开发库未改动）。

## 构建与验收状态

- [x] 触发 `windows-build.yml` 生成 Draft：最新 `v4.12.9-build.54`（2026-12-31，目标 `eb6b7abb`，安装包 432,712,231 bytes / SHA256 `7A92043A71EA642F8FF0C6D5D1C57D98A12194758EB0E1DC7F606C22EE281351`）；旧 `v4.12.9-build.48`（2026-12-28，目标 `ea5fef6f`，431,815,172 bytes / SHA256 `3AFE4E354D67DE47D0E1D4399496C1BBA7C3EBA73174D139FE2CB0F33813A500`）仅作历史记录；虚拟机验收所用 `v4.12.9-build.46`（431,836,887 bytes / SHA256 `4cb0bde7d9243fca1209e7ec9248bc5d0f6eaba3fe7df1ff69ea097674afccbb`）
- [ ] 确认是否配置 `WIN_CERT_PFX_BASE64` / `WIN_CERT_PASSWORD`（未配置会有 SmartScreen 提示）
- [ ] Windows 10/11 真机完成 `docs/WINDOWS_INSTALL_ACCEPTANCE.md` 第 1–11 节（虚拟机已完成 4.12.8 → 4.12.9 静默升级、ACL、桌面启动与登录、host/client 角色安装与二次升级保留、打印链路自检；交互式全新安装、真实热敏出纸与正式 Release 自动更新链路待测）
- [ ] 回填真机验收结果
- [ ] 确认无误后推送 `v4.12.9` tag 转为正式 Release
