# TOS ERP — 多行业进销存 / 报价 / POS 系统

委内瑞拉多行业商品管理系统：库存、客户挂账、采购收货、报价单 PDF、POS 收银、BCV 汇率、审计日志。

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | FastAPI + SQLModel (SQLAlchemy) + PostgreSQL |
| 前端 | Vue 3 + Vite + Tailwind + Element Plus |
| PDF | ReportLab（中文用 华文细黑 STHeiti） |

## 目录结构

```
.
├── app/                  # 后端应用包（所有业务代码）
│   ├── main.py           #   FastAPI 实例、lifespan、CORS、路由注册
│   ├── config.py         #   路径与常量（全部基于项目根绝对路径）
│   ├── database.py       #   唯一引擎 / Session / get_session
│   ├── models.py         #   全部数据表（统一 SQLModel，含原 models.py 迁移过来的表）
│   ├── schemas.py        #   请求体 Pydantic 模型
│   ├── security.py       #   密码哈希与 JWT 令牌（标准库实现，无额外依赖）
│   ├── deps.py           #   鉴权依赖 get_current_actor / require_admin
│   ├── services/         #   可复用业务能力（审计日志 / BCV 汇率 / PDF）
│   └── routers/          #   按业务域拆分的路由（10 个模块，43 个端点）
├── main.py               # 兼容入口 + uvicorn 启动
├── tests/                # 测试套件（46 个测试文件，pytest）
├── frontend/             # Vue 3 前端
│   ├── .env.development  #   VITE_API_BASE（开发指向 localhost:8000）
│   ├── .env.production   #   留空 = 与后端同源
│   └── src/
│       ├── utils/api.js      #   统一请求层：地址注入 + Bearer 令牌 + 401 处理
│       ├── composables/      #   useAuth / useNotifications / useInventory /
│       │                     #   usePosCart / useClock / useGallery / useI18n
│       └── components/       #   视图组件 + 可复用弹窗（ConfirmDialog 等）
├── uploads/              # 商品图片 + 生成的报价单 PDF（不进版本库）
├── backups/              # 本地数据库备份归档（不进版本库）
├── (数据库)           # PostgreSQL 由 Homebrew 管理，连接串见 .env 的 TK_DATABASE_URL
├── alembic/           # 数据库迁移脚本
├── alembic.ini         # Alembic 配置
├── scripts/            # 运维脚本（ops/ 含 generate_key、make_license 等）
├── deploy/             # 部署配置（Dockerfile、nginx 等）
├── docs/               # 项目文档
├── assets/             # 图标、字体等资源
└── .jwt_secret        # 自动生成的 JWT 密钥（0600，不进版本库）
```

## 启动

> ⚠️ **首次启动必须做的事**：新数据库启动后**不会自动创建 admin**。
> `app/config.py` 在未设 `TK_ADMIN_PASSWORD` 环境变量时会生成**随机管理员密码**
> （`secrets.token_urlsafe(16)`，仅本次进程有效、不落盘）。首次登录前请：
>
> - **推荐**：启动后访问 `/api/auth/setup` 通过首次 setup 接口设置
> - **或**：执行 `python scripts/set_admin_password.py` 按提示设置
>
> README 下方旧文本中提到的**旧硬编码默认密码**是重构前的过时值，现已不存在；
> 请以 `/api/auth/setup` 或 `scripts/set_admin_password.py` 为准。

```bash
# 1. 后端
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # 首次运行：填入真实密钥（见下方「环境变量」）
.venv/bin/uvicorn app.main:app --reload --port 8000
#   API 文档: http://localhost:8000/docs

# 2. 前端（另开一个终端）
cd frontend
npm install
cp .env.development .env.development.local   # 如需覆盖后端地址
npm run dev            # 开发: http://localhost:5173
npm run build          # 生产: 产物在 frontend/dist
```

## 环境变量

