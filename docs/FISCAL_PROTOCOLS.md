# FISCAL PROTOCOLS — 多品牌税控协议基线

最后核对：2026-12-07（4.12.0 Agent 连接失败改 UNKNOWN；其余协议基线沿用 2026-11-30）
状态：HKA80 原始协议驱动已接入 `FiscalService`（S1/X 真机通过）；开票被机器 FUNCIONALIDAD LIMITADA 拦截，待解锁后真机验收。HKA/Bixolon SRP-350 双铭牌机资料与协议已确认，待接线做只读验证；尚未写新驱动。Aclas PP9/PP9+/PP9MX 已完成型号分叉核对：PP9/PP9+ 属 The Factory 家族，PP9MX 是普通 ESC/POS，不能开票。

## 1. 目的

这份文档只回答“协议层怎么接”，不重复 `FISCAL_CONTRACT.md` 里的订单语义、状态机和 UI 规则。

目标：

- 一个业务内核，多个品牌 adapter
- 品牌差异留在 driver 内，不进入订单、库存、收款
- 没有真机时只做可测试的协议骨架，不伪造“已支持”
- 有新品牌手册时，先评估，再决定是否写 adapter

## 2. 当前机器：FISCAT HKA80

来自《Manual de Usuario Impresora Fiscal HKA80 - Versión 02 (Venezuela)》：

| 项目 | 结论 |
|---|---|
| 机型 | `FISCAT HKA80` 税控版 |
| 合规 | SENIAT `Providencia 0592` |
| 税控文档 | `Facturas`、`Notas de crédito`、`Notas de débito`、`Reportes de memoria fiscal` |
| 非税控文档 | `Reporte X`、`X2`、`ZZ`、复印件、编程文档、普通文本 |
| 税控内存 | 2000 个 Z 报表 |
| 工作内存 | 256KB |
| 审计内存 | 2GB |
| 税率 | 3 档 + 免税 |
| 支付方式 | 24 种 |
| 收银员 | 30 个 |
| 接口 | USB Type B + RJ11 RS232，无网口/WiFi |
| 串口 | 9600 bps，8 数据位，1 停止位 |
| 显示端口 | 用户手册写 `Paridad Ninguna` |
| 纸张 | 打印机无纸时不接收命令 |
| Reset | 不清税控数据，但增加非税控文档计数 |

注意：用户手册里“显示端口”的 parity 写的是 `Ninguna`；协议手册写的是 `Par`。这两个不是同一个端口定义，但第一次接真机必须用 `S1/ENQ` 实测，不能凭猜。

## 2.1 新机器：The Factory HKA / BIXOLON SRP-350（同一机体双铭牌）

已确认两张铭牌拍的是同一台机器，不是两台：

| 项目 | 值 |
|---|---|
| 原厂铭牌 | `BIXOLON SRP-350plusCOG`，S/N `HKMV8KA13030459`，INPUT 24V 2.0A，MADE IN KOREA |
| 税控铭牌 | `THE FACTORY HKA C.A.`，RIF `J-31217119-7`，Modelo `SRP-350`，No. Serial `8008032001`，No. Registro `Z1B8032001` |
| 税控合规 | 铭牌标注 `Máquina Fiscal Homologada por el SENIAT` |
| 接口 | 背面 3 个 RJ11 样式口 + 圆形电源 DIN；按 HKA SRP-350 手册，三口分别是 PC RS232、Display RS232、钱箱 |
| PC 连接 | **RJ11 6P RS232，不是以太网口**；普通 RJ45 网线不可用 |
| PC 线 | HKA 专用 RJ11→DB9 母串口线 + USB 转 RS232；线序 `1→8、3→5、4→2、5→3、6→7` |
| 串口参数 | 9600 bps、8 数据位、偶校验、1 停止位；RTS/CTS 按手册 |
| 当前 TOS 驱动 | 无；不能套 `hka80`，也不能按原厂 S/N 当税控序列号 |

