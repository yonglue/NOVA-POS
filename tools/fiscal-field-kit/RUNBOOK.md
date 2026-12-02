# 真机首次接触卡（RIGAZSA FD-TA55A / PNP）

这不是“开票教程”，是**只读优先、失败即停**的现场顺序卡。  
任何一步不确定，就停在那一步，把原始日志带回分析；不要靠重发碰运气。

## 0. 出发前

- 带：CH34x、CP210x、FTDI VCP 三个离线驱动；本目录整包；`docs/FISCAL_PNP_PROTOCOL.md` 打印版。
- 备：项目 venv（含 `pyserial==3.5`），或现场 `pip install pyserial==3.5`。
- 记录：机器序列、当前 Z 号、当前发票号区间、上一次 Z 时间。
- 确认：客户书面同意在非营业时间做测试；知道当天必须做 Z。
- **不要**在正式客户机上试作废、试 Z、试改税率表。

## 1. 接上机器：只认 COM，不认打印机队列

1. 设备管理器确认出现 `COMx`。
2. 如果只出现在“打印机和扫描仪”、没有 COM：驱动装错或 spooler 占住设备。卸载重装，不要在打印机队列里发测试页。
3. 跑：

```bash
cd tools/fiscal-field-kit
../../.venv/bin/python fiscal_probe.py ports
```

预期 hwid 属于 CH340 / CP210x / FTDI 之一。不是这三个，先查线/驱动，不要继续。

## 2. 只读状态：先证明物理层和 BCC

```bash
../../.venv/bin/python fiscal_probe.py status --port COMx
```

必须核对的四件事：

- 发出的状态帧精确为：`02 20 4D 1C 4E 03 30 30 44 43`
- BCC 是 `30 30 44 43`，即 ASCII `"00DC"`；不是 XOR。
- 收到完整帧、BCC 校验通过。
- 状态位能解析：打印机、fiscal 两段都打印出来。

**Go / No-Go：**

| 现象 | 判断 | 动作 |
|---|---|---|
| 完整帧 + BCC 对 + 状态可解析 | 物理层和帧层通了 | 进第 3 步 |
| 有字节但 BCC 错 | 参数或算法不对 | 停；核对 9600 8N1、BCC 算术和 |
| 完全无响应 | 端口/线/占用/驱动 | 停；查端口和占用，不重发 |
| 乱码、无 STX | 波特率/校验/线序 | 停；试 8E1/8O1 前先记录原始字节 |

状态位里只要有 `factura_fiscal_abierta`、`necesario_z`、`dnf_abierto`、税存校验错、税存满、打印机故障/离线/缺纸/开盖/OR，就**不准开单**。

## 3. dry-run 逐帧核对

```bash
../../.venv/bin/python fiscal_try.py --frame 0x4D --explain
../../.venv/bin/python fiscal_try.py --frame 0x40 --explain
../../.venv/bin/python fiscal_try.py --frame 0x41 --explain
../../.venv/bin/python fiscal_try.py --frame 0x42 --explain
../../.venv/bin/python fiscal_try.py --frame 0x44 --explain
../../.venv/bin/python fiscal_try.py --frame 0x45 --explain
```

逐字节确认：

- `0x40` 是 `40 1C 被退发票号 1C 客户名 1C RIF 1C 序列 1C 日期 1C 时间 1C N/D 1C 1C`
- 正单 RIF/序列/日期/时间按 DLL 留空；贷项才填原单号与原单日期/时间。
- `0x42` 数量 7 位×1000、金额 10 位×100、税率 4 位；行标志 `M`。
- `0x44` 付款分类与代码；`0x45` 是 `T` 还是 `A`，必须和付款合计对得上。

配置先保持：

```json
{
  "sequence": {"first": 32},
  "amount": {"format": "integer"},
  "item": {"amount_semantics": "unit_price"},
  "close": {"full": "T", "partial": "A"},
  "igtf": {"path": "close_modifier"}
}
```

## 4. 第一张：qty=1、0.01 Bs、一笔付款

前提：状态预检通过、无未关发票、无必须 Z、客户同意、当天会做 Z。

```bash
../../.venv/bin/python fiscal_try.py \
  --config fiscal_try_config.json \
  --document sample_document.json \
  --send
```

- 输入确认词 `FISCAL`；没有 `--yes`。
- 先发 `0x4D` 预检；预检不过会直接中止，不会发 `0x40`。
- 每次只打一张。不要连打。

打完后立刻核对票面七个字段：

1. 客户名
2. RIF
3. 总额
4. IVA / IGTF
5. 发票号
6. 控制号
7. 机器序列

同时打开日志：

```bash
ls -lt logs/try-*.jsonl | head
```

日志里必须有完整的 `TX` / `RX` 十六进制；没有日志就等于没有证据。

## 5. 第二张：qty=2，专门验证 `0x42` 金额语义

目的不是“再打一张”，是判断 `0x42` 的金额字段到底是单价还是行金额。

- 第一张 `qty=1` 时，单价和行金额相等，无法区分。
- 第二张 `qty=2`、单价 0.01：
  - 如果票面行金额 = 0.02，说明机器把字段当**单价**（当前默认 `unit_price`）。
  - 如果票面行金额 = 0.01，说明机器把字段当**行金额**，需要切 `line_amount`。
- 两张都只打最小金额，且都核对 `0x45` 响应和票面。

**在第二张结果出来前，不要批量投产。**

## 6. IGTF：先不碰，等基础单稳定

IGTF 有两条路径，默认只启用官方路径：

- 官方：`0x45` 修饰符 `U`（全额）/ `B`（部分）+ 外币金额。
- RIGAZSA DLL 观察：`0x44` 的 `I` 分类行；默认禁用，因为尾字符没有文档定义。

第一次 IGTF 测试必须：

1. 先完成一张无 IGTF 的正单。
2. 记录外币支付金额和汇率；`igtf.fx_rate` 只用于本地估算，不代替机器计算。
3. 用 `U` 或 `B`，只发一张，核对票面 IGTF。
4. 机器拒绝 `U/B` 时，不要猜；先记录错误码和原始 payload，再决定是否试 `I` 行。
5. 真要试 `I` 行，必须在配置里显式填 `payment_line_tail_char`，不能留空。

## 7. 关单响应：没有字段位置就只存原始

`0x45` 响应按 PNP 应有：状态、期内发票数、刚开出的发票号、贷项计数器、本次 IGTF 金额。  
但 RIGAZSA 的实际位置未验证。

所以默认 `response.fields` 全是 `null`，只输出 raw fields，并标记 `positions_unconfigured`。  
只有拿到真实响应、人工比对过字段后，才在配置里填索引；不要凭“应该在第几位”硬编码。

## 8. 绝对停止条件

出现任一情况，立刻停止，不重发、不自动取消、不自动补打：

- 状态帧超时 / 无字节 / 半帧 / BCC 错
- 预检状态不干净
- 开单后超时，票面没有出纸，但机器状态未知
- 票面金额、发票号、RIF、IGTF 与预期不符
- `0x45` 返回 `ERROR` 或字段无法解析
- 机器提示需要 Z、税存满、税存校验错、打印机故障

停止后只做三件事：

1. 保存 `logs/try-*.jsonl` 原始字节。
2. 跑只读 `fiscal_probe.py status`，确认机器当前状态。
3. 读审计（`0xBA`）或看票面，确认到底有没有落单。

**不要用“再发一次”来验证第一次有没有成功。**