`app/config.py` 内置了一个标准库实现的 `.env` 加载器（**不依赖 python-dotenv**，
因此启动命令不需要 `uvicorn --env-file`）。优先级为：**真实环境变量 > `.env` > 代码默认值**。

| 变量 | 说明 | 默认值 |
|---|---|---|
| `TK_DATABASE_URL` | PostgreSQL 连接串，**必填** | 无（未配置启动 raise） |
| `TK_JWT_SECRET` | 访问令牌签名密钥；未配置时自动生成并写入 `.jwt_secret`（0600） | 自动生成 |
| `TK_TOKEN_TTL_MINUTES` | 令牌有效期（分钟） | `720` |
| `TK_MASTER_PIN` | 管理员密码重置密钥 | `TK-PIN-2026` |
| `TK_ADMIN_USER` / `TK_ADMIN_PASSWORD` | 管理员账号；`TK_ADMIN_PASSWORD` **未设置时启动生成随机值、不落盘**，需通过 `/api/auth/setup` 或 `scripts/set_admin_password.py` 显式设置 | `admin` / **随机生成** |
| `TK_CORS_ORIGINS` | 允许跨域的前端来源，逗号分隔 | `http://localhost:5173,http://127.0.0.1:5173` |
| `TK_PUBLIC_BASE_URL` | 报价单 PDF 下载地址前缀 | `http://localhost:8000` |

## 鉴权

登录 `POST /api/auth/login` 返回 `access_token`，之后请求带 `Authorization: Bearer <token>`。

```bash
# 需先设置 $TK_ADMIN_PASSWORD（如通过 scripts/set_admin_password.py）
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"admin\",\"password\":\"$TK_ADMIN_PASSWORD\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl http://localhost:8000/api/staff -H "Authorization: Bearer $TOKEN"
```

- 密码使用 **scrypt**（每用户独立随机盐）；迁移前遗留的无盐 SHA-256 哈希仍可登录，
  并在登录成功那一刻**自动就地升级**为 scrypt。
- 令牌为 HMAC-SHA256 签名的 HS256 JWT，密钥由 `TK_JWT_SECRET` 提供。

## 前端构建与体积

业务页签全部走 `defineAsyncComponent` 按需加载，各自切分为独立 chunk。

| | 优化前 | 优化后 |
|---|---|---|
| 首屏 JS + CSS | 1707 kB（gzip 454 kB） | **206 kB（gzip 64 kB）** |
| CSS | 411.9 kB | 51.4 kB |
| 全部 JS 合计 | 1295 kB（单 chunk） | 240 kB（19 个 chunk） |

两处主要优化：

1. **移除 Element Plus**：模板中并无任何 `el-*` 组件或 `ElMessage` 调用，
   唯一实际使用的是全局注册的图标（`Sidebar.vue` 的 `<Cpu>`，未 import 而靠全局解析）。
   改为从 `lucide-vue-next` 显式导入后，整个依赖可安全删除。
   > ⚠️ 教训：全局注册的组件会被裸标签隐式引用，grep `el-` 查不出来。
   > 排查方式：找出模板里用了 PascalCase 标签但本文件未 import 的组件。
2. **页签级代码分割**：11 个业务页签改为 `defineAsyncComponent`，
   首屏只加载仪表盘，其余页签在点击时才下载。

### ⚠️ `.env.production` 需要同源反向代理

`frontend/.env.production` 里 `VITE_API_BASE` 为空 → 前端向后端发**同源**请求。
因此生产部署必须由 Nginx 等把 `/api` 与 `/uploads` 反代到后端，例如：

```nginx
location /api/     { proxy_pass http://127.0.0.1:8000; }
location /uploads/ { proxy_pass http://127.0.0.1:8000; }
location /         { root /path/to/frontend/dist; try_files $uri /index.html; }
```

若前后端不同源，则必须同时设置 `VITE_API_BASE` **和** 后端 `TK_CORS_ORIGINS`
（否则会被 CORS 白名单拒绝——这是预期行为，`vite preview` 默认端口 4173 不在白名单内）。

