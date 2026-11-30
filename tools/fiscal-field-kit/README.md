# 税控现场工具箱（fiscal field kit）

给 **RIGAZSA FD-TA55A / PNP 协议族税控机** 现场接入用的最小工具集。独立目录，不进 ERP 业务代码，不写数据库。

现场第一次接机，先看 **[RUNBOOK.md](RUNBOOK.md)**：只读优先、失败即停，不靠重发碰运气。

**当前能力声明（必须原样保留）：**

- `probe`：只读，能查端口、发状态查询、读原始字节。
- `get_status`：只读，能解析状态位。
- **`issue_invoice` 未实现，也没有被真机验证。**
- `tools/fiscal-field-kit/` 里的 `fiscal_try.py` 只能生成“待验证的开单帧”，默认 dry-run；它不改变 `app/fiscal/drivers/rigazsa_serial.py` 的 `implemented_operations=("probe", "get_status")`。

## 边界（先看这条）

| 工具 | 能做什么 | 绝不能做什么 |
|---|---|---|
| `fiscal_probe.py` | 查端口、发状态查询、读原始字节 | 不开单、不打印、不做 Z、不动税控内存 |
| `fiscal_try.py` | 按配置生成 `0x40/41/42/44/45` 帧，dry-run 打印十六进制并逐字节解释 | 不自动重试、不批量、不在有未关发票/需要 Z 时执行 |
| `rigazsa_frames.py` | 通用帧、BCC、状态位、原始读取 | 不判断业务单据 |

共同前提：**机器只能以 COM 口出现，不能在“打印机和扫描仪”里出现**。一旦装成打印机，spooler 会占住 USB 设备，COM 口直接消失。

## 目录

```
fiscal-field-kit/
├── README.md                  # 本文件
├── rigazsa_frames.py          # 组帧/拆帧/BCC/状态位/原始读取
├── fiscal_probe.py            # 只读诊断探针（阶段 1）
├── fiscal_try.py              # 开单帧生成器（阶段 2，默认 dry-run）
├── fiscal_sim.py              # 假串口模拟器（离线验证发送/异常路径）
├── RUNBOOK.md                 # 真机首次接触卡：只读优先、失败即停
├── fiscal_try_config.json     # 全部可调参数与未确认项
├── sample_document.json       # 0.01 Bs 最小测试单
├── tests/                     # 离线回归，不需要真机、不需要 pyserial
│   └── test_fiscal_field_kit.py
```

## 依赖

发送和只读探针需要 `pyserial`；dry-run、单元测试和假串口不需要。项目 venv 已有：

```bash
cd tools/fiscal-field-kit
../../.venv/bin/python fiscal_probe.py ports
```

现场若没有项目 venv：`pip install pyserial==3.5`。

## 现场三步

### 第 1 步：确认端口

```bash
python fiscal_probe.py ports
```

预期：出现 `COM4` 之类，描述里带 `USB-SERIAL CH340` 或 `Silicon Labs CP210x`。
如果出现在“打印机和扫描仪”、`ports` 里却没有 → 装错驱动，卸载重装。

### 第 2 步：只读查状态

```bash
python fiscal_probe.py status --port COM4
```

它会把要发的帧、收到的原始字节、BCC、状态位全部打出来，并判断“可否开单”。

### 第 3 步：先预览，再决定是否发送

```bash
# 全部帧，dry-run
python fiscal_try.py --config fiscal_try_config.json --document sample_document.json

# 只看某一帧
python fiscal_try.py --frame 0x4D   # 状态预检帧
python fiscal_try.py --frame 0x40
python fiscal_try.py --frame 0x41
python fiscal_try.py --frame 0x42
python fiscal_try.py --frame 0x44
python fiscal_try.py --frame 0x45

# 逐字节解释
python fiscal_try.py --frame 0x42 --explain
```

