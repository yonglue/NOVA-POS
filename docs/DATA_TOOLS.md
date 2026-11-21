# DATA TOOLS — 清空与注入数据库

最后核对：2026-11-21（对照 `scripts/db_data.py` / `scripts/seed_year_standard.py`）

## 一句话

统一入口是 `scripts/db_data.py`。**所有破坏性操作默认只预演，不加 `--yes` 不会改库。**

```bash
cd /Users/elias/tos-erp
.venv/bin/python scripts/db_data.py <command>
```

## 1. 先看状态

```bash
.venv/bin/python scripts/db_data.py status
```

输出分两组：

- **Datos de negocio**：22 张业务表，订单、商品、库存、客户、供应商、FMCG、退款、分摊、价格日志等。
- **Configuración / identidad**：5 张配置/身份表：
  `adminuser`、`staffuser`、`system_settings`、`categories`、`units`。

当前数据库是 PostgreSQL，表总数 27 张。`status` 是行数的唯一事实源，不要凭记忆判断。

## 2. 命令总表

| 目的 | 命令 | 是否清空 | 保留 |
|---|---|---|---|
| 查看行数 | `db_data.py status` | 否 | 全部 |
| 清业务数据 | `db_data.py clear --scope business --yes` | 22 张业务表 | 管理员、员工、系统设置、分类、单位 |
| 出厂全清 | `db_data.py clear --scope factory --yes` | 27 张表 | 无 |
| 出厂全清 + 文件 | `db_data.py clear --scope factory --purge-files --yes` | 27 张表 + `backups/`、`uploads/` 文件 | 无 |
| 注入标准数据 | `db_data.py seed --profile standard --yes` | 先清 22 张业务表，再生成 | 同“清业务数据” |
| 注入海量数据 | `db_data.py seed --profile huge --yes` | 先清 22 张业务表，再生成 | 同“清业务数据” |

记住两点：

1. `seed` 自己会先清业务表，**不需要先跑 `clear`**。
2. `clear` 和 `seed` 都可以先不带 `--yes` 跑一遍，看计划、看行数、确认范围。

## 3. 清空业务数据

适合：重做演示数据、清理测试单、保留账号和基础配置。

```bash
# 1) 预演：只打印将清空的 22 张表和当前行数
.venv/bin/python scripts/db_data.py clear --scope business

# 2) 确认后执行
.venv/bin/python scripts/db_data.py clear --scope business --yes
```

执行后：

- 订单、商品、库存流水、采购、客户、供应商、FMCG、退款、分摊、价格日志等全部归零。
- 序列重置，新单号从初始值重新开始。
- `adminuser`、`staffuser`、`system_settings`、`categories`、`units` 原样保留，所以还能登录，分类和单位不用重建。

## 4. 出厂全清

适合：交付新机器、彻底重装、要把系统恢复到首次 Setup 状态。

```bash
# 1) 预演：27 张表 + 文件清理计划
.venv/bin/python scripts/db_data.py clear --scope factory --purge-files

# 2) 确认后执行
.venv/bin/python scripts/db_data.py clear --scope factory --purge-files --yes
```

执行后：

- 27 张表全部清空，包括管理员、员工、系统设置、分类、单位。
- 前端会回到首次 Setup。
- `--purge-files` 会删除 `backups/` 和 `uploads/` 下的文件；**这是不可逆操作**。
- 如果只想清数据库，不要加 `--purge-files`。

也可以用原来的交互入口：

```bash
.venv/bin/python scripts/factory_reset.py

# 跳过 RESET 输入
.venv/bin/python scripts/factory_reset.py --yes

# 只清数据库，保留 backups/ 和 uploads/
.venv/bin/python scripts/factory_reset.py --keep-files
```

## 5. 注入 `standard`

适合：全量演示、培训、验收、报表/导出压力验证。**这个 profile 很大，不是日常小样机规模。**

```bash
# 预演
.venv/bin/python scripts/db_data.py seed --profile standard

# 执行
.venv/bin/python scripts/db_data.py seed --profile standard --yes
```

