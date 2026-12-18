"""A4/80mm 工资条共用的格式和排版辅助。"""

from __future__ import annotations


def slip_amount(value, symbol: str) -> str:
    value = float(value or 0)
    if abs(value) < 0.005:
        return "—"
    return f"{symbol} {value:,.2f}" if symbol else f"{value:,.2f}"


def slip_fit(canvas, text, font: str, size: float, width: float) -> str:
    text = "" if text is None else str(text)
    if canvas.stringWidth(text, font, size) <= width:
        return text
    suffix = "…"
    while text and canvas.stringWidth(text + suffix, font, size) > width:
        text = text[:-1]
    return text + suffix


def slip_wrap(
    canvas,
    text,
    font: str,
    size: float,
    width: float,
    max_lines: int = 2,
) -> list[str]:
    words = ("" if text is None else str(text)).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if canvas.stringWidth(candidate, font, size) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = slip_fit(canvas, lines[-1] + "…", font, size, width)
    return lines
