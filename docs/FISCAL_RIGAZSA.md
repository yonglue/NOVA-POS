# RIGAZSA FD-TA55A 接入准备

## 1. 机器与现状

- 品牌：RIGAZSA / NetSoft Technology, C.A.
- 型号：FD-TA55A
- 类型：REGISTRO FISCAL，SENIAT 授权数据捕获与传输设备
- 当前这台 Windows 只接了普通 XP-80C 小票机（队列 `IMP1`，端口 `USB002`），**没有连接 RIGAZSA**。
- 因此 `COM4` 不能认定为税控口；必须等真机接上后，用设备管理器确认实际 COM 号。

## 2. 厂商文件

本地目录 `vendor/rigazsa/`，DLL 不提交仓库：

| 文件 | 架构 | SHA256 |
| --- | --- | --- |
| `rigazsaNetsoft.dll` | PE32 x86 | `fc4b4aff6362fa02b70ebb4197fdb0de9c0c47e84a3affe6cd74250d4020ee35` |
| `rigazsaNetsoft-x64.dll` | PE32+ x86-64 | `9eee385159e10f7b8019c8210eba63a64e4b2782f263855cab4e7a385872b256` |

驱动包：

- `CH34x_Install_Windows_v3_4.zip`：CH340 USB 转串口。
- `VE-SRP812-USB-DRIVER.rar`：CP210x / VE-SRP812 USB 线驱动。

`servicio.exe` 未验证，禁止运行或打包。`ACT.rar` 是 Scala 会计程序更新包，只能作税码和版式参考，不是 TOS 驱动。

## 3. 当前代码骨架

- `app/fiscal/drivers/rigazsa_dll.py`
  - `RigazsaDllDriver`，`driver_key = "rigazsa_dll"`
  - 已实现：`probe()`、`get_status()`、`close()`
  - 未实现：`issue_invoice()`、`report_x()`、`report_z()`
- `app/fiscal/drivers/rigazsa_mock.py`
  - `RigazsaMockDll`，无硬件时模拟打开/状态/关闭。
- `scripts/rigazsa_probe.py`
  - Windows 只读探测，不打印、不开票。
- `tests/test_fiscal_rigazsa.py`
  - 离线契约测试。

驱动能力里 `implemented_operations` 只有 `probe` 和 `get_status`，UI 不应因为 `supports_invoice=True` 就点亮开票按钮。

## 4. DLL 调用约定（待真机确认）

从 DLL 字符串和导出表推断：

- `PFabrepuerto` 接收 COM 端口号，例如 `"3"`；DLL 内部拼成 `\\.\COM%s`。
- 返回 ANSI 字符串，常见 `OK` 或 `ER,...`。
- `PFestatus` 无参数，返回状态字符串。
- `PFcierrapuerto` 无参数，关闭端口。

当前代码把 `COM3` / `\\.\COM3` / `3` 统一成 `3`，再由 DLL 拼端口名。这个约定必须用真机验证；如果厂商实际要求完整 `COM3`，只需改 `normalize_port()`。

## 5. 导出函数清单

x64 DLL 共 44 个 `PF*` 导出：

`PFAbreNF`、`PFBarra`、`PFCancelaDoc`、`PFCierraNF`、`PFCortar`、`PFDevolucion`、`PFGaveta`、`PFLeereloj`、`PFLineaNF`、`PFQr`、`PFRepMemoriaNumero`、`PFSerial`、`PFTfiscal`、`PFabrefiscal`、`PFabrepuerto`、`PFabrepuertoWiFi`、`PFappremotaenvio`、`PFavanzapapel`、`PFcambiofecha`、`PFcanceladocRG`、`PFcierrapuerto`、`PFconfacumuladorescero`、`PFconfconexwifi`、`PFconfencabezado`、`PFconfhoramilitar`、`PFconfintervaloZ`、`PFconfpiepagina`、`PFconsultaconfiguracion`、`PFdescuentomonto`、`PFdescuentoporc`、`PFestatus`、`PFpagoImpuesto`、`PFpagoMonto`、`PFparcial`、`PFrenglon`、`PFrepMemNF`、`PFrepmemauditorapf`、`PFrepmemauditorapn`、`PFrepx`、`PFrepxconsulta`、`PFrepz`、`PFsubtotal`、`PFtotal`、`PFultimo`。