当前 `standard` 规模：

| 项目 | 数量 |
|---|---:|
| 销售单 | 450,000 |
| 采购单 | 32,000 |
| SKU | 600（12 类 × 50） |
| 客户 | 60,000 |
| 供应商 | 25 |
| 操作员 | 5 |

## 6. 注入海量数据

适合：压力测试、大数据量演示、导出/报表性能验证。

```bash
# 预演
.venv/bin/python scripts/db_data.py seed --profile huge

# 执行
.venv/bin/python scripts/db_data.py seed --profile huge --yes
```

默认规模：

| 项目 | 数量 |
|---|---:|
| 销售单 | 30,000 |
| 采购单 | 22,000 |
| SKU | 1,200（12 类 × 100） |
| 客户 | 45,000 |
| 供应商 | 25 |
| 操作员 | 5 |

生成耗时会随订单、客户和采购数量增长，建议在没人用系统时跑。生成过程中不要中断进程；控制台会显示 `Operacion` 进度条、写入速率和 ETA。

直接使用统一入口：

```bash
.venv/bin/python scripts/db_data.py seed --profile huge
.venv/bin/python scripts/db_data.py seed --profile huge --yes
```

## 7. 自定义规模

`seed` 支持覆盖四个规模参数：

```bash
.venv/bin/python scripts/db_data.py seed \
  --profile huge \
  --orders 30000 \
  --purchase-orders 600 \
  --products-per-category 100 \
  --clients 200 \
  --yes
```

| 参数 | 含义 | 默认 standard / huge |
|---|---|---|
| `--orders` | 销售单数量 | 450,000 / 30,000 |
| `--purchase-orders` | 采购单数量 | 32,000 / 22,000 |
| `--products-per-category` | 每类 SKU 数，共 12 类 | 50 / 100 |
| `--clients` | 客户数量 | 60,000 / 45,000 |

补充规则：

- 采购单现在支持一天多张，所以 `--purchase-orders 600` 这种超过一年工作日数量的目标也能落满。
- 生成周期固定为“今天往前 365 天”，委内瑞拉时区 UTC-4。
- 随机种子固定，同样参数下结果可复现。
- `seed` 不删除 `backups/` 和 `uploads/`，只清业务表。
- 小规模 smoke / UI 验收建议显式覆盖：

```bash
.venv/bin/python scripts/db_data.py seed \
  --profile standard \
  --orders 120 \
  --purchase-orders 30 \
  --products-per-category 5 \
  --clients 60 \
  --yes
```

这会生成约 60 SKU、120 销售单、30 采购单，通常比默认 `standard` 快几个数量级。

### 7.1 低级脚本 `seed_year_standard.py`

`scripts/seed_year_standard.py` 仍然可用，但它不是统一入口：

- 无参数 + `--apply`：默认 4,500 销售 / 150 采购 / 50 SKU 每类 / 80 客户
- 不带 `--apply`：只打印计划，不改库
- 它会自己 TRUNCATE 业务表，因此不要在 `db_data.py seed` 之后再跑一次

日常优先用 `db_data.py`；只有需要直接调该脚本的默认小规模，或调试生成器时才直接跑它。

## 8. 推荐操作流程

### 场景 A：只重做演示数据，保留账号

```bash
.venv/bin/python scripts/db_data.py status

# 小样机 / UI 验收
.venv/bin/python scripts/db_data.py seed --profile standard \
  --orders 120 --purchase-orders 30 --products-per-category 5 --clients 60
.venv/bin/python scripts/db_data.py seed --profile standard \
  --orders 120 --purchase-orders 30 --products-per-category 5 --clients 60 --yes

# 全量验收才用默认 standard
# .venv/bin/python scripts/db_data.py seed --profile standard --yes
```

不需要先 `clear`，`seed` 会自己清业务表。

### 场景 B：先清空，再决定注入规模