## 默认账号

| 项 | 值 |
|---|---|
| 管理员 | `admin` / **通过 `/api/auth/setup` 或 `scripts/set_admin_password.py` 设置** |
| 重置密钥 | **随机生成**（`app/config.py:71` `_rand_pin`）；生产须在 `.env` 显式设置 `TK_MASTER_PIN` |

> ⚠️ 以上仅为代码默认值，公网部署前务必通过环境变量替换。

> ⚠️ 以上为代码内硬编码的默认凭据，公网部署前必须修改（见"安全待办"）。

## 数据库与备份

- 数据库为 **PostgreSQL**，连接串由 `TK_DATABASE_URL` 提供（如
  `postgresql+psycopg://user:pass@localhost:5432/tos_erp`）。
  **未配置时启动直接 raise**，不再静默回退 SQLite。
- 表结构由 Alembic 管理：`alembic upgrade head`。
- 运行中下载备份：`GET /api/backup/download` —— 后端调用 `pg_dump`
  生成快照到 `backups/backup_YYYYMMDD_HHMMSS.sql` 后返回该文件。
- 手工备份：`pg_dump -f backups/manual_$(date +%F).sql "$TK_DATABASE_URL"`。

## 不进版本库的资源

| 路径 | 原因 | 说明 |
|---|---|---|
| `STHeiti Light.ttc` | 55MB 二进制字体 | PDF 中文渲染依赖，缺失时中文报价单会报字体异常。换机器需手工拷贝；如需入库：`git add -f "STHeiti Light.ttc"` |
| `*.db` | 运行期数据 | 用 `backups/` 或备份接口 |
| `uploads/` | 用户上传内容 | 商品图片与生成的 PDF |
| `backups/` | 本地归档 | 含重构前的数据库快照 |

## 安全状态

已处理：

1. ✅ 鉴权改为 **JWT（HS256）Bearer 令牌**，废弃可伪造的 `X-Username` / `X-Role` 请求头。
   伪造头访问受保护接口一律返回 401。
2. ✅ 密码哈希由无盐 SHA-256 升级为 **scrypt**；存量哈希在登录成功时自动就地升级。
3. ✅ `TK-PIN-2026` 与默认密码改为环境变量可覆盖，并提供 `.env.example`。
4. ✅ CORS 由 `allow_origins=["*"]` 收敛为 `TK_CORS_ORIGINS` 白名单。
5. ✅ **JWT 密钥不再有可预测默认值**：未配置 `TK_JWT_SECRET` 时自动生成随机密钥并
   写入 `.jwt_secret`（0600，已 gitignore），重启复用。
6. ✅ **启动安全自检**：仍在用出厂弱默认值会打印醒目告警；
   `TK_STRICT_SECURITY=1` 时**直接拒绝启动**。
7. ✅ **管理员密码可轮换**：`scripts/set_admin_password.py`（带强度校验）；
   若 `.env` 配了 `TK_ADMIN_PASSWORD` 而库中 admin 仍为空密码（出厂态），启动时自动替换。
8. ✅ **登录/重置接口防爆破限流**：滑动窗口 + 锁定，超限返回 429 与 `Retry-After`。

本次迭代已处理：

9. ✅ **限流后端可插拔**：默认 `memory`（单 worker 行为不变），
   多 worker / 多副本设 `TK_RATELIMIT_BACKEND=redis` + `TK_REDIS_URL`，
   状态放共享 Redis。显式选 redis 但连不上会**启动失败**，不静默降级。
10. ✅ **令牌可主动吊销**：`adminuser` / `staffuser` 各加 `token_version`，
    JWT 含 `tv`；改密码 / 重置 / setup 时自增 → 旧 token 立刻 401。
    旧 token 无 `tv` 字段按 0 处理，切换对现有会话透明。

仍待处理：

1. ⚠️ `redis` 后端依赖 `pip install redis`（内存后端仍零依赖）；
   按需安装而非默认。