按业务阶段分组：

| 阶段 | 候选函数 | 说明 |
| --- | --- | --- |
| 连接/状态 | `PFabrepuerto`、`PFcierrapuerto`、`PFestatus`、`PFSerial` | 已做只读骨架 |
| 开正单 | `PFabrefiscal`、`PFAbreNF`、`PFrenglon`、`PFLineaNF`、`PFsubtotal`、`PFtotal`、`PFpagoMonto`、`PFpagoImpuesto`、`PFCierraNF` | 参数顺序未知，未实现 |
| 作废/贷项 | `PFCancelaDoc`、`PFcanceladocRG`、`PFDevolucion` | 未实现 |
| 报表 | `PFrepx`、`PFrepxconsulta`、`PFrepz`、`PFultimo` | 未实现；Z 报表绝不能在测试机随便打 |
| 打印/外设 | `PFBarra`、`PFQr`、`PFGaveta`、`PFavanzapapel`、`PFcortar` | 未实现 |
| 配置 | `PFconfencabezado`、`PFconfpiepagina`、`PFconfhoramilitar`、`PFconfintervaloZ`、`PFcambiofecha` 等 | 未实现 |

## 6. 税码与单据参考

`ACT.rar` 里的 `IMP00.DBF` 给出 Scala 的税码口径：

| 代码 | 含义 |
| --- | --- |
| `00` | Exento |
| `01` | General |
| `02` | Reducida |
| `03` | Adicional |
| `04` | Percibido |

`FACTURANORMAL.FRX`、`DEVOLUCION.FRX`、`RPVEN01.FRX` 可作为版式参考，但不要直接复用为 TOS 模板。

## 7. 真机到了先做什么

1. 在接 RIGAZSA 的 Windows 上装 CH340 或 CP210x 驱动。
2. 设备管理器确认 COM 号。
3. 用 `scripts/rigazsa_probe.py --port COM3` 只读探测。
4. 记录返回字符串、COM 参数、机器是否处于 fiscal 模式。
5. 先打一张**测试环境**正单，确认 `PFabrefiscal` 参数；不要在正式客户机上试作废/Z 报表。
6. 确认字段：RIF、客户名称、税码、税率、IGTF、付款拆分、贷项/作废原因。
7. 再补 `issue_invoice()`，并把 `implemented_operations` 从 `probe/get_status` 扩展。

## 8. 不要做的事

- 不要把厂商 DLL 提交到公开 GitHub。
- 不要把 `servicio.exe` 放进安装包。
- 不要在未确认参数顺序前调用开票/作废/Z 报表。
- 不要把 `supports_invoice=True` 当成“已经能开票”。

## 9. NetSoft-App 1.2.x 逆向结论（2026-11-29）

从 `Netsoft-App-Distribuidor-x64 1.2.2.rar` 和 `Netsoft-App-x86-Portable-Clientes 1.2.0.rar` 解出 Electron 安装包，再解 `app.asar` 得到完整前端源码。结论比 DLL 更直接：

- 应用**没有调用** `rigazsaNetsoft.dll`。
- 它用 Node `serialport` 直接打开 `\\.\COMx`。
- 串口参数：`9600, 8 data bits, 1 stop bit, no parity`（代码只显式设置 baudRate/dataBits/stopBits）。
- 端口值来自 `SerialPort.list()` 的 `comName`，即完整 `COM4`，不是数字 `4`。
- 自定义帧格式：`STX + seq + payload + ETX + BCC`。
  - `STX=0x02`，`ETX=0x03`，`SEP=0x1C`
  - 序号从 `0x1F` 自增，到 `0x7F` 回绕
  - BCC = STX 到 ETX 所有字节之和，转 4 位大写十六进制 ASCII
