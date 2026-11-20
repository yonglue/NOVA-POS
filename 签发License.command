#!/bin/bash
# 双击运行：打开终端并进入 License 签发向导
set -e
cd "$(dirname "$0")/.."

if [ ! -x ".venv/bin/python" ]; then
  echo "找不到 .venv/bin/python，请先进入项目根目录创建虚拟环境。"
  read -n 1 -s -r -p "按任意键关闭..."
  exit 1
fi

./.venv/bin/python scripts/make_license.py

echo
read -n 1 -s -r -p "按任意键关闭..."
