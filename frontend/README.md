# NOVA POS 前端

Vue 3 + Vite + Tailwind CSS v4 + reka-ui。完整项目说明见根目录 `README.md`，前端规范见 `../docs/FRONTEND_GUIDELINES.md`。

## 开发

```bash
npm install
npm run dev
```

默认 `http://127.0.0.1:5173`，后端需要先在 `http://127.0.0.1:8000` 运行。

## 构建与自查

```bash
npm run ui:check
npm run build
```

## 目录

```text
src/components/ui/       基础组件（DialogShell / BaseDateRange / BaseTable ...）
src/components/pos/      POS 子组件
src/components/parts/    商品表单、表格、图片
src/components/procurement/ 采购
src/mobile/              移动端视图
src/composables/         鉴权、权限、金额、打印、离线
src/utils/               日期、金额、价格、API、搜索、条码
src/plugins/registry.js  桌面/移动端菜单清单（前端唯一事实源）
src/locales/phrasebook.js zh/en 短语表
```

## 约定

- 新文案必须进 `phrasebook.js`，否则中文/英文会漏西语。
- 金额走 `utils/money.js`，日期走 `utils/date.js`。
- 日期弹层 `BaseDateRange` 的面板带 `data-erp-floating-layer`，父 `DialogShell` 会忽略它的外部点击；不要移除。
- 侧边栏入口是 `Facturación`，POS 页面标题是 `Detal`，批发按钮是 `Mayor`；内部客户类型仍是 `Mayorista`。