- 状态查询：payload `4D 1C 4E`（`CONSULTA_ESTADO` + 普通参数）。
- 响应同样以 `STX/ETX/BCC` 包裹，业务字段用 `SEP` 分隔；前两个字段分别是打印机状态和 fiscal 状态，都是 4 位十六进制 ASCII。

已落地对应代码：

- `app/fiscal/drivers/rigazsa_serial.py`
  - `build_frame()` / `parse_frame()` / `read_frame()`
  - `parse_status_payload()` 解析打印机和 fiscal 状态位
  - `RigazsaSerialDriver` 只实现 `probe()` / `get_status()` / `close()`
- `tests/test_fiscal_rigazsa_serial.py`
  - 固定验证状态帧 `02 20 4D 1C 4E 03 30 30 44 43`
  - 验证 BCC、超时、开票未实现、状态位阻止开票

### 9.1 已还原的开票命令

| 命令 | 字节 | 关键字段 |
| --- | --- | --- |
| 开正单/贷项 | `0x40` | 客户名、RIF、单据号、机器序列、日期、时间、类型 `N`/`D`、`0x7F`、空格 |
| 文本行 | `0x41` | 文本、审计标记 `S`；可选居中/加粗掩码 |
| 商品行 | `0x42` | 描述、数量、单价、税率、`M` 销售 / `m` 作废 |
| 小计/付款 | `0x44` | 描述、金额、分类 `T` 付款 / `D` 金额折扣 / `P` 百分比折扣 / `I` IGTF / `C` 取消 |
| 关单 | `0x45` | `A` 部分关闭 / `E` 经济关闭并打下一张表头 |
| 状态 | `0x4D` | 参数 `0x4E` 普通 / `0x53` 打印信息 |
| X 报表 | `0x39` + `0x58` | 只读报表，未实现 |
| Z 报表 | `0x39` + `0x5A` | 绝不在生产/测试机随意执行 |

数值格式来自 `ControllerFacturasRapidas.js` / `ControllerCommandFactManual.js`：

- 数量：3 位小数，转整数后左补 0 到 7 位，例如 `0001000` = 1.000。
- 单价：2 位小数，转整数后左补 0 到 10 位，例如 `0000001200` = 12.00。
- 税率：基点字符串，`1600` = 16.00%，`800` = 8.00%，`3100` = 31.00%。
- 付款/折扣金额：去掉小数点后的整数金额，`12345` = 123.45；代码里常见补到 8 位，但测试页也直接传未补零值。
- 商品描述最长 39 字符；客户名最长 37，RIF 最长 12，机器序列最长 12。

开单顺序（从 NetSoft 测试页还原）：

1. `0x40` 开单，类型 `N` 销售 / `D` 贷项。
2. 若干 `0x41` 文本行。
3. 若干 `0x42` 商品行，`M` 销售、`m` 作废。
4. 可选 `0x44` 折扣 `D`/`P`、IGTF `I`。
5. `0x44` 付款 `T`。
6. `0x45` 关单 `E`（或 `A` 部分关闭）。
7. 读 `0x4D` 状态确认 fiscal 状态；正式上线还要从关单响应取发票号/控制号/机器序列。

这些目前只写进文档和测试，不开放给 `FiscalService`；必须先真机跑一张测试单，确认响应字段和数值补零规则。

### 9.2 与 DLL 路线的关系

- 串口协议是主路线，不依赖厂商 DLL，也不受 32/64 位限制。
- `rigazsaNetsoft.dll` 继续保留作备用/对照；当前 `rigazsa_dll` 只做只读探测。
- 驱动注册表现在有三个 key：`hka80`、`rigazsa_dll`、`rigazsa_serial`。
- 生产默认不要选 `rigazsa_serial` 开票，直到真机验收通过。

## 10. DLL 静态分析补充（2026-11-29）