这台机器的正确身份是 **BIXOLON SRP-350 平台、经 The Factory HKA 税控化**。税控编号以 HKA 铭牌的 `8008032001` 为准，原厂 S/N 只用于硬件识别。

## 3. 协议基线：The Factory HKA V8.3（Venezuela，2017-03）

来源：《Manual de Protocolos y Comandos — Impresoras Fiscales，Versión 8.3 — Venezuela，Marzo 2017，The Factory HKA, C.A.》。

V8.3 取代此前 Rev 3.6 作为主基线：它明确把 `HKA-80`、`SRP-350`、`SRP-812`、`HKA-112` 等列在支持机型/支付方式表中，并给出 S1/S2/S2E/S21/S22/S23/S3/S4/S5/S8E/S8P/SV 的完整状态帧。机型和支付方式编号不能跨机型照抄。

### 3.1 串口

```text
Baud rate   9600 bps
Data bits   8
Parity      Par (even)
Stop bits   1
Flujo       RTS/CTS（PC RTS → 打印机 CTS；线未接流控时先按无流控试 ENQ）
```

### 3.2 控制字符

```text
STX  02h
ETX  03h
EOT  04h
ENQ  05h
ACK  06h
NAK  15h
ETB  17h
```

### 3.3 帧结构

```text
STX + DATA + ETX + LRC
```

`LRC` 是 XOR，范围从 DATA 开始到 ETX，**包含 ETX**。

### 3.4 通信序列

| 动作 | PC 发送 | 打印机应答 |
|---|---|---|
| 读状态 | `ENQ` | `STX-STATUS-ETX-LRC` |
| 简单命令 | `STX-CMD-DATA-ETX-LRC` | `ACK` / `NAK` |
| 读命令 | `STX-CMD-DATA-ETX-LRC` | `STX-CMD-DATA-ETX-LRC` |
| 上传信息 | 命令帧 | `ENQ` → 数据帧 → `EOT` |

`NAK` 表示通信/命令不被接受；`DTR off` 表示打印机忙。

### 3.5 命令章节

V8.3 已覆盖：

- 参数编程：收银员、支付方式名称、时间、日期、税率、页眉页脚、flags
- 发票：开始/结束收银员、客户数据、备注、商品行、更正、小计、折扣/加价、作废行、作废发票、总额、直接支付/部分支付、条码
- 贷项单/退货：客户与原发票、退货商品、作废行、关闭退货
- 借记单：客户与原发票、商品行、总额、支付
- 非税控文档：文本（`80/81`）、开钱箱（`0/w`）、现金取出/入账、编程值打印
- 显示：时间/日期、商业消息、普通消息
- 状态：S1、S2、S2E、S21、S22、S23、S3、S4、S5、S8E/S8P、SV
- 报表：X/X2/Z/Z2、税控内存按日期/按 Z 号、审计内存重印
- 支票：STAR HSP7000 专属，HKA80/SRP-350 不适用

### 3.6 机型差异（必须按机型取参数）

| 项目 | HKA80 | HKA/Bixolon SRP-350 |
|---|---|---|
| 支付方式编号表 | 使用 `SRP-812 / HKA-80 / DT-230 / PP9...` 一组 | 使用 `SRP-350 / HKA-112 / HSP7000...` 另一组 |
| PC 物理口 | USB Type-B，另有可选 RJ11 RS232 | RJ11 RS232（PC 口），无以太网 |
| 普通打印 | 用户手册标 ESC/POS | 税控固件；普通打印按 HKA 非税文档或 ESC/POS 能力实测 |
| 非税文本 | `STX 80 <texto> ETX LRC`，`81` 关闭 | 同一帧结构，仍按机型字符表/行宽验证 |
| 状态读取 | `ENQ` + `S1/S3/S5/SV` | 同一帧结构，先只读确认 |

**不能把 HKA80 的支付方式编号、税率参数、驱动配置直接复制到 SRP-350。** 两者共享帧格式，不共享机型参数表。