2. ⚠️ `token_version` 只拦「改密码」触发的吊销；如需「立即全员登出」，
   仍应更换 `TK_JWT_SECRET` 或删除 `.jwt_secret`。

### 凭据管理速查

```bash
# 生成强随机值
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))"

# 改管理员（或店员）密码
.venv/bin/python scripts/set_admin_password.py
.venv/bin/python scripts/set_admin_password.py --username cashier_juan

# 让所有已签发令牌立刻失效
rm -f .jwt_secret   # 或在 .env 换一个 TK_JWT_SECRET，然后重启
```

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `TK_JWT_SECRET` | 自动生成 | 令牌签名密钥；多实例必须共享同一值 |
| `TK_MASTER_PIN` | 弱默认值 ⚠️ | 重置管理员密码的密钥 |
| `TK_ADMIN_PASSWORD` | 未设置→随机生成 | 仅用于初始化；未设置时启动生成随机值不落盘；库中 admin 为空密码时会自动替换 |
| `TK_STRICT_SECURITY` | 空 | `1` = 检出弱默认凭据就拒绝启动 |
| `TK_LOGIN_MAX_ATTEMPTS` | `5` | 窗口内允许的失败次数 |
| `TK_LOGIN_WINDOW_SECONDS` | `300` | 失败计数窗口 |
| `TK_LOGIN_LOCKOUT_SECONDS` | `900` | 超限后的锁定时长 |
| `TK_TRUST_PROXY` | 空 | 在反代后面设 `1`，限流才按 `X-Forwarded-For` 取真实 IP |

> ⚠️ `TK_TRUST_PROXY` 直连暴露时**必须留空**，否则攻击者可伪造 `X-Forwarded-For`
> 把头换掉从而绕过限流。

## 并发安全

**库存扣减必须使用原子条件更新**，不能用 `select(...).with_for_update()`：

```python
# ❌ 错误：SQLite 不支持 SELECT ... FOR UPDATE，with_for_update() 被静默忽略，
#    "先读库存再写库存"之间存在竞态 → 并发超卖
part = session.exec(select(AutoPart).where(...).with_for_update()).first()
if part.stock < qty: raise ...
part.stock -= qty

# ✅ 正确：原子条件更新 + 校验影响行数
result = session.exec(
    update(AutoPart)
    .where(AutoPart.oem == oem, AutoPart.stock >= qty)
    .values(stock=AutoPart.stock - qty)
)
if result.rowcount == 0:
    session.rollback()
    raise HTTPException(status_code=400, detail="库存不足")
```

已按此修复 `app/routers/quotations.py`（开单出库）与 `app/routers/pos.py`（POS 收银）。

**另一个并发/一致性陷阱**：`app/services/audit.py` 的 `log_action()` 内部会 `session.commit()`。
因此**绝不能在多步写操作的循环中调用它** —— 它会把前面几步提前提交，导致后续步骤失败时
无法整体回滚。

`/api/quotations/generate` 曾因此出现"拒单但已扣库存"：一单两件，第二件库存不足返回 400，
第一件的库存却已被 `log_action` 提交。修法是：循环内只做扣减并记录明细，等**所有校验
（含挂账信用额度）都通过后**才统一落审计日志。

## 测试与 CI

项目拥有完善的自动化测试与持续集成流水线：

### 后端单元与集成测试

本地默认跑临时 SQLite（快），CI 上以 **PostgreSQL 为准**：

```bash
pytest                                        # SQLite（本地快速反馈）
TEST_DB_URL=postgresql+psycopg://... pytest   # 真实 PostgreSQL（CI 权威）
```

`TEST_DB_URL` 必须指向**专用测试库**——用例会在每个测试前后 `drop_all` 重建表结构。
`tests/test_env_contract.py` 会断言"确实跑在预期方言上"，防止设了 `TEST_DB_URL` 却静默回退 SQLite。

