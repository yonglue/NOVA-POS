# NOVA POS 发布说明：4.12.6–4.12.8

> 更新日期：2026-12-22
> 说明：**`4.12.7` 无构建、无标签、无发布**，仅在 `668f7f55` 存在一个提交的源码版本号。

## 4.12.6

关键提交：
- `da171b65` — `chore(release): app 版本号同步 4.12.6`

Windows 安装包：**无构建记录**（`windows-build.yml` 无对应运行，`da171b65` 同步版本号后未出包）。

## 4.12.7

仅 `668f7f55`（`fix(inventory): cargar/descargar muestra descripción, refresca tras guardar y mejora búsqueda`）把 `app/__init__.py`、`frontend/package.json`、`deploy/NovaPOS.iss` 改为 4.12.7；当天下一提交 `60c23b6f` 即升到 4.12.8。**无构建、无发布**。

## 4.12.8

当前版本基准：`app/__init__.py`、`frontend/package.json` 均为 `4.12.8`，`frontend/public/sw.js` `CACHE_VERSION = 'v4.12.8-r6'`。

状态：**正式版已发布**。`v4.12.8-build.32` 于 2026-12-23T02:27:53Z 转为正式 Release 并设为 Latest（<https://github.com/yonglue/NOVA-POS/releases/tag/v4.12.8-build.32>）。Windows 虚拟机实测：安装、日常使用、License 激活均通过（机器码 `A981BF80FC4C0AAA`，Sources `machine_guid,cpu`）。

关键提交：
- `60c23b6f` — `fix(print): FORMA LIBRE en rojo, total USD solo número y pie fijo en cada página (12 ítems)`
- `d04536b9` — `fix(deploy): 补齐云端镜像上线阻塞项与版本号统一`
- 后续至 `a81e410b` 包含收银管控模式、每日只读流水、标签打印、移动端扫码/离线/催收工作台及多批审计修复（详见 `docs/LOG.md`）。
- `b5949c5f` — 修复 CI/E2E 并作为 `v4.12.8-build.32` 发布目标（CI `51213299633`、E2E `51213299689`、windows-build `51216363961` 均 success）。

Windows 安装包：`v4.12.8-build.32` 为正式 Release（Latest），资产为 `NovaPOS_Setup_4.12.8.exe`（429,582,799 bytes，SHA256 `08096d7ab15d91fe1ed6d6f740fee800031ae5cedbbeae7e4be0ffa18daeb4e2`）与 `SHA256SUMS.txt`。`v4.12.8-build.27`–`build.31` 是早期 **Draft** 草稿包，未发布、无实机验收记录，不再作为交付物；`433d97aa` 起不再附带 portable zip。

| tag | 构建时间（UTC） | 目标提交 | 来源分支 | 状态 | `NovaPOS_Setup_4.12.8.exe` SHA256 |
|---|---|---|---|---|---|
| `v4.12.8-build.27` | 2026-12-15 02:36 | `433d97aa` | feat/unify-record-modals | Draft | `638a54dae49e6a3309db4c8e7963ee30dc04313181ccb691804102d93bca97e0` |
| `v4.12.8-build.28` | 2026-12-17 05:26 | `d04536b9` | feat/unify-record-modals | Draft | `1f513cd5a8000e3d921c0947d7e436ab07e6868e77310f8b4843bad3c2a70dbb` |
| `v4.12.8-build.29` | 2026-12-17 15:19 | `d3cfed0a` | feat/unify-record-modals | Draft | `5b9d8b5e32eb74ced9e82a60acf2cc17534d88b35581449d1aeeb3396ed20d21` |
| `v4.12.8-build.30` | 2026-12-18 13:45 | `cfb43fdc` | main | Draft | `b26172d3a41fa1fa0e094d1ac917e22182b631e5c9c39b593f086f3c498987fa` |
| `v4.12.8-build.31` | 2026-12-19 05:25 | `c704feef` | main | Draft | `fba1adb12513d100d46d6dbd626dbbd4a3091c4001380c598bca6af140cfb613` |
| `v4.12.8-build.32`（Latest） | 2026-12-23 01:19 | `b5949c5f` | main | **正式版** | `08096d7ab15d91fe1ed6d6f740fee800031ae5cedbbeae7e4be0ffa18daeb4e2` |

云端只读镜像部署前请逐项核对 `docs/CLOUD_DEPLOY_CHECKLIST.md`。