### 3.7 HKA 集成 DLL / 工具清单（只作对照，不随安装包下发）

| 文件 | 结论 |
|---|---|
| `tfhkaif.dll` | 32 位 HKA 接口，导出 `OpenFpctrl` / `CloseFpctrl` / `CheckFprinter` / `ReadFpStatus` / `SendCmd` / `SendNCmd` / `UploadStatusCmd` |
| `tfhkaif_rs232.dll` | 同族串口版本，额外导出 `OpenPort` / `ClosePort` / `GetFpProperty` / `SetFpProperty` / `CheckDrawer` |
| `autoFI.exe` | 32 位 VB6 打印前端，引用 `TFHKAIF.DLL`、`rigazsaNetsofthelp.dll`，含 `caja_Bixilon/mayor_Bixilon/Encabezado_srp350`；不是驱动本体 |
| `BemaFI32.dll/.ini` | Bematech/Yanco 家族，`ModeloImp=BEMATECH`，不适用于 HKA/Bixolon |
| `WINFIS32.dll` | 另一套 `OpenComFiscal/InitFiscal/MandaPaqueteFiscal` 协议家族，不可与 HKA 混用 |
| `upgrade.rar` | 含 `rigazsaNetsofthelp.dll`、`vmax3fpi.dll`；VMAX 路径，不是 HKA 主驱动 |
| `xFIinf.inf` | 上传内容只有 `3||3`，不是有效 INF |

`tfhkaif` 只负责传输和状态，具体 fiscal 命令仍按 V8.3 手册组帧；不要把 DLL 当作协议文档。

### 3.8 Aclas 型号分叉（2026-11-30 核）

Aclas 不是单一协议族。委内瑞拉税控渠道里，`PP9 / PP9+` 属于 **The Factory HKA 家族**，与 `HKA80`、`Bixolon 812`、`Dascom 1140` 并列；`PP9MX` 则是普通 80mm 热敏打印机，不是税控机。只看“Aclas”三个字无法决定接线和协议。

| 型号 | 定位 | 关键规格 | 接口 | 协议判断 |
|---|---|---|---|---|
| `PP9` | 税控热敏 | 80mm、2000 个 Z、2GB 审计内存、30 收银员、24 支付方式、3 税率 + 免税；内置电池、客户屏 | RJ11 RS232（PC）、USB Type-B、RJ11 钱箱 | The Factory 家族；安装资料要求 `fpctrl.dll` + `tfhkaif.dll` |
| `PP9+ / PP9 Plus` | 税控热敏，PP9 增强 | 80mm、150mm/s、203dpi、2000 个 Z、2GB 审计、16Mbit 工作内存、30 收银员、24 支付方式、3 税率 + 免税 + 感知税 + IGTF | USB Type-B、RJ11 RS232、RJ11 钱箱；集成 WiFi；蓝牙经外置 Dongle；13.8V 2.5A | The Factory 家族；SENIAT 依据 `SNAT/2018/0141` |
| `PP9MX` | 普通热敏打印机，非税控 | 80mm、150mm/s、203dpi、8Mbit Flash、4KB 缓冲、ESC/POS、钱箱口 | RS232 + USB | **ESC/POS，不是 fiscal**；不能开合法发票 |

关键结论：

1. **PP9/PP9+ 走 The Factory 接口层，不再按“Aclas 私有协议”另起一套。** Galac 的兼容表把 `Aclas PP9 / Aclas PP9+` 列在 `TheFactory` 家族；其安装资料明确写 Aclas/Bixolon 机型加载 `fpctrl.dll` 和 `tfhkaif.dll`。因此已上传的 `tfhkaif.dll` 很可能就是这台新机的接口 DLL，但仍需真机确认。
2. **PP9 与 HKA80 的支付方式编号同组。** HKA V8.3 的 `SRP-812 / HKA-80 / DT-230 / PP9...` 为同一组；`PP9+` 仍需按 V8.3 机型表核对，不能直接抄 HKA80 的终端配置。
3. **The Factory 新机型要求 flags `21=30、50=01、63=01`。** 这是 Galac 对“新型 TheFactory”给出的编程前提，接机时先只读确认，不直接改。
4. **先确认铭牌型号，再决定路线。** 若铭牌是 `PP9MX`，它只能当普通小票机，税控开票这条路直接不成立；若铭牌是 `PP9` 或 `PP9+`，才进入 The Factory/HKA 只读与开票验证。

