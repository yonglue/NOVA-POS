# FISCAL PROTOCOLS — 多品牌税控协议基线

最后核对：2026-11-30
状态：HKA80 原始协议驱动已接入 `FiscalService`（S1/X 真机通过）；开票被机器 FUNCIONALIDAD LIMITADA 拦截，待解锁后真机验收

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

## 3. 协议基线：The Factory HKA Rev 3.6

来源：《Manual de Protocolo y Comandos Para Impresoras Fiscales “The Factory HKA” Rev 3.6，13/09/2010》。

它不是 HKA80 专属手册，但覆盖 HKA 税控家族的通用命令结构，是当前公开资料里最接近的一份。

### 3.1 串口

```text
Baud rate   9600 bps
Data bits   8
Parity      Par (even)
Stop bits   1
Flujo       host CTS / printer DTR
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

Rev 3.6 已覆盖：

- 参数编程：收银员、支付方式名称、时间、日期、税率、页眉页脚、flags
- 发票：开始/结束收银员、客户数据、备注、商品行、更正、小计、折扣/加价、作废行、作废发票、总额、直接支付/部分支付、条码
- 贷项单/退货：客户与原发票、退货商品、作废行、关闭退货
- 非税控文档：文本、开钱箱、现金取出/入账、编程值打印
- 显示：时间/日期、商业消息、普通消息
- 状态：S1、S2、S3、S4、S5、S8
- 报表：X/Z、税控内存按日期/按 Z 号、审计内存重印
- 支票：STAR HSP7000 专属，HKA80 不适用

## 4. HKA80 状态解析现状

当前已解析：

- `ST1` 原始 8 位
- `ST2` 原始 8 位
- `ST1` 的已知语义位：fiscal transaction、no fiscal transaction、buffer full、fiscal memory full、fiscal memory almost full、fiscal mode
- `ready = fiscal_mode && !buffer_full && !fiscal_memory_full`
- `S1` 扩展状态：最后发票号、最后借记/贷项号、最后非税单、最后 Z、RIF、注册号、机器日期/时间、收银员号

`ST2` 的语义位在 Rev 3.6 里存在互相覆盖的说明，先不硬映射，等真机状态样本齐了再补。

真机 S1 已通过 Mac 原生串口读到；开票/收银员/训练模式命令在这个退役机上均返回 `NAK`，与 X 报告里的 `FUNCIONALIDAD LIMITADA` 一致。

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
| `HKA112` | 协议 Rev 1.19（2013） | 参考新版 HKA 集成方式，不直接套 HKA80 |
| `Dascom Tally 1125` | 协议 Rev 5.0 | 第二协议族，可做点阵发票机参考 |
| `Bixolon SRP-812` | 只有 Flags Ver 2.2 | 配置参考，缺完整协议 |
| `Epson PF-220A` | 第三方驱动 ID 表 | 不够，缺协议 |
| `Aclas PP9 / PP9+` | 兼容机型列表 | 不够，缺协议 |
| `SRP-350` | 通用 ESC/POS 集成手册 | 不是税控协议 |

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

`FiscalService` 现在按 `FiscalTerminal.driver_key` 分流：

- `mock`：保留原有 `issue_mock_invoice`，用于开发和失败演练。
- `hka80` / `rigazsa_serial` / `rigazsa_dll`：走 `drivers/factory.py` 构造真实驱动，调用 `driver.issue_invoice()`。
- 真实开票先把 `FiscalDocument` 落为 `SENDING` 并提交，再发串口命令；成功后回填 `ISSUED`，失败按驱动异常落 `FAILED` / `UNKNOWN`。
- `MACHINE_NAK`、`TIMEOUT_*`、`INVOICE_NOT_CONFIRMED` 一律进入 `UNKNOWN`，不自动重发；只有 `NOT_READY`、`FISCAL_TRANSACTION_OPEN`、连接类错误才会 `FAILED + retryable`。
- `HKA80` 的 IGTF 尚未实现；带 IGTF 的订单会以 `FISCAL_IGTF_NOT_SUPPORTED` 拒绝，避免发出与 ERP 总额不一致的票据。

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

管理员单页入口：`Sistema → Terminal Fiscal`。页面只给 `settings:manage` 可见，普通收银员不显示；普通小票机在独立入口 `Sistema → Impresora`。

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

- HKA 通用协议 Rev 3.6：<https://es.slideshare.net/slideshow/manual-de-protocolo-y-comandos-para-impresoras-fiscales-the-factory-hka-version-36/151860538>
- HKA112 协议 Rev 1.19（2013，仅参考）：<https://kupdf.net/download/ve-hka112-manual-de-protocolo-de-comandos_58e1b51adc0d605b258970ed_pdf>
- Dascom Tally 1125 协议 Rev 5.0（仅参考）：<https://studylib.es/doc/9069500/ve-tally1125-manual-de-protocolo-version-para-integradore>
- Bixolon SRP-812 Flags Ver 2.2（仅参考）：<https://www.studocu.com/latam/course/instituto-universitario-politecnico-santiago-marino/computacion-2/4373768>
- Epson PF-220A 驱动型号表：<http://www.impresoras-fiscales.com/manuales/web/epsonve/tabla_ident.htm>
- Aclas 兼容税控机列表：<https://galac.com/galac/assets/download/manuales/SAW-ImpresorasFiscales-Compatibles.pdf>

