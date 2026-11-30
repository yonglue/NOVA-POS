# 税控机认知备忘

最后核对：2026-11-29
状态：离线结论。未接真机验证，不替代任何手册原文。

这份文档记录“我们对委内瑞拉税控机这件事怎么理解”，用于后续开发时快速对齐判断标准。具体命令、字节、参数不在本文件，见 `FISCAL_PROTOCOLS.md`（HKA80）和 `FISCAL_RIGAZSA.md`（RIGAZSA）。

## 1. 先判版本，再谈协议

HKA 家族同一个型号名会对应不同法规版本，协议和字段都可能不同：

| 名称 | 性质 | 识别方式 |
| --- | --- | --- |
| `FISCAT HKA80 · Versión 02 - Venezuela` | 税控机，SENIAT Providencia 0592 | 有税控内存、LCD 面板、手持机菜单 |
| `HKA 80 · V.1.01 - Panamá` | 同硬件的巴拿马法规版本 | 手册版本号与国别不同 |
| `HKA80`（官网 `thefactoryhka.com`） | 普通热敏小票机，ESC/POS | 203DPI、LAN/WiFi、无税控内存 |

规则：查资料先确认“版本号 + 国别”，型号名本身不足以定位。搜 `HKA80 manual` 大概率命中的是那台商用 ESC/POS 机，不是税控机。

## 2. 三层模型

任何一台这类税控机都分三层，三层各有独立的资料源和失败模式：

| 层 | 内容 | 资料源 | 代码位置 | 状态 |
| --- | --- | --- | --- | --- |
| 物理层 | 串口参数、DTR/DSR 与 RTS/CTS 硬件流控 | 用户手册 | `transport.py` | 部分确认 |
| 帧层 | `STX + DATA + ETX + LRC`、`ENQ` 读状态、NAK/超时 | 协议手册 Rev 3.6 | `frame.py` | 已落地，真机未验 |
| 语义层 | 开单、商品行、付款、关单、贷项、作废、X/Z | 协议手册 + 官方上位机 | `hka80.py` | 只到 `probe/get_status` |

用户手册覆盖物理层和法规/操作流程，不写命令字节；协议手册覆盖帧层和命令清单，不写操作规范。两本都不可互相替代——这是 `hka80.py` 停在只读阶段的根本原因。

## 3. 已确认的事实（仅 HKA80 Venezuela V02）

- 规格：80mm 热敏、表头 8–40 字符/行、3 档税 + 免税、24 种支付、30 个收银员、2000 个 Z、税控存 2GB 审计。
- 接口：RJ11（RS232 接 PC）+ USB Type B（接 PC）+ RJ11（显示）+ RJ11（钱箱）。
- 串口参数：**9600 / 8 数据位 / EVEN 校验 / 1 停止位（8E1）**，`xonxoff=0, rtscts=0`，但驱动手动翻转 RTS 等 CTS。来源：The Factory HKA 官方 Python SDK `Tfhka.py`（`port` 类）。
- USB 通信是硬件流控：DSR 对应 CTS、DTR 对应 RTS，PC 必须用 DSR 判断机器就绪，DTR 掉线机器停发。→ 仅 HKA80 需要启用 rtscts；RIGAZSA 相反，见 3.1。
- 错误码可用：3=PC 通信超时、5=USB、6=CRC（命令 CRC 错）、7=无效命令、8/9=缓冲、10=日期无效、12=当前状态不接受命令、13/14=reset/ram clear。
- 无纸时不接收任何命令。
- `Z 报表`和`RESET`是人工动作：Z 由 LCD/手持机菜单触发；RESET 是通电时按住物理键，会打一张非税控票据并让非税控文档计数加一。两者都不是“PC 发一条命令”就完事。

### 3.1 RIGAZSA 串口参数（2026-11-29 由 IGTF 版 DLL 静态确认）

来源：对 `rigazsaNetsoft.dll`（2022，43 导出，含 `PFpagoMonto`/`PFpagoImpuesto`）反汇编，未运行。以下四条可以当作已知：

