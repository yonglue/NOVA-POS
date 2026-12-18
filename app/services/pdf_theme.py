"""A4 PDF 统一视觉主题：字体用 Noto Sans，深色文字 + 浅底细框。

只统一颜色、线宽与表头/行底色；各单据自己的列结构、行高和分页规则保持不变。
"""

from reportlab.lib import colors

INK = colors.HexColor("#0f172a")
INK_SOFT = colors.HexColor("#475569")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#cbd5e1")
LINE_SOFT = colors.HexColor("#e2e8f0")
HEAD_BG = colors.HexColor("#fafbfd")
ZEBRA = colors.HexColor("#fcfdfe")
BLOCK_BG = colors.HexColor("#f7f9fc")
BAND_BG = colors.HexColor("#f2f5f9")

GRID_WIDTH = 0.3
HEAD_UNDERLINE_WIDTH = 0.45
BOX_WIDTH = 0.45

# 语义色保持克制：只在金额/状态需要强调时使用。
DANGER = colors.HexColor("#b91c1c")
SUCCESS = colors.HexColor("#047857")