## 4. HKA80 状态解析现状

当前已解析：

- `ST1` 原始 8 位
- `ST2` 原始 8 位
- `ST1` 的已知语义位：fiscal transaction、no fiscal transaction、buffer full、fiscal memory full、fiscal memory almost full、fiscal mode
- `ready = fiscal_mode && !buffer_full && !fiscal_memory_full`
- `S1` 扩展状态：最后发票号、最后借记/贷项号、最后非税单、最后 Z、RIF、注册号、机器日期/时间、收银员号

`ST2` 的语义位在 Rev 3.6 里存在互相覆盖的说明，先不硬映射，等真机状态样本齐了再补。

真机 S1 已通过 Mac 原生串口读到；开票/收银员/训练模式命令在这个退役机上均返回 `NAK`，与 X 报告里的 `FUNCIONALIDAD LIMITADA` 一致。

### 4.1 HKA/Bixolon SRP-350 待验证清单

接机当天只做只读，顺序固定：

1. 确认 PC 口：两个 RS232 RJ11 中找 `PC` 丝印；不确定就逐口只发 `ENQ`，不要发业务命令。
2. `ENQ`：读 `STX + STS1 + STS2 + ETX + LRC`，确认不忙/不报错。
3. `S1`：确认税控序列号 `8008032001`、注册号 `Z1B8032001`、最后发票号、最后非税单、机器日期/时间。
4. `S3`：确认三档税率和 flags 已编程；`S5` 确认税控/审计内存；`SV` 确认机型。
5. 记录连接前后的非税文档计数，再决定是否做 `80/81` 非税试打。
6. 合法发票必须用真实小额销售，不能打假金额；第一张一旦 totalize 就是合法凭证，失败不重复重发到 totalize。

**不要在这台机器上复用 HKA80 的支付方式编号、税率参数或驱动配置。**

## 5. 代码结构

```text
app/fiscal/drivers/
├── base.py        # FiscalDriver 契约、Capabilities、Result、Status
├── frame.py       # STX/ETX/LRC、帧读写
├── transport.py   # Transport 协议、SerialTransport
├── hka80.py       # HKA80 codec + 驱动（状态/开票/X）
└── __init__.py
```

当前 `Hka80Driver` 已实现：

- `probe()`：发 `ENQ`，读状态帧
- `get_status()`
- `issue_invoice()`：客户资料、商品行、小计、付款、S1 回读
- `report_x()`：发 `I0X`
- `close()`

开票序列按 Rev 1.1 原始协议实现，单测覆盖；`issue_invoice()` 尚未在真机成功出票，原因是机器处于 `FUNCIONALIDAD LIMITADA`，不是帧/命令编码问题。

尚未实现或默认禁用：

- `issue_credit_note()` / `void_document()` / `reprint()`：等机器解锁后真机确认
- `report_z()`：默认禁用，需显式 `allow_z=True`；Z 仍应按人工流程执行

## 6. 多品牌策略

### 6.1 统一接口

业务层只调用：

```text
probe()
get_status()
issue_invoice(document)
issue_credit_note(document)
void_document(ref, reason)
reprint(ref, label)
report_x()
report_z()
close()
```

### 6.2 能力表

每个终端配置 `capabilities`：

```json
{
  "fiscal_capable": true,
  "supports_invoice": true,
  "supports_credit_note": true,
  "supports_void": true,
  "supports_x_report": true,
  "supports_z_report": true,
  "max_tax_rates": 3,
  "max_payment_methods": 24,
  "encoding": "CP850",
  "line_width": 48,
  "connection_type": "serial"
}
```

