#!/bin/bash
# 在 Finder 中双击，打开图形化开发控制台。
cd "$(dirname "$0")" || exit 1
exec ./scripts/dev gui