当前 **127 passed / 3 skipped**，覆盖率 **63%+**。
重点覆盖：财务算法（Dashboard/Analytics）、鉴权链路（JWT 撤单/脱敏）、POS 结账、并发扣库存/销账、
迁移链（`tests/test_migrations.py`）、库存台账结余（`tests/test_inventory_ledger.py`）。

### 迁移与 Schema 漂移

CI 会先 `alembic upgrade head` 再跑 `alembic check`：任何"模型改了但没写迁移"都会直接失败。
历史迁移曾被整体移到 `alembic/versions.bak/`（2026-11 已删除，见下）。若某个库的
`alembic_version` 还停在旧链，启动时会给出可操作提示（见 `app/db_migrate.py` 的
`assert_known_revision`），按提示 `alembic stamp <baseline>` 即可。

**旧链唯一需要记住的一个坑**：旧链里曾有 `revision 2a213f4f4a7e` 的迁移文件在仓库中
丢失（git 历史也无记录），当时用 `2a213f4f4a7e_stub.py`（空 upgrade）补链条完整性，
以让 `alembic upgrade head` 不再因 missing revision 中断。若你手上的老库停在
`2a213f4f4a7e` **之前**的版本（`6e5a743c6889` 及更早），需要从 git 备份或运维归档里
找回该迁移的真实内容，不能只靠 stamp 越过——stub 只是让链条能走通，不代表它该做的
schema 变更已经做过。

### 前端 E2E 测试
使用 `Playwright`，包含 **35 个** 核心业务流用例。
覆盖：POS 收银闭环、打印预览、离线入队、移动端手势、客户还款/对账单、深色模式等。

### 数据库灾备演练 (DBA Drill)
项目内置了严苛的灾备恢复测试脚本（`scripts/drill_backup_restore.py`）。
该脚本会自动执行：插入标记数据 → `pg_dump` 备份 → 销毁数据库表 → `psql` 恢复 → 校验数据一致性。
这确保了在任何灾难场景下，导出的 `.sql` 备份文件都是100%可靠、可恢复的。

### GitHub Actions CI
每次推送到 `main` 分支会自动触发：
- `.github/workflows/ci.yml`：PostgreSQL 迁移链 + 漂移检查 → **灾备恢复演练** → SQLite 冒烟 → **PostgreSQL 全量 + 覆盖率** → 前端 build 与产物大小检查。
- `.github/workflows/e2e.yml`：自动拉起 PG + Redis + 后端服务，运行完整的 Playwright E2E 套件。

> 测试套件使用独立的**文件型** SQLite 测试库，以下说明仍然有效：

`tests/` 使用独立的**文件型** SQLite 测试库（`_test_erp.db`，已 gitignore）：

- 不能用内存库 + `StaticPool`：它让所有线程共享同一条连接，并发用例必然抛
  `sqlite3.InterfaceError: bad parameter or other API misuse`。
- `run_app_lifespan` fixture 会把 `app.database.engine` 临时指向测试库后再进入
  `with TestClient(app)`，因此 lifespan 真正执行，且**不会**把演示数据播种到生产库。
- `setup_database` fixture 每个用例前后各 `drop_all` 一次，保证用例从空库开始。

## 历史问题处理记录

