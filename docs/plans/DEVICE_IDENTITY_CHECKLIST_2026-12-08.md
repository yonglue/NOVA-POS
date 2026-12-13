# 终端身份一次性改造 · 清单

- 版本：v1，2026-12-08
- 状态：P0 已落地（设备注册/绑定底座、`/pos` 深链、未绑定拦截、别名/换机恢复）；C2 现网逐台、D8 装机冒烟、E 文档、F/G/H 待排期
- 落地记录：`../archive/plans/DEVICE_IDENTITY_P0_2026-12-08.md`
- 目标：彻底消除“终端号漂移 → 已开班却被要求开班”，不再依赖 URL 参数或人工规范
- 估时：4.5–5 人日（含后台页、班次接管、安装器注册与 CI 出包验证）
- v3 追加：H 组 CI 打包集成（Inno Setup + Actions），安装阶段完成注册
- v2 追加：班次接管（traspaso）与“两份报告、一次清点”口径
- 前提：不动安装器，改为“首次启动自动注册”

## 2026-12-10 对照（以代码为准）

- **已落地**：A1–A4（`pos_device` 表、`/enroll`、`/devices`、`/bind`、`DEVICE_*` 审计）与 A6（`?t=` / `X-Terminal-Override` 写 `TERMINAL_OVERRIDE`）；B1–B4（启动注册、`X-Device-Id` / `X-Install-Id`、PENDING 门禁、本机领取 caja）；C1/C3/C5（迁移、旧客户端走 `X-Terminal-Id`、历史不回写）；D1–D7 已有 `tests/test_pos_device_identity.py` 覆盖。
- **本清单未列但已追加**：设备别名 `PATCH /api/pos/devices/{id}`、管理员换机 `/replace`、旧设备 caja 恢复 `/recovery-request` / `/recovery-approve` / `/recovery-cancel`、设备列表 `pending_count` 与已绑定 caja 详情。
- **仍待**：C2 现网逐台注册、D8 全量装机冒烟、E 安装/客服文档、F 班次接管、G 分段报告、H CI/Inno 集成。
- A–D 的 `[ ]` 保留为 2026-12-08 的计划原样，不再作为“是否已实现”的唯一判据；新窗口以代码、`docs/API.md` 的“POS 设备身份”和测试为准。

---

## 一、现状与要解决的问题

| 项 | 现状 | 后果 |
|---|---|---|
| 终端号来源 | 浏览器 `localStorage`（按源隔离） | 换源 / 清缓存 / 换浏览器即生成新号 |
| 补救手段 | `?t=cajaN` 写进快捷方式 | 靠人记，漏带即复发；谁都能改 URL 冒充 |
| 兜底手段 | `Reclamar esta caja`（4.12.1） | 能救回来，但语义上仍是“人工认领” |
| 班次归属 | 按 `terminal_id`，存于前端值 | 前端值一变，抽屉就“找不到” |

要达成：**设备的身份存在磁盘上，由服务端下发，不依赖浏览器、不依赖人工参数。**

---

## 二、清单

### A. 后端 · 设备实体

- [ ] A1 新增表 `pos_device`：`device_id`（服务端生成，UUID 或短码）、`store_id`、`register_code`（可空，绑定时填）、`first_seen_at`、`last_seen_at`、`status`（`PENDING` / `BOUND` / `DISABLED`）、`bound_by`、`bound_at`
- [ ] A2 新增 `POST /api/pos/device/enroll`：接收本机指纹（hostname、OS、安装实例随机值），服务端签发 `device_id` 并落表，状态 `PENDING`；同一指纹重复调用返回同一 `device_id`（幂等）
- [ ] A3 新增设备列表 `/api/pos/devices`（读权限：老板 / 店长）与绑定接口 `/api/pos/devices/{id}/bind`（写权限：老板）
- [ ] A4 绑定动作写审计 `DEVICE_BOUND` / `DEVICE_UNBOUND`，记录操作人与原 `register_code`
- [ ] A5 班次相关接口改为优先认 `device_id` 推导终端：`device_id` → `register_code` → 终端号；未绑定时退回现有 `terminal_id`
- [ ] A6 保留 `?t=` 作为覆盖：显式传入优先于设备身份，并写审计 `TERMINAL_OVERRIDE`

### B. 前端 · 启动与传递

- [ ] B1 启动时读本地配置 `device.json`（`device_id`、`register_code`、服务端地址）；不存在则调 A2 注册并落盘
- [ ] B2 所有 POS / 钱箱请求统一带 `X-Device-Id` 头，替换现有“读 localStorage 终端号”的逻辑
- [ ] B3 未绑定状态页面：显示“此设备待绑定（DEV-xxxx）”，只允许管理员完成绑定，收银功能禁用
- [ ] B4 钱箱页保留 4.12.1 的 `Reclamar esta caja`，但文案改为“本机未绑定/绑定到其他设备”，并引导管理员处理
- [ ] B5 `?t=` 参数仍生效，界面标注“临时覆盖中”，提醒这不是长期方案

### C. 迁移与兼容

