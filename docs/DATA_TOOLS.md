# DATA TOOLS — 开发机 / 发机前统一入口

最后核对：2026-12-08（对应 `scripts/dev` / `scripts/dev_data.py` / `scripts/dev_console.py`）

## 一句话

**Mac 开发机和发机前演示机统一用 `./scripts/dev`。** 图形界面双击根目录的 `NOVA DEV.command`，或执行 `./scripts/dev gui`，打开 `http://127.0.0.1:8765`。

旧入口 `scripts/db_data.py` 仍然保留，用于底层清库/检查；日常不再直接记它的长命令。

## 1. 安全边界

`scripts/dev` 和 `scripts/dev_data.py` 都会先检查 `TK_DATABASE_URL`：

- 只允许 `localhost` / `127.0.0.1` / SQLite。
- 指向远程库时直接拒绝，避免误清客户数据。
- `dev` 清库范围是 **全部业务表 + 全部税控表**，但保留：
  `adminuser`、`staffuser`、`system_settings`、`categories`、`units`。
- 不写 `instance/setup_required`，所以清完不用重新走首次 Setup。
- 税控文档全部是 **Mock**：`MOCK-DEMO` 终端、`mock` 驱动、发票/红字票/失败票/Z 报表都只用于 UI 演示，不会碰真机。

## 2. 命令总表

```bash
cd /Users/elias/tos-erp

./scripts/dev start          # 检查 PostgreSQL，启动 API 8000 + Vite 5173
./scripts/dev stop           # 只停本仓库的 API / Vite
./scripts/dev restart        # stop + start
./scripts/dev status         # 端口、/api/health、PID
./scripts/dev open           # 打开 http://127.0.0.1:5173
./scripts/dev gui            # 打开图形控制台 127.0.0.1:8765
./scripts/dev reset          # 清空业务 + 税控，保留账号/配置
./scripts/dev seed demo      # 清空并注入完整 demo（默认）
./scripts/dev fresh demo     # 同 seed；语义上更明确
./scripts/dev accounts       # 重置全部管理员/员工密码为 xxxxxxxx
```

`NOVA DEV.command` 是 `./scripts/dev gui` 的 Finder 双击包装。

### 账号密码

`reset` / `seed` / `fresh` **不会删除账号**，也不会改密码；这是为了避免清库后把自己锁在门外。需要统一密码时：

```bash
./scripts/dev accounts
# 默认重置为 xxxxxxxx

# 自定义密码（至少 8 位）
NOVA_DEV_ACCOUNT_PASSWORD='MiClave2026!' ./scripts/dev accounts
```

GUI 里在“演示数据”卡片底部输入统一密码，点“重置账号密码”。重置范围是全部 `AdminUser` + `StaffUser`，并把 `token_version` 加一，旧登录立即失效。

## 3. 图形控制台

`./scripts/dev gui` 启动一个只绑定 loopback 的本地 HTTP 服务，不依赖 Node/Python 第三方包：

- 状态卡：API 8000、Frontend 5173、PostgreSQL 5432、`/api/health`、当前库计数。
- 按钮：启动 / 停止 / 重启 / 打开 NOVA POS / 重建演示数据 / 仅注入 / 清空业务与税控。
- 账号：可输入统一密码后点“重置账号密码”，重置全部 `adminuser` + `staffuser`；不会删除业务数据。
- 进度：底层脚本通过 `@@STAGE@@` 行上报阶段，GUI 用 SSE 实时刷新进度条和日志。
- 破坏性动作（`fresh` / `seed` / `reset` / `accounts`）在浏览器里弹一次确认，写明会删什么、保留什么。
- 端口可用 `NOVA_DEV_CONSOLE_PORT=8766 ./scripts/dev gui` 覆盖。

## 4. Profile 规模

`./scripts/dev seed <profile>` 支持：

| Profile | 销售单 | 采购单 | SKU | 客户 | 用途 |
|---|---:|---:|---:|---:|---|
| `small` | 120 | 30 | 60（12 类 × 5） | 60 | 快速 UI 冒烟 |
| `demo` | 4,500 | 150 | 600（12 类 × 50） | 80 | **默认，开发/演示** |
| `standard` | 4,500 | 150 | 600 | 80 | `demo` 的兼容别名 |
| `huge` | 30,000 | 600 | 1,200（12 类 × 100） | 200 | 压力测试 |

