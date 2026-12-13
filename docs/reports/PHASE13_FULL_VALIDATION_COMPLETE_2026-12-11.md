# 阶段报告：全量验证与主路由兼容收口

核对时间：2026-12-11

## 后端

- 全量 pytest：1399 passed，11 skipped。
- 会计主路由保留 `_require` 兼容导出，修复子路由拆分后的旧测试导入。

## 前端

- Vitest：7 passed。
- 前端生产构建：成功。
- 主 Playwright：121 passed。
- Smoke Playwright：18 passed。
- Reportes/Cashier：4 passed。
- 分组合计：143 个独立测试用例通过。

## 配置修复

- 独立 smoke/modal/reportes 用例排除主套件重复账号种子冲突。
- reportes/smoke 配置补固定设备文件环境变量。
- 顾客副屏设备绑定可在独立 smoke 中正常打开第二窗口。

## 剩余人工项

- PP9/HKA80 真机硬件验收未执行。
- 真机清单已落地，等待现场机器和客户批准。