对 `rigazsaNetsoft.dll` 的 IGTF 版做了只读反汇编（没有加载执行，样本是 `/tmp` 副本）。这一节是二进制层面的事实，与 §9 的 App 还原互为印证；两者冲突时以本节为准，因为 App 只是调用方，DLL 才是协议的实现。

### 10.1 版本与哈希（补 §2）

`dll.zip` 里的两份构建和 `vendor/rigazsa/` 记录的不一致，属于不同版本：

| 文件 | 年份 | 导出数 | SHA256 前缀 |
| --- | --- | --- | --- |
| `rigazsaNetsoft.dll` | 2021 | 41 | `2805986d…` |
| `rigazsaNetsoft-igtf/rigazsaNetsoft.dll` | 2022 | 43 | `d6d9296e…` |

- 两者都是 PE32 x86，包里**没有** x64 版本。
- 差异集中在 IGTF：2022 版多出 `PFpagoMonto`、`PFpagoImpuesto` 两个导出。要验 IGTF 行为，用这一版。
- DLL 里带 PDB 路径 `C:\Users\Egnis Pinto\source\repos\rigazsaNetsoft\Release\rigazsaNetsoft.pdb`，说明是手写 C++ 小工程，不是 Bematech 之类的改壳。
- 同包里的 `BemaFI32.dll`（Bematech，1113 导出）、`tfhkaif.dll`（HKA 接口）、`winfis32.dll`（通用包驱动）是其他品牌路线，不参与 RIGAZSA，只作对照。

### 10.2 串口参数（DCB 层确认）

| 项 | 结论 | 依据 |
| --- | --- | --- |
| 波特率 | 9600 | DCB +4 写 `0x2580` |
| 数据位/校验/停止位 | 8N1（默认） | DCB +0x12 默认 word=8；StopBits=0 |
| 校验变体 | 仅 `7E1`/`7O1`/`7S1`，走 INI | `.rdata` 中的三个键名 |
| 流控 | 全关，`rtscts=False` | Flags 先 `and 0xFFFF8081` 再 `or 0x81`，CTS/DSR/XON/DTR/RTS 控制位全清 |
| 缓冲区 | 收发各 8KB | `SetupComm(0x2000, 0x2000)` |

注意：HKA80 那套 DSR/DTR 握手的做法**不适用**于 RIGAZSA，照搬会连不上。

### 10.3 帧与校验

- BCC = **STX 到 ETX（含 ETX）逐字节算术和**，再 `sprintf("%04X")`。反汇编里是 `add` 累加循环，不是 XOR（`tfhkaif.dll` 才是 XOR，别混）。
- 字段分隔符固定 `0x1C`。
- 日期字段：**6 位数字**；时间字段：**4 位数字**。校验函数只判断“全数字 + 长度 ≤6 / ≤4”，不校验具体格式。
- 校验失败返回 `ER,FFI`（日期）与 `ER,FHI`（时间），无连接返回 `NP`。

### 10.4 命令与字段布局（格式串直接读出）

| 命令 | 格式串 | 字段 |
| --- | --- | --- |
| `0x40` 开单 | `%c%c%s%c%s%c%s%c%s%c%s%c%s%c%c%c %c` | 被退发票号 + 客户名/RIF/机器序列 + 日期 + 时间 + 类型 |
| `0x40` 全字符路径 | `%c%c` ×16 + `%c` | 空字段用 `0x7F` 填充（App 里的 `0x7F` 来自这条分支） |
| `0x41` 文本 | `%c%c%s%c%c` | 文本 + 审计标记 |
| `0x42` 商品行 | `%c%c%s%c%07ld%c%010lld%c%04ld%c%c` | 描述、数量×1000、单价×100、税率基点、标志 |
| `0x44` 付款/折扣 | `%c%c%s%c%010ld%c%c%c%04ld` | 描述、金额、分类、4 位代码 |
| `0x44` IGTF | `%c%c%s%c%010ld%c%c%c%c` | 描述、金额、分类、分类字符 |
| `0x45` 关单 | `%c%c%c` | DLL 只发单字符；App 用 `A`/`E`，PNP 手册定义 `A`/`B`/`T`/`U`（`B`/`U` 带 IGTF） |
| `0x46` | `%c%c%s%c%c%c%c` | 描述 + 3 字符（疑作废/贷项） |
| `0x39` 报表 | `%c%c%c%c%c` | `X`/`Z` + 参数 |
| `0x3B`/`0x3D` | `%c%c%04ld%c%04ld%c%c` / `%c%c%ld%c%ld%c%c` | 按 Z 号区间读税控内存 |

