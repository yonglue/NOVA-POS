# TOS ERP 移动端全量代码体检与性能优化记录

**日期**: 2026-11-06
**执行人**: 前端与架构组
**目标**: 对 `frontend/src/mobile` 目录进行全量静态扫描，清理技术债，修复潜在 Bug 与性能瓶颈。

## 🎯 核心发现与修复

在本次体检中，通过 `grep` 全量扫描与人工 Review，发现并修复了以下重大隐患：

### 1. 🚨 扫码器性能炸弹 (内存与卡顿)
- **病灶**: `MobileScannerModal.vue` 中的 `preloadParts` 函数，会在弹窗打开时通过 `/api/parts` 拉取全量商品数据（万级）并在前端内存中使用 `filter` 遍历匹配。
- **修复**: 彻底废弃全量拉取，将本地 `filter` 替换为调用后端极速搜索接口 `/api/parts/search?q=xxx`。
- **收益**: 扫码响应速度从秒级降至毫秒级，彻底解决手机内存暴涨和卡顿问题。

### 2. 💧 内存泄漏问题 (定时器与事件监听)
- **病灶**: 多个弹窗组件在关闭时，未清理定时器（如扫码 Toast、左滑动画复位）；页面卸载时未解绑全局触摸事件 (`touchstart`, `touchmove`, `touchend`)。
- **修复**: 为 4 个主页面及扫码组件补齐了 `onUnmounted` 生命周期，强制 `clearTimeout` 并 `removeEventListener`。
- **收益**: 杜绝了“幽灵事件”导致的页面卡死，优化了 PWA 的长效运行稳定性。

### 3. 🗑️ 垃圾代码与死代码清理
- **病灶**: 历史重构残留的 `.bak` 备份文件（会被 Vite 意外读取）；无用图标导入（如 `CheckCircle2`, `Calendar`, `ChevronDown`）；废弃的 UI 状态变量（如 Dashboard 里的 `todayDate`）。
- **修复**: 物理删除 `.bak` 文件，清理无用 `import` 和 `ref` 定义。
- **收益**: 减小了打包体积，降低了代码维护的心智负担。

## 📝 后续开发规范
1. **禁止全表拉取**: 所有涉及搜索、筛选的交互，必须携带 `q` 参数请求后端搜索接口，禁止在前端使用 `filter` 遍历全量数据。
2. **生命周期绑定**: 任何 `setInterval`、`setTimeout`、`window.addEventListener` 必须在 `onUnmounted` 中对应清理。
3. **设备体验**: 持续关注 iPhone 的安全区 (`safe-area-inset-bottom`) 与软键盘遮挡问题。
