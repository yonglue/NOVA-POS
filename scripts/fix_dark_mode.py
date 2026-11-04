#!/usr/bin/env python3
"""
全局暗色模式净化脚本。
作用：扫描所有 Vue 文件，清理浅色背景（如 bg-rose-50）和浅色文本，
自动补全适配暗黑模式的变体（如 dark:bg-rose-950/30），解决发光刺眼问题。
"""
import re
from pathlib import Path

src_dir = Path("frontend/src")

# 替换规则：针对常见的“刺眼”颜色，自动追加 dark: 变体
# 使用负向预查 (?<!dark:) 防止重复添加
rules = [
    # 红色系 (逾期、欠款、删除)
    (r'(?<!dark:)bg-rose-50(?![\w/-])', 'bg-rose-50 dark:bg-rose-950/30'),
    (r'(?<!dark:)bg-rose-50/50', 'bg-rose-50/50 dark:bg-rose-950/20'),
    (r'(?<!dark:)text-rose-600(?![\w/-])', 'text-rose-600 dark:text-rose-400'),
    (r'(?<!dark:)text-rose-500(?![\w/-])', 'text-rose-500 dark:text-rose-400'),

    # 绿色系 (成功、收款)
    (r'(?<!dark:)bg-emerald-50(?![\w/-])', 'bg-emerald-50 dark:bg-emerald-950/30'),
    (r'(?<!dark:)text-emerald-600(?![\w/-])', 'text-emerald-600 dark:text-emerald-400'),

    # 蓝色/品牌色系 (对账单、编辑)
    (r'(?<!dark:)bg-indigo-50(?![\w/-])', 'bg-indigo-50 dark:bg-indigo-950/30'),
    (r'(?<!dark:)text-indigo-600(?![\w/-])', 'text-indigo-600 dark:text-indigo-400'),

    # 黄色/橙色系 (警告、部分付款)
    (r'(?<!dark:)bg-amber-50(?![\w/-])', 'bg-amber-50 dark:bg-amber-950/30'),
    (r'(?<!dark:)text-amber-600(?![\w/-])', 'text-amber-600 dark:text-amber-500'),
    
    # 紫色系 (VIP 客户)
    (r'(?<!dark:)bg-purple-50(?![\w/-])', 'bg-purple-50 dark:bg-purple-950/30'),
    (r'(?<!dark:)text-purple-600(?![\w/-])', 'text-purple-600 dark:text-purple-400'),

    # 修复多余的透明度和双斜杠问题 (如 bg-surface-raised/50 /50)
    (r'bg-surface-raised/50\s*/50', 'bg-surface-raised/50'),
    (r'bg-accent/10\s*/20', 'bg-accent/10 dark:bg-accent/20'),
    (r'text-muted dark:text-muted', 'text-muted'),
]

def fix_dark_mode():
    modified_files = 0
    for p in src_dir.rglob("*.vue"):
        text = p.read_text(encoding="utf-8")
        original_text = text
        
        for pattern, replacement in rules:
            text = re.sub(pattern, replacement, text)
            
        if text != original_text:
            p.write_text(text, encoding="utf-8")
            modified_files += 1
            print(f"✅ 已净化暗色模式: {p.name}")

    print(f"\n🎉 扫描完成！共优化了 {modified_files} 个文件。")

if __name__ == "__main__":
    fix_dark_mode()