旧的 `standard = 450.000 销售` 已废弃；`huge` 也不再是“比 standard 小”的倒置配置。生成周期固定为“今天往前 365 天”，委内瑞拉时区 UTC-4，随机种子固定。

## 5. 一次 seed 到底生成什么

### 5.1 核心业务（`seed_year_standard.py`）

- 商品、分类、单位、FMCG 价格/单位/钱包
- 客户、供应商、期初库存、Kardex 流水
- 销售单、销售行、收款分摊、客户欠款
- 采购单、收货、供应商付款分摊
- 报价单、挂单、费用、退款记录/退款行、价格调整日志、审计日志
- 现金班次（`cashregistersession`）

### 5.2 开发机补充（`seed_demo_extras.py`）

核心生成器不覆盖的模块在这里补齐：

| 模块 | 生成内容 |
|---|---|
| 现金日结 | 18 条 `cash_movements`（CASH_IN / CASH_OUT）+ 18 条 `cash_daily_settlements`（CONFIRMED / DRAFT） |
| 汇率 | 最近 7 天 `daily_exchange_rate`（kind=`bcv`） |
| 工资 | 10 个 `DEMO-001`…`DEMO-010` 员工、10 个薪资档案、18 个参数、8 个概念、3 个月周期（PAID / APPROVED / DRAFT）、30 张工资单、工资明细/组成、付款、预支、预支核销、福利台账、结算/结算付款、工资条发放、银行导出 |
| 税控 Mock | 1 个 `MOCK-DEMO` 终端、1 个工位绑定、1 个 Agent、2 张正发票、1 张全额红字票、1 张失败票、4 条税控事件、1 张 Z 报表 |

税控文档对应页面：

- `Facturación → Facturas`：2 张 `ISSUED` 正票；`F6` 打开历史卡片，可按日期/搜索筛选
- `Facturación → Facturas → Por facturar`：只读列出 `sales_channel=fiscal` 且 `billing_status=PENDING` 的订单；演示数据的核心订单不是 fiscal 渠道，默认可能为空，E2E 用 `createFiscalOrder` 临时造待开票单
- `Facturación → Notas de crédito`：1 张 `CREDIT_NOTE`，金额/行项目为负，引用原票
- `Facturación → Cierre Z → Fiscal`：1 张 `CLOSED` Z 报表

所有 Mock 文档都写了 `request_payload/response_payload`，并带 `mock=true` 语义。

## 6. 推荐流程

### 场景 A：日常重置成完整 demo

```bash
./scripts/dev status
./scripts/dev fresh demo
./scripts/dev open
```

或者双击 `NOVA DEV.command`，在 GUI 里选 `demo` → `Regenerar demo`。

### 场景 B：只快速看 UI

```bash
./scripts/dev fresh small
```

### 场景 C：只清空，不注入

```bash
./scripts/dev reset
```

清空后账号/配置还在，但业务和税控页面为空；下次可以 `./scripts/dev seed demo`。

### 场景 D：只跑底层生成器

```bash
.venv/bin/python -m scripts.db_data status
.venv/bin/python -m scripts.db_data clear --scope dev --yes
.venv/bin/python -m scripts.db_data seed --profile demo --yes
```

注意：`db_data.py seed` 只跑核心业务生成器，不补工资/税控/现金日结；完整 demo 请用 `./scripts/dev fresh demo`。

## 7. 验证

```bash
./scripts/dev status
.venv/bin/python scripts/dev_data.py status

# 全量后端测试
.venv/bin/python -m pytest -q

# 前端构建（脚本改动不影响，但发机前建议跑一次）
cd frontend && npm run build
```

GUI 的 `Resumen de datos` 会显示订单、SKU、客户、供应商、采购、报价、费用、班次、Kardex、员工、工资周期/工资单、税控文档/行数；任意一项为 0 就说明该模块没有数据。

## 8. 备份与破坏性操作

`dev reset` / `dev seed` 不删除 `backups/`、`uploads/` 文件，只清数据库行。执行前如需留底：

```bash
mkdir -p backups
PGPASSWORD="$(.venv/bin/python -c 'from app.database import engine; print(engine.url.password or "")')" \
  pg_dump -h 127.0.0.1 -U tos -d tos_erp -Fc \
  -f "backups/pre-dev-reseed-$(date +%Y%m%d-%H%M%S).dump"
```

`--scope hard` / `factory_reset.py` 仍保留，用于真正恢复首次 Setup；日常开发不要再混用。
