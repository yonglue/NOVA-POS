# 整体验收报告：2026-12-12 上午

核对时间：2026-12-12 09:58（America/Caracas）
分支：`feat/unify-record-modals`
HEAD：`a187141 refactor(procurement): 供应商付款规则出路由`
工作区：clean

## 验收矩阵（全部在当前 HEAD 上执行）

| 检查 | 命令 / 配置 | 结果 |
|---|---|---|
| 全量后端 | `.venv/bin/python -m pytest -q` | **1444 passed，11 skipped，0 failed**（3:08） |
| 前端单元 | `npx vitest run` | **15 文件 / 43 passed** |
| 前端生产构建 | `npx vite build` | 通过（827ms） |
| 主 Playwright | `playwright.main-local.config.js` | **121 passed**（4.0m） |
| Smoke Playwright | `playwright.smoke.config.js` | **18 passed**（44.8s） |
| Reportes/Cashier | `playwright.reportes.config.js` | **4 passed**（20.3s） |

E2E 合计 **143 个用例**，全部在本轮改动完成后重跑。

## 本轮（自上次 tag v4.12.3-build.23）范围

- 107 个提交，445 个文件，+38155 / −15404。
- 后端：工资域 2833→38、POS 域 2896→57，均拆为子路由 + service；
  权限矩阵递归修复（含云端镜像丢路由的生产 bug）；
  会计/Z 报告/导入/回款/采购的规则层下沉。
- 前端：列表分页统一（9 页）、备份页接口集中、报表列守卫、批发收款口径统一。
- 测试：后端 1394 → 1444；前端单元 22 → 43；新增纯函数/HTTP 测试若干。

## 已知债务（未在本轮处理，均为有意决定）

1. **批发收款弹窗 UI 未与 Detal 合并**：Detal 面板 40+ props 且语义不同，E2E 对弹窗内交互无回归网。
2. **列表页筛选逻辑未统一**：9 页条件差异大，抽象收益低于回归成本。
3. **i18n 词条重复**：未审计，适合单独一轮。
4. **seed 脚本金额规则**：未动，属测试数据层。
5. **PP9/HKA80 真机验收**：只能现场做，清单见 `REAL_MACHINE_REGRESSION_CHECKLIST_PP9_HKA80_2026-12-11.md`。

## 结论

当前状态可以打发布 tag。建议命名 `v4.12.4`（与现存 `RELEASE_NOTES_4.12.4.md` 对齐），
是否打、以及是否需要先补 release notes/版本号，留给发版人决定。