```bash
.venv/bin/python scripts/db_data.py clear --scope business
.venv/bin/python scripts/db_data.py clear --scope business --yes

# 之后二选一
.venv/bin/python scripts/db_data.py seed --profile standard --yes
.venv/bin/python scripts/db_data.py seed --profile huge --yes
```

### 场景 C：交付前彻底重置

```bash
# 先确认没有要保留的备份/附件
.venv/bin/python scripts/db_data.py clear --scope factory --purge-files
.venv/bin/python scripts/db_data.py clear --scope factory --purge-files --yes
```

然后刷新前端，进入首次 Setup。

## 9. 旧脚本怎么处理

| 脚本 | 状态 | 建议 |
|---|---|---|
| `scripts/db_data.py` | 统一入口，已参数化 | **优先使用** |
| `scripts/factory_reset.py` | 已改为调用 `db_data.clear_data` | 可用；交互更友好 |

已移除：`scripts/seed_general_data.py`、`scripts/seed_global_data.py`、`scripts/seed_huge_data.py`。前两个是旧版演示入口，一个只补数据不清库、一个只清部分表；`seed_huge_data.py` 只是 `db_data seed --profile huge` 的别名。历史版本仍可从 git 恢复。

## 10. 安全红线

- `--yes` 是破坏性开关。先跑不带 `--yes` 的版本，确认表范围和行数。
- `clear --scope factory` 会清掉管理员和系统设置，只在“彻底重置/交付新机”时用。
- `--purge-files` 会删除备份和上传文件，执行前先确认没有要恢复的资料。
- 有真实用户在线时不要跑清空或海量注入；建议先停后端，避免长事务和锁等待。
- 当前生产库是 PostgreSQL；`clear` 对 SQLite 有兼容分支，但 `seed` 的完整流程只在 PostgreSQL 上验证。

## 11. 商品编码历史归一

历史库里可能同时存在 `abc` 和 `ABC` 这类大小写不同的商品编码。`scripts/normalize_product_codes.py` 只归一编码类字段，不改名称、地址、备注。

```bash
# 先看计划，不写库
.venv/bin/python scripts/normalize_product_codes.py

# 确认后执行；默认先备份，再单事务写入，并写 AuditLog
.venv/bin/python scripts/normalize_product_codes.py --apply
```

规则：

- 覆盖 `Product.oem/brand`、`InventoryTransaction.part_oem`、`OrderItem.oem`，以及采购/报价/挂单 JSON 快照里的 `oem`、`part_oem`、`brand`、`codigo`、`code`。
- 执行前先检测 `(oem, brand)` 归一后是否冲突；有冲突直接退出码 2，不写任何数据，需要先手工合并重复商品。
- PostgreSQL 默认调用现有备份流程；备份失败会中止。SQLite 会复制数据库文件。
- `--no-backup` 只建议在已经手工备份过的临时库/验证库上使用。

## 12. 常见问题

**Q：为什么 `seed` 前不用 `clear`？**  
A：`seed` 内部先执行 `TRUNCATE` 清 22 张业务表，再生成数据。再跑一次 `clear` 是重复操作。

**Q：清空业务数据后还能登录吗？**  
A：能。`business` 保留 `adminuser`、`staffuser`、`system_settings`、`categories`、`units`。

**Q：清空后登录不了、直接进 Setup？**  
A：说明跑的是 `factory`，管理员也被清了。这是出厂重置的预期行为。

**Q：采购单数量为什么和参数对不上？**  
A：旧版受“一天最多一张采购单”限制。现在已改为支持一天多张，目标数量会精确落满。

**Q：`--purge-files` 能单独用在 `business` 吗？**  
A：不能。脚本会直接报错；文件清理只允许跟 `factory` 一起用。

**Q：现在库里有数据，直接跑 `seed --yes` 会怎样？**  
A：现有 22 张业务表会被清空，管理员、员工、系统设置、分类、单位保留，然后生成新数据。

**Q：只想清一张表怎么办？**  
A：不要用整库脚本。直接写一条针对该表的 SQL，或单独扩展脚本；整库入口不适合做单表操作。