- [ ] C1 迁移脚本：`pos_device` 建表；现有 `terminal_id` 数据不动
- [ ] C2 现网 3 台各跑一次首次注册，管理员逐台绑定为 `caja1` / `caja2` / `caja3`
- [ ] C3 老装机（只有 `?t=`、无 `device.json`）继续可用，走“覆盖”路径
- [ ] C4 解绑 / 重绑流程文档化：重装系统、换主机、换机器时的三步操作
- [ ] C5 历史班次归属不回写：旧数据保持按 `terminal_id` 记录

### D. 测试

- [ ] D1 同一设备重复注册 → 返回同一 `device_id`（幂等）
- [ ] D2 绑定后清浏览器缓存 / 换浏览器 / 换 IP → 终端号不变
- [ ] D3 绑定到 `caja1` 的设备请求 `caja2` 的班次 → 被拒并给出明确错误
- [ ] D4 未绑定设备调用开单 → 403 且提示具体绑定步骤
- [ ] D5 解绑后原设备失效，新设备绑定成功
- [ ] D6 `?t=` 覆盖仍生效，且写审计
- [ ] D7 既有 `test_shift_lifecycle` / `test_shift_terminal_reclaim` 全通过
- [ ] D8 SQLite 与 PostgreSQL 全量通过；前端构建通过；装机冒烟通过

### E. 文档与交付

- [ ] E1 安装手册：新增“首次启动注册 + 后台绑定”章节，替换原“快捷方式加 `?t=`”
- [ ] E2 装机 checklist：每台机器三项——注册、绑定、验证开班
- [ ] E3 客服话术：遇到“要求开班”先查设备绑定状态，不再先教用户改 URL
- [ ] E4 版本说明：标注 4.13 起 `?t=` 降级为覆盖手段

---

### F. 班次接管（traspaso）——机器坏了的场景

> 场景：cajero01 在 caja1 收银，caja1 机器突然坏掉，需换到 caja3 继续。caja1 的班次还开着，机器已无法操作。

- [ ] F1 新增 `POST /api/pos/shifts/{shift_id}/takeover`：把源班次关闭，在目标设备开新班，一次事务内完成
- [ ] F2 源班关闭时写 X 值快照（期初、收入、应有多少现金），状态标 `CLOSED` + `close_reason=TRASPASO`，**不做 arqueo**（现金清点为空并标 `TRASPASADO`）
- [ ] F3 目标班新增字段 `segment_of`（指向源班），同一天同一 operator 形成段落链，可回溯“这一段是从哪台机接过来的”
- [ ] F4 目标班期初现金由人工填写（现场数钱所得），必须 > 0 或显式勾选“钱箱为空”，不允许默认 0 蒙混
- [ ] F5 接管需店长 / 老板权限；写审计 `SHIFT_TAKEOVER`，记录源终端、目标终端、期初金额、操作人
- [ ] F6 目标设备已绑定时才允许接管；未绑定设备先绑定再接管
- [ ] F7 坏机彻底无法开机时，后台（管理端）可远程强制关闭该班次，走同一条 `TRASPASO` 路径，留操作人
- [ ] F8 前端：在 caja3 登录并检测到“同名账号在本店有 OPEN 班次在别的终端”时，提示“caja1 的班仍开着，可接管”，而不是弹“要求开班”

### G. 报告口径（接管之后）

> 原则：**两份段落报告，一次现金清点，外加一份可选日汇总。**

- [ ] G1 caja1 段：`Cierre parcial` / 截账报告，只含坏机之前的流水与 X 快照，**不出现 arqueo 栏位**
- [ ] G2 caja3 段：正常 `Cierre de turno`，含接管后流水 + 最终 arqueo（唯一一次实际清点）
- [ ] G3 日汇总（可选）：按门店或按 operator 合并两段，只给经营看，不进账本
- [ ] G4 界面明确标注段落关系：“caja3 本班自 14:32 由 caja1 接管，期初 Bs X”
- [ ] G5 校验：两段合计 = 当天该 operator 的总流水；若不等，报差额而不是静默合并
- [ ] G6 禁止两份报告都要求数钱：同一抽屉只允许一次 arqueo，第二次清点必须走“转移现金”动作并留痕

### H. CI 打包集成（GitHub Actions → Inno Setup → 安装包）

> 现状已确认：`windows-build.yml` 会安装 Inno Setup、执行 `ISCC deploy/NovaPOS.iss`、生成 `BUILD_INFO.txt` 与 `SHA256SUMS.txt`，再上传 `NovaPOS-Setup-x64` / `NovaPOS-portable-x64` 两个 artifact。改 `.iss` 推代码即自动出包，无需本地手工打包。

