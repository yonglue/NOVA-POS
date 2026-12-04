# FISCAL 交接单（跨窗口继续用）

最后更新：2026-11-29

## 一句话状态

RIGAZSA FD-TA55A 的**离线准备已完成**：协议文档、接入契约、现场工具箱、客户信息表四件齐了。**没有真机，`issue_invoice()` 仍未实现**。开票、作废、X/Z 全部未验证。

## HKA 线（2026-11-30）

- **HKA80**：真机 S1/X 已通过；开票/收银员/训练模式命令返回 `NAK`，X 报告 `FUNCIONALIDAD LIMITADA`；不能作为营业级税控。
- **HKA/Bixolon SRP-350**：新机已注册（税控序列 `8008032001`，注册号 `Z1B8032001`），协议按 HKA V8.3；PC 口是 RJ11 RS232，待接只读。没有现成驱动，也不能套 HKA80。
- **Aclas 新机**：先确认铭牌是 `PP9`、`PP9+` 还是 `PP9MX`。PP9/PP9+ 属 The Factory 家族，走 `fpctrl.dll` + `tfhkaif.dll` 接口层，可能就是已上传的 DLL；PP9MX 是普通 ESC/POS，不是税控机。具体型号未确认前不写驱动、不接线发命令。
- **资料位置**：`docs/FISCAL_PROTOCOLS.md` 的 §2.1、§3.5–3.8、§4.1、§7.1；本轮未写代码。

## 已确认的事实（可以当基础用）

| 项 | 值 | 来源 |
|---|---|---|
| 串口 | 9600 / 8 / N / 1，无流控（`rtscts=False`） | DLL 反汇编 + 官方 Electron App |
| 帧 | `STX(02) + seq + payload + ETX(03) + BCC` | 同上 |
| BCC | STX..ETX（含）**算术和**，4 位大写 hex（不是 XOR） | DLL 反汇编 |
| 分隔符 | `0x1C` | 同上 |
| 状态查询 | `4D 1C 4E`，测试向量 `02 20 4D 1C 4E 03 30 30 44 43` | App + 手册 |
| 日期 / 时间 | 6 位 / 4 位 | DLL 校验函数 |
| `0x40` 九字段 | 客户名、RIF、被退发票号、机器序列、日期、时间、类型、未用、未用 | PNP V5.4 手册 + DLL 二进制位置 |

## 仍未确认（不要当事实）

- 序号起点 `0x1F`（App）还是 `0x20`（PNP 手册）
- 日期是 `YYMMDD` 还是 `DDMMYY`
- 金额写法：`nnnn.nnn`（手册）还是补零整数（DLL 的 `%07ld`）
- 税率代码是否为本机 `0001`
- IGTF 走 `0x45` 的 `B`/`U` + 外币金额，还是 `0x44` 的 `I` 分类行
- 关单响应里发票号 / 控制号的字段位置
- 作废是否存在独立命令（很可能只能靠贷项冲正）
- 重印是机器出还是我们打副本

## 文件地图

| 文件 | 作用 |
|---|---|
| `docs/FISCAL_UNDERSTANDING.md` | 跨品牌认知：三层模型、四条设计约束、HKA 8E1、RIGAZSA 串口 |
| `docs/FISCAL_RIGAZSA.md` | RIGAZSA 专用：§2 哈希、§9 App 还原、§10 DLL 静态分析 |
| `docs/FISCAL_PNP_PROTOCOL.md` | PNP V5.4 官方协议基座（字段语义以它为准，兼容性待验） |
| `docs/FISCAL_CONTRACT.md` | 接入契约：数据模型、状态机、幂等、运行模式；**附录 A = 双打印机契约** |
| `docs/FISCAL_CUSTOMER_INTAKE.md` | 阶段 0 客户与机器信息表（新机/旧机判定、号段、红线） |
| `docs/FISCAL_PROTOCOLS.md` | HKA80 协议基线（与 RIGAZSA 无关，另一条线） |
| `tools/fiscal-field-kit/` | 现场工具：只读探针 + 可配置试打（见其 README） |
| `docs/LOG.md` | 变更流水（新条目加在“变更流水”下、按日期倒序） |

## 工具箱入口

```bash
cd tools/fiscal-field-kit
../../.venv/bin/python fiscal_probe.py ports
../../.venv/bin/python fiscal_probe.py status --port COM4
../../.venv/bin/python fiscal_try.py            # dry-run，只组帧
```

## 已定的决策

- RIGAZSA 以**串口原始协议为主路线**，厂商 DLL 只作对照，不随安装包下发
- 税控做成可插拔模块，`fiscal_mode_enabled` 关闭时旧行为零变化
- 法定重打只能由税控机出；80mm 永远只是 `COPIA`
- 超时进 `UNKNOWN`，禁止自动重发
- 现场必须先填 `FISCAL_CUSTOMER_INTAKE.md`，红线任一成立不接线
- **（2026-12-03）税控票只在 Facturación 出**：Detal / Mayor 结账不开票、不计 IGTF；结账 `billing_status` 默认 `NOT_REQUIRED`，`PENDING` 只作人工标记；POS 自动开票逻辑待摘除。口径见 `FISCAL_CONTRACT.md` §0。**（2026-12-04 已完成：开票调用移入 `FiscalCashierView`，内部单不再落 `PENDING`，见 `LOG.md` 同日条目）**
- **（2026-12-03）挂单池按 `sale_mode` 分两池**：Detal 池（POS / Cobros / Facturación）与 Mayor 池（仅批发界面），全店共享、可取回改单、须一次结清、作废写审计

## 待定的决策

- HKA80 是否还在交付路线图（决定 `hka80.py` 值不值得继续投入）
- `Presupuestos` 是否同时承载报价（若要，必须拆 `Cotización / Venta interna`）
- 默认走 80mm 内部单还是强制正单（需会计确认法定开票义务）

## 下一步（三选一）

1. **写 `issue_invoice()`**：先放工具箱里跑通（不进 ERP、不动 `FiscalService`），用 PNP 字段表 + DLL 位置组帧，配 dry-run 和原始日志；真机到了直接改配置验证。
2. **等机器**：只补文档和客户信息，不写代码。
3. **做阶段 4 的软件侧**：`STRICT/DEGRADED/SHADOW` 三种运行模式、人工回填页、X/Z 对账、80mm 副本模板加 `COPIA`。全部不依赖真机。

## 纪律（两个窗口共用）

- 本线所有代码只能落在 `tools/fiscal-field-kit/` 或 `app/fiscal/`，不碰 `app/routers/pos.py`、`frontend/` 等业务模块
- 同一时间只有一个窗口写 `docs/LOG.md` 与 `docs/README.md`，避免互相覆盖
- 真机纪律：非营业时间、客户书面授权、无未关发票、当日必须做 Z、超时不重发
- 写完文档在 `docs/LOG.md` 追加条目，不要改写历史条目