默认 **dry-run**：只组帧、打印十六进制、写 dry 日志，一个字节都不发。核对无误后再加 `--send`，并手输 `FISCAL` 确认；没有 `--yes` 绕过。

## 离线验证（真机未到时）

不接真机、不装 pyserial 也能跑：

```bash
python3 -m unittest discover -s tests -v
```

覆盖状态向量、BCC、序号、`0x40` 三种表头路径、`0x41/42/44/45`、整数/小数两种数值、`A/T/B/U`、IGTF 两条路径、税率缺失、付款超额、贷项付款、响应字段索引、坏 BCC、超时不重发。

假串口跑完整发送流程：

```bash
python3 fiscal_sim.py --scenario ok
python3 fiscal_sim.py --scenario invoice_open
python3 fiscal_sim.py --scenario z_needed
python3 fiscal_sim.py --scenario printer_fault
python3 fiscal_sim.py --scenario timeout
python3 fiscal_sim.py --scenario partial
python3 fiscal_sim.py --scenario bad_bcc
python3 fiscal_sim.py --scenario error
python3 fiscal_sim.py --scenario noise
```

`fiscal_sim.py` 只模拟 `serial.Serial`，没有物理串口，不会产生税控记录；`ok` 场景只证明代码路径通，不代表机器能开票。

## 帧清单（当前实现的默认值）

| 命令 | 构造 | 默认关键点 |
|---|---|---|
| `0x4D` | `4D 1C 4E` | 状态预检；响应 Campo1 打印机、Campo2 fiscal |
| `0x40` | `40 1C 被退发票号 1C 客户名 1C RIF 1C 机器序列 1C 日期 1C 时间 1C 类型 1C Campo8 1C Campo9` | 线序 `rigazsa_dll`；正单 RIF/序列/日期/时间留空由机器补；贷项填原单号、原单日期/时间、`D` |
| `0x41` | `41 1C 文本 1C S/空格` | `S` 不打入审计带；空格正常审计；文本 ≤40 |
| `0x42` | `42 1C 描述 1C 数量 1C 金额 1C 税率4 1C M/m` | 金额语义默认 `unit_price`（DLL），备选 `line_amount`（PNP 字面）；税率必填；行标志默认 `M`（销售），作废行显式 `m` |
| `0x44` | `44 1C 描述 1C 金额 1C T/D/P/I/C 1C 代码4` | 付款分类默认 `T`，代码默认 `0000`；`I` 仅 IGTF 特殊路径 |
| `0x45` | `45 1C A/T/E` 或 `45 1C B/U 1C 外币金额` | 全额 `T`、部分 `A`、全额+IGTF `U`、部分+IGTF `B`、贷项默认 `T` |

> `E` 是 RIGAZSA App/DLL 观察到的“经济关闭并打印下一张表头”，PNP 手册不含；本工具没有把它设为默认。

## 数值格式（两种都可配置）

`amount.format`：

- `integer`（默认）：数量 `7` 位 ×1000，单价/金额 `10` 位 ×100，税率 `4` 位，全部补零。
  例：`1` → `0001000`，`0.01` → `0000000001`。
- `dot`：`nnnn.nnn` / `nnnnnn.nn` 文本；`dot_pad` 控制是否左侧补零。
  例：`1` → `1.000`，`0.01` → `0.01`。

`0x42` 的金额字段有语义冲突：

- DLL §10.4 反汇编显示是**单价**（`unit_price`，默认）。
- PNP 手册字面写“金额/价格”。
- 第一次真机必须 `qty=1`，第二次 `qty=2`，比较两次的票面金额，确认后再投产。

## BCC

`STX(02) + seq + payload + ETX(03) + BCC`，字段分隔 `0x1C`。

BCC 算法：从 `STX` 到 `ETX`（含两端）逐字节**算术和低 8 位**，输出 4 位大写 hex ASCII。

状态查询测试向量（`seq=0x20`，payload `4D 1C 4E`）：