`supports_*` 描述机器能力；`implemented_operations` 描述当前代码已敢调用哪些操作。UI 不能只看前者就点亮按钮。

### 6.3 品牌矩阵

| 机器 | 公开资料 | 当前判断 |
|---|---|---|
| `FISCAT HKA80` | 税控用户手册 + HKA 通用协议 Rev 3.6 | 主基线 |
| `HKA112` | HKA V8.3 支付方式表 + Rev 1.19（2013） | 同族参考，按机型参数取，不直接套 HKA80 |
| `Dascom Tally 1125` | 协议 Rev 5.0 | 第二协议族，可做点阵发票机参考 |
| `Bixolon SRP-812` | HKA V8.3 支持机型 + Flags Ver 2.2 | 支付方式表与 SRP-350/HKA80 不同，需按 V8.3 |
| `Epson PF-220A` | 第三方驱动 ID 表 | 不够，缺协议 |
| `Aclas PP9 / PP9+` | TheFactory 兼容表 + PP9 用户手册 + PP9+ 产品册 + `tfhkaif` | 走 TheFactory/HKA 接口层；待确认铭牌型号、flags、支付方式表 |
| `Aclas PP9MX` | 官方用户手册 | 普通 ESC/POS 热敏机，不是税控机；不能开合法发票 |
| `HKA/Bixolon SRP-350` | HKA V8.3 + SRP-350 用户手册 + `tfhkaif` DLL | 税控化 BIXOLON；RJ11 RS232，待接线只读 |

### 6.4 新增品牌流程

1. 确认是税控机，不是普通 ESC/POS。
2. 确认连接：串口/USB/网口/DLL/HTTP。
3. 确认协议版本与机型、固件匹配。
4. 先实现 `probe()` 和状态读取。
5. 再实现一张最小发票。
6. 再做贷项单、作废、X/Z。
7. 最后补能力表和测试 fixture。

不要同时开两个品牌 adapter；先打通 HKA80，再把结构复制到第二个品牌。

## 6.5 服务层接入（2026-11-30）

> 2026-12-03 补充：**只有 Facturación 会调到这里**。Detal / Mayor 结账不出税控票、`billing_status` 默认 `NOT_REQUIRED`、IGTF 恒 0，口径见 `FISCAL_CONTRACT.md` §0。下文接口保持可用，只是不再被 POS 结账自动触发。

`FiscalService` 现在按 `FiscalTerminal.driver_key` 分流：

- `mock`：保留原有 `issue_mock_invoice`，用于开发和失败演练。
- `hka80` / `rigazsa_serial` / `rigazsa_dll`：走 `drivers/factory.py` 构造真实驱动，调用 `driver.issue_invoice()`。
- 真实开票先把 `FiscalDocument` 落为 `SENDING` 并提交，再发串口命令；成功后回填 `ISSUED`，失败按驱动异常落 `FAILED` / `UNKNOWN`。
- `MACHINE_NAK`、`TIMEOUT_*`、`INVOICE_NOT_CONFIRMED` 一律进入 `UNKNOWN`，不自动重发；`NOT_READY`、`FISCAL_TRANSACTION_OPEN`、串口/PnP 连接类错误才 `FAILED`。**4.12.0 起 Agent 驱动的连接失败改判 `UNKNOWN`**——Agent 可能先出票后应答，不能假定没发出去。当前不提供发票重试接口，`FAILED` 仅保留诊断。
- `HKA80` 的 IGTF 尚未实现；带 IGTF 的订单会以 `FISCAL_IGTF_NOT_SUPPORTED` 拒绝，避免发出与 ERP 总额不一致的票据。按 `FISCAL_CONTRACT.md` §0.3，Detal / Mayor 已不计 IGTF，这条拒绝只可能在 Facturación 的特定支付组合下触发。