| # | 问题 | 状态 |
|---|---|---|
| 1 | `test_root` 断言与 `/` 响应文案不一致 | ✅ 已修复 |
| 2 | 并发用例因共享 SQLite 连接间歇崩溃 | ✅ 已修复（改文件型测试库，`InterfaceError` 归零） |
| 3 | **并发超卖**（`with_for_update()` 在 SQLite 上无效） | ✅ 已修复（原子条件 UPDATE） |
| 4 | `TestClient` 未触发 lifespan | ✅ 已修复（session 级 fixture + 引擎隔离） |
| 5 | 4 张无引用、0 行的历史空表 | ✅ 已清理（备份在 `backups/pre_drop_tables_*.db`） |
| 6 | **开单部分生效**：`log_action` 在循环内 `commit`，导致拒单但已扣库存 | ✅ 已修复（审计日志移出循环 + 拒单时 `rollback`） |
| 7 | **POS 订单主表与明细分两次 `commit`**，第二次失败会留下无明细的脏订单 | ✅ 已修复（改为 `flush()` + 单次原子 `commit`） |
| 8 | **并发退货重复回滚库存**：先读 `order.status` 再判断，3 个并发退货全部成功 | ✅ 已修复（带条件的原子 `UPDATE` 抢占退货权） |
| 9 | **手工出入库**：`log_action` 提前 `commit`，流水插入失败时库存已被改掉 | ✅ 已修复（库存+流水单次提交） |
| 10 | **手工出库先读后写**：库存 1 件时 5 个并发出库全部成功 | ✅ 已修复（原子条件扣减） |
| 11 | **欠款/收货读改写丢失更新**：并发还款 5×10 只扣 1 次 | ✅ 已修复（`SQL 级 max()` / 自增） |

| 12 | **同一秒内建两张单会 500**：`po_no` / `order_no` 用秒级时间戳且有 UNIQUE 约束 | ✅ 已修复（`app/services/numbering.py` 加毫秒+序号+随机后缀） |

残留观察项（经审计确认属有意行为，非缺陷）：

- `/api/backup/download` 会读取真实数据库文件 —— 这是该接口的正确语义。
- `POST /api/import/parts` 里 `existing.stock = stock_val` 是 **CSV 绝对值赋值**
  （CSV 即数据源），不是自增，因此天然是 last-write-wins；导入属管理员批量操作，
  与销售并发时以最后一次导入为准。

## 数据一致性规则（改代码前必读）

**三件事必须遵守**（PG / SQLite 通用）：

### 1. 多步写操作只能有一次 `commit()`，需要主键用 `flush()`

```python
session.add(new_order)
session.flush()          # ✅ INSERT 在本事务内执行并回填 id，但不提交
# session.commit()       # ❌ 提前提交 → 后续步骤失败时无法整体回滚

for item in payload.items:
    session.add(OrderItem(order_id=new_order.id, ...))
session.commit()         # 唯一一次提交，要么全成功要么全不生效
```

### 2. 库存/欠款等数值变动必须用 SQL 级原子表达式，不能"先读后写"

```python
# ❌ 先读后写：并发时 5 个请求都读到 stock=1，全部通过 → 超卖 + 丢失更新
part = session.exec(select(AutoPart).where(...)).first()
if part.stock < qty: raise ...
part.stock -= qty

# ✅ 条件自减 + 校验影响行数
changed = session.exec(update(AutoPart)
                       .where(AutoPart.oem == oem, AutoPart.stock >= qty)
                       .values(stock=AutoPart.stock - qty))
if changed.rowcount == 0:
    session.rollback(); raise HTTPException(400, "库存不足")

# ✅ 无条件自增 / 下限钳制
session.exec(update(AutoPart).where(...).values(stock=AutoPart.stock + qty))
session.exec(update(Client).where(...).values(debt=func.max(0.0, Client.debt - amount)))
```

> `with_for_update()` 在 SQLite 上会被**静默忽略**，不能拿来当行锁用。

### 3. 状态流转也要用带条件的原子 `UPDATE`，不能先读后写

```python
# ❌ 3 个并发退货请求全部读到 status="COMPLETED"，全部通过
# ✅ 由数据库保证只有一个事务能改成功
claimed = session.exec(update(Order)
                       .where(Order.id == order_id, Order.status != "REFUNDED")
                       .values(status="REFUNDED"))
if claimed.rowcount == 0:
    session.rollback(); raise HTTPException(400, "该订单已经退货")
```

### ⚠️ `log_action()` 内部会 `commit()`

`app/services/audit.py` 的 `log_action()` 自带 `commit()`，因此：

- **绝不能在多步写操作的中间调用它** —— 它会把前面的改动提前落库；
- 正确位置是**数据写完之后**（作为本事务的最后一步），或业务 `commit()` 之后（纯审计）。