- **9600 / 8 / N / 1。** DCB 波特率字段写 `0x2580`；默认 word 值为 8 → ByteSize 8、Parity 0、StopBits 0。校验只有 `7E1/7O1/7S1` 三个可选变体，走 INI，默认不用。
- **无流控。** Flags 先 `and 0xFFFF8081` 再 `or 0x81`，把 CTS、DSR、XON/XOFF、DTR/RTS 控制位全部清掉。→ `rtscts=False`，不要照搬 HKA80 的做法。
- **BCC 是加法，不是异或。** 校验值 = STX 到 ETX（含 ETX）逐字节算术和，格式化为 `%04X`（四位大写十六进制）。HKA 系列才是 XOR，两者不可混用。
- **分隔符固定 `0x1C`。** 日期 6 位数字、时间 4 位数字（DLL 里的校验函数只放行“全数字且长度 ≤6 / ≤4”）。
- **IGTF 是付款行。** 走 `0x44`，描述硬编码字符串 `IGTF`，付款分类字符 `0x49`（`I`）。它不是独立税种字段。

补充观察：`PFabrefiscal` 只传单号 + 一个字符串，其余字段填空格，说明表头、日期、时间由机器侧补；`PFDevolucion` 才显式传日期和时间。这解释了为什么开单接口不必传日期。

## 4. 对 TOS 的四条设计约束

1. **Z 报表不由后台触发。** `report_z` 应是“操作员在机器上完成 → TOS 登记 Z 号/时间/金额 → 与账面对账”的流程，不是一键命令。同理 RESET。
2. **错误码映射成异常类型，而不是一个笼统的协议错误。** 上层要能区分“可重试（超时/忙）”与“必须人工（CRC 错/状态拒绝/日期无效）”。`frame.py` 目前只处理坏 LRC 与超时，待补。
3. **UNKNOWN 不自动重发。** 税控机每一次不确定都可能对应一张真实 fiscal 记录，重发等于重复开单。这条与 `FISCAL_CONTRACT.md` 的幂等原则一致，在税控机面前优先级更高。
4. **别迷信“找手册”。** 这类机器的官方资料常只在二手文档站流通，或根本没有公开手册（RIGAZSA 就只有官方上位机）。从官方 App 反推协议是常规路径，不是旁门左道。

## 5. 真机必验（未验证前不得当作已知）

- HKA80 的 parity 已由官方 SDK 定为 `8E1`；只需实测“是否必须开硬件 rtscts”。RIGAZSA 已由 DLL 定为 `9600 8N1`、无流控，不再需要实测。
- 关单应答中控制号、发票号、机器序列所在字段。
- 作废 / 贷项对原单的引用格式。
- X 报表能否由 PC 触发，还是同 Z 一样必须人工。
- RIGAZSA 的序号起点与 PNP 标准不一致（App `0x1F` vs 手册 `0x20–0x7F`）。

## 6. 与其他文档的关系

- `FISCAL_PROTOCOLS.md`：HKA80 帧与命令细节，本文件不重复。
- `FISCAL_PNP_PROTOCOL.md`：PNP V5.4 官方协议基座，RIGAZSA 的字段语义以它为准（兼容性待验）。
- `FISCAL_RIGAZSA.md`：RIGAZSA 专用，串口协议来自官方 App 还原；本文件的“三层模型”和四条约束同样适用。
- `FISCAL_CONTRACT.md`：业务契约与驱动接口，本文件只补“怎么理解机器”。

## 7. 来源

- FISCAT HKA80 用户手册 V02 Venezuela（21 页，在线可读）：<https://www.manualslib.es/manual/44034/Hka-Fiscat-Hka80.html>
- 同版本全文预览：<https://www.studocu.com/latam/document/instituto-universitario-politecnico-santiago-marino/computacion-2/manual-de-usuario-hka80-verev-2/63447891>
- The Factory HKA 协议 Rev 3.6：<https://es.slideshare.net/slideshow/manual-de-protocolo-y-comandos-para-impresoras-fiscales-the-factory-hka-version-36/151860538>
- 商用 HKA80（ESC/POS，仅用于区分型号）：<https://thefactoryhka.com/bo/images/productos/hka80/HKA80%20-%20Manual%20de%20usuario.pdf>
