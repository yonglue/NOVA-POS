# 阶段报告：前端组件单元测试基线

核对时间：2026-12-11

## 完成范围

- 安装 Vitest、Vue Test Utils 和 jsdom。
- 新增 `npm run test:unit`。
- Vitest 精确包含 `src/**/*.test.js`，排除 47 个 Playwright e2e spec。
- 新增金额工具测试：
  - 两位归一
  - 千分位解析
  - 美元/Bs 格式
  - 机器可读格式
- 新增基础组件测试：
  - `AppButton`
  - `AppSegmented`

## 验证

- 单元测试文件：3 passed。
- 单元测试：7 passed。
- 前端生产构建：成功。

## 剩余工作

- 未覆盖全部业务组件。
- 未运行完整后端 pytest。
- 未运行完整 Playwright E2E。