```
02 20 4D 1C 4E 03 30 30 44 43
```

BCC 字节 `30 30 44 43` 是 ASCII `"00DC"`。

## 配置表（`fiscal_try_config.json`）

| 键 | 默认 | 说明 | 现场怎么定 |
|---|---|---|---|
| `port` | `COM4` | 串口号 | `ports` 查出来的真实值 |
| `serial.*` | 9600 / 8 / N / 1 | 串口参数 | DLL 已确认 8N1；不通再试 8E1 |
| `sequence.first` | `32` (0x20) | **首帧序号**，不是“起点+1” | 机器拒单再核对；`0x1F` 是 NetSoft 遗留，需显式 `allow_legacy_0x1f=true` |
| `sequence.wrap` | `32` | 超过 `0x7F` 后回到哪 | 先按 0x20 |
| `blank_style` | `space` | 空字段占位 | `space` / `empty` / `del_7f` |
| `date_format` | `AAMMDD` | 日期格式 | `AAMMDD` / `DDMMAA` |
| `open_invoice.layout` | `rigazsa_dll` | `0x40` 线序 | `rigazsa_dll` / `pnp` |
| `open_invoice.normal_header` | `blank` | 正单表头是否留空 | 正单默认留空；改 `fill` 才发 RIF/序列/日期/时间 |
| `open_invoice.campo8_9` | `two_sep` | Campo8/9 是否发两个连续分隔 | 默认两个 `0x1C`；改 `fields` 才按 `blank_style` 填 |
| `tax_rate_code` | `null` | 全局税率代码 | **必填**；`0001` 只是样本占位，PNP 里可能是代扣 |
| `amount.format` | `integer` | 数值写法 | `integer` / `dot` |
| `item.amount_semantics` | `unit_price` | `0x42` 金额是单价还是行金额 | 真机 qty=1/2 验证后再定 |
| `item.default_modifier` | `M` | `0x42` 行标志 | `M` 销售；作废行显式 `m` |
| `payment.default_type` | `T` | 付款分类 | 核对 PNP 的 T/D/P/I/C |
| `payment.default_code` | `0000` | 付款代码 | 按机器分类表 |
| `close.full` / `partial` | `T` / `A` | 全额/部分关单 | 先按 T/A |
| `close.full_igtf` / `partial_igtf` | `U` / `B` | 带 IGTF 的全额/部分 | 真机确认固件接受 B/U |
| `igtf.path` | `close_modifier` | IGTF 走 `0x45` 还是 `0x44 I` | 默认 `close_modifier`；`payment_line` 需显式配尾字符 |
| `igtf.base` | `foreign_payment` | IGTF 基数 | `foreign_payment` / `total` |
| `igtf.fx_rate` | `null` | 外币→Bs 汇率，仅用于本地估算 | 没配就不估算，避免把 0.01 USD 的 3% 当成 0.01 Bs 的 3% |
| `response.fields.*` | `null` | `0x45` 响应字段索引（0-based，从命令字节之后的业务字段算；PNP 顺序：0=状态、1=期内发票数、2=发票号、3=贷项计数、4=IGTF） | 全部留空时只输出 raw fields，标记 `positions_unconfigured` |

## 响应处理纪律

收到响应后：

1. **先 hexdump 原始字节**。
2. **先写 JSONL 日志**：`event=rx_raw`，含 TX、RX、error。
3. 再 `parse_frame`；解析失败只记 `rx_parse_error`，保留原始 payload，不抛半截异常。
4. 关单响应字段索引未配置时，输出 `positions_unconfigured`，不假装解析成功。
5. `0x45` 响应里 `invoice_no` 为空时，明确提示“不能判定已开票”。

## 超时 / 无响应

任何一步超时、无字节、帧不完整：

- 立即停止；不自动重试、不自动取消、不自动补发。
- 提示“**不要重发，先查状态/审计**”。
- 原始字节照旧落日志。
- 先跑 `fiscal_probe.py status`；再读审计（`0xBA`）确认是否已落单。