终端配置 API：

```http
POST /api/fiscal/terminals
{
  "code": "HKA80-01",
  "name": "FISCAT HKA80",
  "driver_key": "hka80",
  "port": "/dev/cu.usbmodem...",
  "fiscal_serial": "Z7C7022986",
  "cashier_secret": "0000",
  "payment_methods": {"cash": "01", "card": "02", "pago_movil": "03"},
  "is_default": true
}
```

```http
GET /api/fiscal/serial-ports
```

列出本机串口，不打开端口、不发税控命令。返回 `device / description / hwid / manufacturer / vid / pid`，macOS 优先 `/dev/cu.*`。

```http
POST /api/fiscal/terminals/probe
{
  "port": "/dev/cu.usbmodem...",
  "fiscal_serial": "Z7C7022986"
}
```

保存前试探测：只发 `ENQ` 和 `S1`，不写数据库、不开票、不打 X/Z，返回 `ready`、`mode`、`flags`，以及 `identity` 中的最后发票号、RIF、注册号、机器日期/时间。`S1` 失败时仍返回状态，并附 `identity_error`。

```http
POST /api/fiscal/terminals/{id}/probe
```

对已保存终端做同样的只读探测。配置默认终端后，`POST /api/fiscal/orders/{id}/invoice` 会走真实驱动；不配置则继续使用 Mock。

```http
POST /api/fiscal/terminals/{id}/default
```

把指定终端设为唯一默认；`MOCK-01` 也可以通过这个接口恢复为默认。

管理员单页入口：`Sistema → Terminal Fiscal`。硬件配置、默认终端和工位绑定（`Caja y terminal fiscal`）都在这里；`Cierre → Fiscal` 只保留 X/Z 操作、最近一次 Z 摘要和 Agent 监控，不再重复终端配置；完整 X/Z 历史在 `Sistema → Terminal Fiscal`。页面只给 `settings:manage` 可见，普通收银员不显示；普通小票机在独立入口 `Sistema → Impresora`。

## 7. 真机验收顺序

1. `ENQ` / `S1`：读到 ST1/ST2，确认 `fiscal_mode`、buffer、memory 状态。
2. 测试打印：非税控文本/测试页，确认西语字符和 80mm 版式。
3. 最小发票：1 个商品、IVA 16%、现金。
4. 核对机器回传的发票号、控制号、机器序列号、时间。
5. 作废行 / 作废发票。
6. 贷项单/退货。
7. X 报表。
8. Z 报表与 ERP 汇总对账。
9. 失败/超时：确认 `UNKNOWN` 不自动重发。

### 7.1 HKA/Bixolon SRP-350 接机当天

1. 接线：RJ11 6P→DB9 母 + USB-RS232；确认 PC 口，不插钱箱口。
2. 只读：`ENQ`，再 `S1/S3/S5/SV`，记录税控序列号、注册号、最后发票号、税率、内存和原始十六进制日志。
3. 非税试打：记录连接前后的非税文档计数；`80/81` 只用于版式和字符验证，会打印 `NO FISCAL`。
4. 合法首单：用真实小额销售，不用假金额；第一张发票 totalize 后就是合法凭证，失败不重复重发到 totalize。
5. 开票后核对：发票号、控制号、机器序列号、时间、税额/合计与 ERP 一致。
6. 首单通过后才评估贷项/作废/重打；Z 和 SENIAT 上传另按人工流程。

## 8. 当前测试

`tests/test_fiscal_protocol.py` 覆盖协议层；`tests/test_fiscal_service_real.py` 用假驱动覆盖服务层 `ISSUED` 与 `UNKNOWN` 落库。协议层覆盖：

- LRC 包含 ETX
- 帧构造/解析
- 前置噪声
- 错误 LRC
- `ENQ` 状态请求
- HKA80 状态位
- `probe()` 写入 `ENQ`
- S1 字段解析
- 开票命令编码（客户行、商品行、付款）
- 开票成功序列与 NAK 中止
- 部分付款 + 最后一笔关单
- 9600/8/E/1 默认参数
- 驱动注册表按 `driver_key` 解析 HKA80、未知 key 报错

