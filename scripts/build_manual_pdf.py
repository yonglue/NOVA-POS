"""把 docs/manuals/ 下的四份手册渲染为同名 PDF。

只支持手册实际用到的 Markdown 子集：# ~ ### 标题、段落、- 列表、1. 列表、
> 引用、| 表格 |、--- 分隔线、**粗体**、`代码`、- [ ] 复选框。

中文字体用 macOS 自带的 Songti.ttc（无需联网、无需额外安装）。
用法： ./.venv/bin/python scripts/build_manual_pdf.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent.parent
MANUALS_DIR = ROOT / "docs" / "manuals"
_APP_INIT = ROOT / "app" / "__init__.py"
_VERSION_MATCH = re.search(r'__version__\s*=\s*"([^"]+)"', _APP_INIT.read_text(encoding="utf-8"))
VERSION = _VERSION_MATCH.group(1) if _VERSION_MATCH else "unknown"

FONT_REG = "ManualSans"
FONT_BOLD = "ManualSans-Bold"
# Songti.ttc 子字体编号：6 = Songti SC Regular，1 = Songti SC Bold
CJK_CANDIDATES = [
    ("/System/Library/Fonts/Supplemental/Songti.ttc", 6, 1),
    ("/System/Library/Fonts/Supplemental/Songti.ttc", 0, 0),
]

INK = colors.HexColor("#14264A")
BODY = colors.HexColor("#1D2939")
MUTED = colors.HexColor("#667085")
ACCENT = colors.HexColor("#24406E")
CYAN = colors.HexColor("#00A6BF")

MANUALS = [
    {
        "file": "USER_MANUAL_ZH",
        "header": f"NOVA POS {VERSION} — 用户使用手册",
        "title": f"NOVA POS {VERSION} — 用户使用手册",
        "toc": "目录",
        "cover_note": "交付给客户的正式使用手册",
        "source_note": "源文件：docs/manuals/USER_MANUAL_ZH.md · 修改请改 Markdown 后重新生成",
        "fields": [
            "客户：______________________________",
            "RIF：__________________　　交付日期：______________",
            "实施人：______________________________",
        ],
    },
    {
        "file": "USER_MANUAL_ES",
        "header": f"NOVA POS {VERSION} — Manual del usuario",
        "title": f"NOVA POS {VERSION} — Manual del usuario",
        "toc": "Índice",
        "cover_note": "Documento oficial para el cliente final",
        "source_note": "Fuente: docs/manuals/USER_MANUAL_ES.md · Modificar el Markdown y regenerar el PDF",
        "fields": [
            "Cliente: ______________________________",
            "RIF: __________________　　Fecha de entrega: ______________",
            "Instalado por: ______________________________",
        ],
    },
    {
        "file": "OWNER_MANUAL_ZH",
        "header": f"NOVA POS {VERSION} — 自用交付与运维手册",
        "title": f"NOVA POS {VERSION} — 自用交付与运维手册",
        "toc": "目录",
        "cover_note": "内部资料 · 打包、交付、License、升级与故障排查",
        "source_note": "源文件：docs/manuals/OWNER_MANUAL_ZH.md · 仅供内部使用，不随客户交付",
        "fields": [
            "维护人：______________________________",
            "更新日期：______________　　当前构建：______________",
            "备注：本手册仅供内部使用，请勿交付给客户。",
        ],
    },
    {
        "file": "OWNER_MANUAL_ES",
        "header": f"NOVA POS {VERSION} — Manual de entrega y operación",
        "title": f"NOVA POS {VERSION} — Manual de entrega y operación",
        "toc": "Índice",
        "cover_note": "Uso interno · Empaquetado, entrega, licencia, actualización y soporte",
        "source_note": "Fuente: docs/manuals/OWNER_MANUAL_ES.md · Documento interno, no distribuir al cliente",
        "fields": [
            "Responsable: ______________________________",
            "Actualizado: ______________　　Compilación: ______________",
            "Nota: documento interno; no se entrega al cliente final.",
        ],
    },
]


def register_fonts() -> None:
    for path, idx_reg, idx_bold in CJK_CANDIDATES:
        if not Path(path).exists():
            continue

        pdfmetrics.registerFont(TTFont(FONT_REG, path, subfontIndex=idx_reg))
        try:
            pdfmetrics.registerFont(TTFont(FONT_BOLD, path, subfontIndex=idx_bold))
        except Exception:
            pdfmetrics.registerFont(TTFont(FONT_BOLD, path, subfontIndex=idx_reg))
        pdfmetrics.registerFontFamily(
            FONT_REG, normal=FONT_REG, bold=FONT_BOLD, italic=FONT_REG, boldItalic=FONT_BOLD
        )
        return
    sys.exit("找不到可用的中文字体（Songti.ttc）")


def styles() -> dict[str, ParagraphStyle]:
    base = dict(fontName=FONT_REG, wordWrap="CJK", splitLongWords=1)
    return {
        "title": ParagraphStyle("title", fontName=FONT_BOLD, fontSize=24, leading=31,
                                textColor=INK, alignment=TA_LEFT, spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle", **base, textColor=MUTED, fontSize=11, leading=17.5),
        "h2": ParagraphStyle("h2", fontName=FONT_BOLD, fontSize=16, leading=22, textColor=INK,
                             spaceBefore=16, spaceAfter=7),
        "h3": ParagraphStyle("h3", fontName=FONT_BOLD, fontSize=12.5, leading=18, textColor=ACCENT,
                             spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("body", **base, textColor=BODY, fontSize=10.2, leading=16.5, alignment=TA_JUSTIFY,
                               spaceAfter=6),
        "bullet": ParagraphStyle("bullet", **base, textColor=BODY, fontSize=10.2, leading=16, leftIndent=14,
                                 bulletIndent=4, spaceAfter=2),
        "tocHead": ParagraphStyle("tocHead", fontName=FONT_BOLD, fontSize=16, leading=22,
                                  textColor=INK, spaceBefore=0, spaceAfter=7),
        "quote": ParagraphStyle("quote", **base, fontSize=10, leading=16, textColor=ACCENT,
                                leftIndent=8, rightIndent=8, borderColor=colors.HexColor("#B8C7DB"),
                                borderWidth=0.5, borderPadding=6, spaceAfter=8),
        "cell": ParagraphStyle("cell", **base, textColor=BODY, fontSize=9.2, leading=14),
        "cellhead": ParagraphStyle("cellhead", fontName=FONT_BOLD, fontSize=9.4, leading=14,
                                   textColor=INK, wordWrap="CJK"),
    }


ST = styles()
CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*(.+?)\*\*")


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = CODE.sub(lambda m: m.group(1), text)   # 反引号先去掉，避免包住 ** 造成错配
    return BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", text)


class ManualDoc(BaseDocTemplate):
    def __init__(self, *args, header: str, **kwargs):
        self.header = header
        super().__init__(*args, **kwargs)

    def afterFlowable(self, flowable) -> None:  # noqa: D102
        if isinstance(flowable, Paragraph) and flowable.style.name in {"h2", "h3"}:
            text = flowable.getPlainText()
            level = 0 if flowable.style.name == "h2" else 1
            self.notify("TOCEntry", (level, text, self.page))
            key = f"sec-{self.page}-{abs(hash(text)) % 100000}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=False)


def build_paragraphs(lines: list[str]) -> list:
    flow = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i].rstrip()
        line = raw.strip()

        if not line:
            i += 1
            continue

        if line.startswith("<!--"):
            i += 1
            continue

        if line == "---":
            flow.append(Spacer(1, 4 * mm))
            i += 1
            continue

        # 表格
        if line.startswith("|"):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            flow.append(make_table(block))
            continue

        if line.startswith("### "):
            flow.append(Paragraph(inline(line[4:]), ST["h3"]))
            i += 1
            continue

        if line.startswith("## "):
            flow.append(Paragraph(inline(line[3:]), ST["h2"]))
            i += 1
            continue

        if line.startswith("# "):
            flow.append(Paragraph(inline(line[2:]), ST["title"]))
            i += 1
            continue

        if line.startswith("> ") or line == ">":
            buf = []
            while i < n and (lines[i].strip().startswith(">") or lines[i].strip() == ">"):
                content = lines[i].strip().lstrip(">").strip()
                if content:
                    buf.append(content)
                i += 1
            flow.append(Paragraph("<br/>".join(inline(x) for x in buf), ST["quote"]))
            continue

        if line.startswith("- [ ] ") or line == "- [ ]":
            text = "☐ " + line[6:].strip()
            flow.append(Paragraph(inline(text), ST["bullet"]))
            i += 1
            continue

        if line.startswith("- "):
            flow.append(Paragraph(inline("• " + line[2:]), ST["bullet"]))
            i += 1
            continue

        if re.match(r"^\d+\.\s", line):
            flow.append(Paragraph(inline(line), ST["bullet"]))
            i += 1
            continue

        # 普通段落：把连续行合并
        buf = [line]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith(("#", "|", ">")) or nxt.startswith("- ") or
                    re.match(r"^\d+\.\s", nxt) or nxt == "---"):
                break
            buf.append(nxt)
            i += 1
        flow.append(Paragraph(inline(" ".join(buf)), ST["body"]))
    return flow


def make_table(block: list[str]) -> Table:
    rows = []
    for line in block:
        if re.match(r"^\|[\s\-:|]+\|$", line):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append(cells)
    if not rows:
        return Table([[""]])

    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]

    widths = []
    for c in range(cols):
        longest = max(len(r[c]) for r in rows)
        widths.append(longest)
    total = sum(widths) or 1
    usable = 174 * mm
    col_widths = [max(usable * w / total, 26 * mm) for w in widths]
    scale = usable / sum(col_widths)
    col_widths = [w * scale for w in col_widths]

    data = []
    for r_i, row in enumerate(rows):
        style = ST["cellhead"] if r_i == 0 else ST["cell"]
        data.append([Paragraph(inline(c), style) for c in row])

    table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F9")),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#C7D2E4")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#E4E7EC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def decorate(canv, doc: ManualDoc, header: str) -> None:
    canv.saveState()
    canv.setStrokeColor(colors.HexColor("#E4E7EC"))
    canv.setLineWidth(0.5)
    canv.line(18 * mm, A4[1] - 15 * mm, A4[0] - 18 * mm, A4[1] - 15 * mm)
    canv.setFont(FONT_REG, 8)
    canv.setFillColor(MUTED)
    canv.drawString(18 * mm, A4[1] - 13 * mm, header)
    canv.drawRightString(A4[0] - 18 * mm, 12 * mm, f"{doc.page}")
    canv.restoreState()


def build_manual(cfg: dict) -> None:
    src = MANUALS_DIR / f"{cfg['file']}.md"
    out = MANUALS_DIR / f"{cfg['file']}.pdf"
    text = src.read_text(encoding="utf-8")
    lines = text.splitlines()

    doc = ManualDoc(
        str(out), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=22 * mm, bottomMargin=20 * mm,
        title=cfg["title"], author="NOVA POS", header=cfg["header"],
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([
        PageTemplate(id="main", frames=[frame], onPage=lambda canv, d: decorate(canv, d, cfg["header"]))
    ])

    cut = next((i for i, ln in enumerate(lines) if ln.startswith("## ")), 0)
    story = []
    icon = ROOT / "frontend" / "public" / "brand" / "windows" / "nova-icon-1024.png"
    if icon.exists():
        story.append(Spacer(1, 24 * mm))
        img = Image(str(icon), width=24 * mm, height=24 * mm)
        img.hAlign = "LEFT"
        story.append(img)
        story.append(Spacer(1, 8 * mm))
    story.extend(build_paragraphs(lines[:cut]))
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="34%", thickness=2.2, color=CYAN, spaceBefore=2, spaceAfter=10))
    story.append(Paragraph(inline(cfg["cover_note"]), ST["subtitle"]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(inline(cfg["source_note"]), ST["subtitle"]))
    story.append(Spacer(1, 32 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6,
                            color=colors.HexColor("#E4E7EC"), spaceBefore=0, spaceAfter=10))
    for field in cfg["fields"]:
        story.append(Paragraph(inline(field), ST["body"]))
    story.append(PageBreak())

    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("toc0", fontName=FONT_BOLD, fontSize=10.5, leading=20, textColor=INK),
        ParagraphStyle("toc1", fontName=FONT_REG, fontSize=9.5, leading=17, textColor=MUTED,
                       leftIndent=14),
    ]
    story.append(Paragraph(cfg["toc"], ST["tocHead"]))
    story.append(toc)
    story.append(Spacer(1, 4 * mm))

    story.append(PageBreak())
    story.extend(build_paragraphs(lines[cut:]))
    doc.multiBuild(story)
    print(f"已生成 {out.relative_to(ROOT)}  ({out.stat().st_size / 1024:.0f} KB, {doc.page} 页)")


def main() -> None:
    register_fonts()
    missing = [cfg["file"] for cfg in MANUALS if not (MANUALS_DIR / f"{cfg['file']}.md").exists()]
    if missing:
        sys.exit(f"缺少手册源文件：{', '.join(missing)}")
    for cfg in MANUALS:
        build_manual(cfg)


if __name__ == "__main__":
    main()