历史上 #6（开单部分生效）与 #9（出入库库存/流水不一致）都是踩了这个坑。


## 数据库中的历史空表

4 张无引用、0 行的历史空表已于 2026-10-14 清理完毕（删除前备份在 `backups/pre_drop_tables_*.db`）：

```sql
-- 已执行，仅作记录
DROP TABLE products;              -- 被遮蔽的 Product 模型遗留
DROP TABLE part_cross_references;
DROP TABLE inventory_transactions;  -- 注意：在用的是无下划线的 inventorytransaction
DROP TABLE inventorytransactions;
```





TOS ERP (多行业多币种经营系统)
├── 1. 基础与安全层
│   ├── 登录与鉴权 (JWT Token, Token复核拦截 401)
│   ├── 权限控制 (角色: 超管/店长/收银/仓管; 细粒度权限键值控制)
│   └── 多语言支持 (中文, 西班牙语, 英语无缝切换)
│
├── 2. 数据看板 (Dashboard)
│   ├── 核心指标 (总资产USD/Bs, 累计销售, SKU总数, 低库存预警)
│   └── 快捷导航
│
├── 3. 仓储与商品 (Parts & Inventory)
│   ├── 档案管理 (OEM, 品名, 库位, 进价, 售价, 税率)
│   ├── 图片管理 (多图上传与画廊查看)
│   ├── 侧边栏详情 (抽屉式只读/编辑，含毛利润计算)
│   └── 批量导入 (CSV模板下载与导入)
│
├── 4. 销售与收银 (POS Desk)
│   ├── 商品检索 (快捷键 / 呼出，OEM/名称模糊搜索)
│   ├── 客户挂载 (快捷新建与选择，特殊纳税人标识)
│   ├── 购物车 (行选中高亮，*号乘数语法)
│   ├── 混合支付 (Cash USD, Cash Bs, Pago Movil, Card POS，快捷键F4-F7)
│   ├── 报价模式 (备注输入，生成PDF，不扣减库存)
│   ├── 历史报价载入 (侧边栏直接拉取历史记录填充购物车)
│   ├── 云端挂单 (暂存订单，支持恢复与作废)
│   └── 出单与打印 (自动调起 80mm 热敏小票打印)
│
├── 5. 客户与账本 (Clients)
│   ├── 档案与欠款 (RIF税号，客户分类)
│   ├── 赊账还款 (多币种收款，实时汇率折算)
│   └── 客户欠款总览联动
│
├── 6. 采购与供应商 (Procurement)
│   ├── 供应商管理 (档案，欠款，付款核销)
│   ├── 采购建单 (选择供应商，搜索添加商品)
│   ├── 确认收货 (联动库存增加，更新商品成本价)
│   └── 智能补货 (筛选低于5个库存的商品一键建单)
│
├── 7. 财务与报表 (Financials)
│   ├── 核心指标 (营收，成本，日常开支，应收欠款，净利润)
│   ├── 图表分析 (ECharts 营收利润柱状图，支付渠道环形图)
│   ├── 每日利润流水 (按时间过滤，多币种展示)
│   └── 导出报表 (多语言表头的 CSV 导出)
│
├── 8. 进销存流水 (Transactions)
│   ├── 流水列表 (全部/出库/入库过滤)
│   ├── 详情抽屉 (显示操作金额、关联订单、执行人)
│   └── 手工补录与作废 (单据删除自动回滚库存)
│
└── 9. 系统运维 (System)
    ├── 日常开支 (房租工资登记，折合USD)
    ├── 收银交接对账 (系统应盘金额 vs 收银员实盘金额，盈亏计算)
    ├── 审计日志 (操作记录追踪，CSV导出)
    └── 数据备份 (DB下载，VACUUM清理)







> 💡 **进阶阅读**：更多深度架构、数据库迁移与开发日志，请查看 [内部文档索引](./docs/README.md)。