运行：

```bash
.venv/bin/python -m pytest -q tests/test_fiscal_protocol.py
```

## 9. 待真机确认

- 开票在解除 `FUNCIONALIDAD LIMITADA` 后能否被真机接受
- 客户资料到底走 `i00` 行，还是走 DLL 的 `iR*`/`iS*` 高层命令
- `S1` 的 S1 字段偏移与 C# `LeerCampoS1(21,8)` 是否完全一致
- 控制号（Número de Control）在纸质票据上的读取方式
- 贷项单 `d/f`、作废 `7`、重打的实际命令格式
- 控制号在哪个应答帧、哪个字段
- 是否有训练模式/测试发票
- X/Z 是否可完全由 PC 命令触发，还是必须手持机
- 作废/贷项单的原始发票号引用格式
- 机器忙/无纸/税控内存满时的精确 NAK/状态组合

## 10. 参考链接

- **HKA 协议与命令 V8.3（主基线，2017-03）**：<https://pdfcoffee.com/manual-de-protocolos-y-comando-venezuela-v83-3-pdf-free.html>
- **HKA 集成 API V2.3**：<https://pdfcoffee.com/software-de-integracion-de-impresoras-fiscales-hka-v2-3-pdf-free.html>
- **HKA80 用户手册（官方 PDF）**：<https://thefactoryhka.com/bo/images/productos/hka80/HKA80%20-%20Manual%20de%20usuario.pdf>
- **HKA80 产品册（接口/税控参数）**：<https://www.thefactoryhka.com/tfhkaBancoImagenesSitesNew/public/productos/hka80/files/32a_Brochure.pdf>
- **HKA SRP-350 用户手册（端口/串口/线序）**：<https://thefactoryhka.com/extranet-pa/downloads/MANUAL%20DE%20USUARIO%20SRP-350.pdf>
- HKA 通用协议 Rev 3.6（历史参考）：<https://es.slideshare.net/slideshow/manual-de-protocolo-y-comandos-para-impresoras-fiscales-the-factory-hka-version-36/151860538>
- HKA112 协议 Rev 1.19（2013，仅参考）：<https://kupdf.net/download/ve-hka112-manual-de-protocolo-de-comandos_58e1b51adc0d605b258970ed_pdf>
- Dascom Tally 1125 协议 Rev 5.0（仅参考）：<https://studylib.es/doc/9069500/ve-tally1125-manual-de-protocolo-version-para-integradore>
- Bixolon SRP-812 Flags Ver 2.2（仅参考）：<https://www.studocu.com/latam/course/instituto-universitario-politecnico-santiago-marino/computacion-2/4373768>
- Epson PF-220A 驱动型号表：<http://www.impresoras-fiscales.com/manuales/web/epsonve/tabla_ident.htm>
- Aclas 兼容税控机列表：<https://galac.com/galac/assets/download/manuales/SAW-ImpresorasFiscales-Compatibles.pdf>
- Aclas PP9 用户手册（ManualsLib，端口/错误码/操作）：<https://www.manualslib.es/manual/44031/Aclas-Pp9.html>
- The Factory PP9 Plus 产品册（规格/接口/SENIAT）：<https://www.thefactoryhka.com/tfhkaBancoImagenesSitesNew/public/productos/pp9-plus/files/90f_Brochure.pdf>
- Aclas PP9MX 官方用户手册（ESC/POS，非税控）：<https://download.aclas.com/upload/202101/19/202101190959014042.pdf>
- Galac 税控安装说明（Aclas/Bixolon 加载 `fpctrl.dll` + `tfhkaif.dll`）：<https://kupdf.net/download/manual-de-instalacion-impresoras-fiscales_59d6c6a508bbc52073434abb_pdf>

