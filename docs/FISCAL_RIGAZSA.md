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