格式串里的 `%07ld`/`%010lld`/`%04ld` 与 §9.1 的补零规则一致，现在有二进制依据，不再是单靠 App 推断。

### 10.5 开单 `0x40` 的 17 个字段

| 位置 | 内容 | 依据 |
| --- | --- | --- |
| 1 / 2 | `0x40` + `0x1C` | 常量 |
| 3 | **被退发票号**（贷项引用的原单；正单留空） | `edx` 传入，经 `0x10002500` 处理；PNP 手册 Campo3 = “Número de la factura en devolución” |
| 4 | `0x1C` | — |
| 5 | 客户名 / razón social | PNP 手册 Campo1 |
| 6 | `0x1C` | — |
| 7 | RIF | PNP 手册 Campo2 |
| 8 | `0x1C` | — |
| 9 | 机器序列 | PNP 手册 Campo4 |
| 10 | `0x1C` | — |
| 11 | 日期，6 位数字 | `PFDevolucion` 调 `0x10002DA0` 校验 |
| 12 | `0x1C` | — |
| 13 | 时间，4 位数字 | 调 `0x10002EF0` 校验 |
| 14 | `0x1C` | — |
| 15 | 类型 `N`（正单）/ `D`（贷项） | `cl=0x4E` / `cl=0x44` |
| 16 / 17 | `0x1C` + `0x1C`（Campo8/9 未用） | PNP 手册 |

字段语义以 `docs/FISCAL_PNP_PROTOCOL.md` §4 为准（同一协议族的官方手册）；上表的二进制位置来自 DLL 反汇编。

关键发现：**`PFabrefiscal` 只传“被退发票号 + 客户名”，RIF、机器序列、日期、时间全部填空格（单字节 `0x20`）**；只有 `PFDevolucion` 才显式传日期和时间。说明开正单时表头、RIF、日期时间由机器侧补，TOS 的开单接口不需要传这些。

### 10.6 IGTF 的真实形态

两种可能路径并存，**以真机为准**：

- **官方协议（PNP V5.4）**：IGTF 在 `0x45` 关单时算，修饰符 `B`/`U`，并额外传一个“外币金额”作为 3% 的计算基数；`0x45` 响应里有本次 IGTF 金额字段。这是文档化的做法。
- **RIGAZSA DLL 观察**：2022 版里存在硬编码字符串 `IGTF`（`0x100088E8`），走 `0x44` 行，付款分类字符 `0x49`（`I`），并因此单独导出 `PFpagoImpuesto`。

也就是说 IGTF 不是独立税种，而是“关单时的附加金额”（官方路径）或“一条 `I` 分类的金额行”（DLL 路径）。两条是否都成立、固件按哪条算，只能打一张带 IGTF 的单验证。

### 10.7 仍未确认

- 序号起点：PNP 手册为 `0x20–0x7F`，NetSoft App 从 `0x1F` 起；`0x1F` 越界是否被容忍。
- 日期 6 位是 `AAMMDD`（手册写法）还是 `DDMMAA`。
- 应答帧字段、错误码、状态位语义（已有 PNP 手册定义，RIGAZSA 是否照用待验）。
- `0x44` 付款行的字段布局（PNP 手册无专章，只能依赖 App/DLL）。
- `0x45` 是否支持 `B`/`U` 修饰符。

