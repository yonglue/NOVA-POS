# 💻 前端开发规范 (Frontend Guidelines)

> **核心理念**：不要写死颜色，一切基于 CSS 变量（Design Tokens）。

## 1. 🎨 色彩系统 (Colors)
| 用途 | Tailwind 类名 | 禁止使用的旧写法 |
| :--- | :--- | :--- |
| **主背景** | `bg-surface` | ❌ `bg-white` |
| **副背景** | `bg-surface-raised` | ❌ `bg-slate-100` |
| **主文字** | `text-primary` | ❌ `text-slate-900` |
| **次文字** | `text-secondary` | ❌ `text-slate-600` |
| **边框** | `border-line` | ❌ `border-slate-200` |
| **品牌色** | `bg-accent` | ❌ `bg-blue-600` |

## 2. 📐 排版与间距
- **表格高度**：行高统一为 `32px`。
- **字体大小**：正文 `text-sm` (13px)，表头 `text-xs` (11px)。
- **圆角**：统一使用 `rounded-lg` (6px) 或 `rounded-xl` (10px)。

## 3. 🌗 深色模式
- 绝对禁止写 `dark:bg-xxx`，全部使用 `bg-surface` 等语义化变量。

## 4. 🧩 常用组件
标准卡片：
```html
<div class="bg-surface rounded-xl border border-line p-4 shadow-sm">
  <h3 class="text-primary text-sm font-bold">标题</h3>
</div>