## 开单前预检

`--send` 的第一帧必须是状态查询 `0x4D 1C 4E`。只有 `Status.ready` 为真才继续。

以下任一置位就拒绝开单：

- fiscal 区任何非零位（含未关发票、需要 Z、非税控文档未关、税存校验错、税存满）。
- 打印机故障、离线、缺纸、开盖、OR 位。
- 状态帧不合法、字段不能解析、BCC 不对。
- `0x38` 独立状态码不是 `00`；`04` 表示距上次 Z 超过 24 小时，必须先 Z。

## 现场判定表

| 现象 | 含义 | 动作 |
|---|---|---|
| 收到完整帧、BCC 正确、状态能解析 | 协议对上了 | 进阶段 2 |
| 收到字节但 BCC 不对 | 校验算法或参数不对 | 先核对串口参数（9600 8N1），再核对 BCC 是“算术和”不是 XOR |
| 收到一堆乱码、无 STX | 波特率/校验位错，或线序错 | 试 8E1 / 8O1；再查线 |
| 完全无响应 | 没接上、端口错、被别的程序占用 | 关掉原上位机；换口；不要靠“多试几次” |
| 有响应但字段数不对 | 这是别的命令的响应，或机器不认这条命令 | 记录原始 payload 回来分析 |

> 关键判断：**有字节 ≠ 通，帧合法才算通。** 有字节但帧不合法，说明物理层通了，问题在参数或协议层，不要继续往下试打印。

## 试打纪律

1. 只在非营业时间、客户书面同意后做。
2. 打之前必须：无未关发票、已完成当日 Z、号段已登记。
3. 每次只打一张，最小金额（0.01 Bs），一个商品、一个税率。
4. 打完立刻核对票面七个字段：客户名、RIF、总额、IVA/IGTF、发票号、控制号、机器序列。
5. **超时或无响应不要重发**，先跑 `fiscal_probe.py status`，再读审计（`0xBA`）确认是否已落单。
6. 当天必须做 Z，并记录 Z 号与发票号区间。

## 已知未确认（不要当成事实）

- 序号 `0x1F` 是否被机器接受（PNP 手册写 `0x20`）。
- 日期是 `YYMMDD` 还是 `DDMMYY`。
- 本机税率代码的真实值；`0001` 不能当默认。
- `0x42` 的金额是单价还是行金额。
- `0x45` 的 `B/U` 是否被 RIGAZSA 固件接受；不接受时是否切 `0x44 I` 及其尾字符。
- `0x45` 响应字段位置全部未验证，当前只输出 raw fields。
- 作废是否存在独立命令（疑似 `0x46`）；`E` 修饰符是否纳入 RIGAZSA profile。
- 真机未到，`issue_invoice()` 未实现，代码里不得声称已经具备开票能力。

## 日志

每次运行生成 `logs/probe-*.jsonl`、`logs/dry-*.jsonl` 或 `logs/try-*.jsonl`，含每帧 TX/RX 十六进制和解析结果。出问题时把日志带回，不用凭记忆描述现象。

## 外部参考（不作为协议依据）

- `TFHKA-Venezuela-Python-SDK`：HKA ASCII 命令串，9600 8E1 + XOR LRC；不能用于 RIGAZSA。
- `react-native-hka-printer`：RN 包装 HKA，底层 JAR 只有状态/报表/串口，开票由包装层拼 `i/l/p/e/z`；同样不能映射 PNP。

保留的业务结论只有三条：

1. IGTF 基数是**外币支付金额**，不是整单合计。
2. 作废是独立动作，不能用“再开一张负数”替代。
3. 贷项必须引用原发票号/日期，且 PNP 贷项不允许付款。

反面教材：用整数分精确相等校验合计；把关单 ACK 当开票成功；异常时自动发取消/重试。