- [ ] H1 `deploy/NovaPOS.iss` 新增向导页字段：`ServerUrl`（内网服务端地址，默认 `http://192.168.101.22:8000`）、`StoreCode`、`RegisterCode`（caja1/2/3）
- [ ] H2 `[Code]` 段实现注册：安装时 POST `/api/pos/device/enroll`，成功后把 `device_id` 写入 `<安装目录>\config\device.json`
- [ ] H3 注册失败不阻断安装：写 `pending_enroll=true` + 本机指纹后正常完成安装，由 POS 首次连上服务端时自动补注册（兜底路径）
- [ ] H4 静默装机支持：`/VERYSILENT /SERVER=... /REGISTER=caja2`，供批量装机用；参数缺省时进向导页
- [ ] H5 若采用“构建时预置码”方案，`windows-build.yml` 从 secret 注入码并以 `/D` 参数传给 ISCC；采用“安装时联网注册”方案则 **不改 workflow**
- [ ] H6 `BUILD_INFO.txt` 增加 `device_enroll=on/off` 与 `enroll_mode=online|pending|preset` 标记，便于现场区分包的能力
- [ ] H7 `SHA256SUMS.txt` 与 artifact 命名保持不变，避免已有装机手册与下载链接失效
- [ ] H8 `.iss` 改动单独提交，出问题可单文件 `revert` 后重跑 CI，不与后端改动混在同一次构建
- [ ] H9 CI 产物实测三条分支：联网注册成功 / 服务端不通走 pending / 静默安装参数生效

## 三、顺序与依赖

1. A1 → A2（先有表与注册，前端才能启动）
2. A3 → A4（后台能绑，审计才有意义）
3. B1 → B2（前端落盘与带号）
4. A5 / A6（后端认身份，晚于 B2 也可，但同批上线更稳）
5. C1 → C2（迁移与现网绑定）
6. F1 → F2 → F3（接管基本链路，先能收掉源班）
7. F7（后台远程强制关班，坏机场景唯一出口）
8. H1 → H2 → H3（安装器注册链路，先跑通在线与 pending 两条分支）
9. H4 / H6（静默装机与构建标记）
10. D → E → G（测试、文档、报告口径）

硬约束：H8 —— `.iss` 的改动单独成一个提交，保证 CI 出包可回滚；与后端改动不同批构建。

硬约束：与账本改造**不同批上线**。两者都改迁移与 `pos.py`，撞车难拆。

---

## 四、验收标准

| 项 | 判据 |
|---|---|
| 身份稳定 | 同一台机器，清缓存 / 换浏览器 / 换 IP，`device_id` 不变 |
| 不可冒充 | 改 URL 参数不能用别人的终端号开单（除显式覆盖且留审计） |
| 可转移 | 换主机：旧设备解绑 → 新设备注册 → 绑定，三步内完成，无需改代码 |
| 无回归 | 4.12.1 的 `Reclamar` 与 `?t=` 均仍可用 |
| 可追溯 | 每次绑定 / 解绑 / 覆盖都有审计记录 |
| 接管可复现 | 演练：caja1 开班收 3 单 → 强制关机 → caja3 接管 → caja1 段出截账报告无 arqueo → caja3 班期初 = 手工数钱数 → 两段合计等于 3 单总额 |
| 一次清点 | 全流程只允许一次 arqueo；试图二次清点被拦截并要求走“转移现金” |
| 幽灵班清零 | 坏机不可用时，后台远程关班后管理列表不再显示该终端在班 |
| 安装即绑定 | 用 CI 产出的 `NovaPOS_Setup_*.exe` 全新安装一轮，完成后 `device.json` 存在且 `device_id` 已绑到指定 `cajaN`，无需人工补注册 |
| 安装兜底 | 断网或服务端未启动时安装，仍能装完；POS 首次连上服务端自动补注册 |
| 构建标记正确 | `BUILD_INFO.txt` 的 `device_enroll` / `enroll_mode` 与实际行为一致 |

---

## 五、明确不做

- 不做多设备共享同一个钱箱（shared drawer）：三台一一对应，无共柜需求。接管是“一个班整体转移”，不是两台同时用一个抽屉。
- 不做“终端身份跟收银员走”：钱箱跟机器，人跟账号，混起来必然出现“一个抽屉两个终端号”。
- 不改安装器：注册放在首次启动，避免重做 423 MB 的 setup 与签名流程。
- 不回写历史班次的终端归属。
- 不在本期引入门店级多租户切换。

---

## 六、风险

| 风险 | 影响 | 处置 |
|---|---|---|
| 现网 3 台必须逐台注册绑定 | 需上门或远程，一次性成本 | 排一个窗口，随下次装机一起做 |
| 用户重装系统后成新设备 | 又出现“要求开班” | E2 checklist 强制三步；客服话术先查绑定 |
| `?t=` 与 `device_id` 同时存在导致优先级混乱 | 排错困难 | A6 明确“显式覆盖优先”，且每次写审计、界面标注 |
| 与账本改造同批上线 | 迁移与 `pos.py` 冲突 | 分批，账本 PR1 落地后再开 |
| 接管后两份报告被误读为“两份现金” | 对账反复出错 | G1 截账报告不出 arqueo 栏；界面标注段落关系 |
| 期初现金靠手填，可能填错 | 当天现金合计偏差 | F4 强制填写 + 与源班 X 快照比对，偏差超阈值要求二次确认 |
| 设备表被当成“账号”使用 | 权限混乱 | `pos_device` 只记设备，不存用户身份；绑定权限仅老板 |
