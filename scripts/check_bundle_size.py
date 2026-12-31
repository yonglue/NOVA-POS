#!/usr/bin/env python3
import gzip
import json
import re
import sys
from pathlib import Path

FIRST_SCREEN_TOTAL_KB = 120
# 2026-11-22：Nómina 薪资档案/审批/逐人付款增加约 2 KB gzip，预算 720→725。
# 2026-12-08：4.12.3 打印/作废/条码收口，754 KB，预算 735→760。
# 2026-12-09：客户税务身份与设备身份收口，769 KB，预算 760→780。
# 2026-12-22：移动端库存作业/标签/批量建品/催收工作台收口，925 KB，预算 780→940。
# 2026-12-28：4.12.9 收口（打印格式模板编辑器约 88 KB + vue-query 约 22 KB + qrcode-generator 约 14 KB 等新能力），1135 KB，预算 940→1150。
# 2026-12-29：4.12.9 收尾优化（移动端 zxing 懒加载 / vue-query 接入 / 审计与性能修复）后 1150.6 KB，预算 1150→1170。
# 2026-12-31：图表改用轻量 SVG 后移除 ECharts，总 JS 1254.3→1079.5 KB，预算恢复 1170。
ALL_JS_KB = 1170
ALL_CSS_KB = 120
# 2026-12-31：排除 Pos 子弹层 / 打印模板编辑器 / 财税收银子块后 756.2→674.4 KB。
SW_PRECACHE_KB = 700
SW_PRECACHE_FORBIDDEN = (
    "/vendor-zxing-",
    "/PosView-",
    "/PrintTemplatesPanel-",
    "/TemplateEditorModal-",
    "/FiscalCashierView-",
    "/FiscalInvoiceView-",
    "/WholesaleOrderView-",
    "/PosShiftModal-",
    "/PosHistoryModal-",
    "/PosReceivablesModal-",
    "/QuotationHistoryModal-",
    "/ShiftClosePanel-",
    "/ClientFormModal-",
)


def gz_size(p: Path) -> int:
    return len(gzip.compress(p.read_bytes(), 9)) if p.exists() else 0


def main(dist_dir: str) -> int:
    dist = Path(dist_dir)
    index = dist / "index.html"
    if not index.exists():
        print(f"ERROR: not found {index}, run npm run build first")
        return 1

    html = index.read_text(encoding="utf-8")
    scripts = re.findall(r'<script[^>]+src="([^"]+\.js)"', html)
    styles = re.findall(r'<link[^>]+href="([^"]+\.css)"', html)

    def resolve(u: str) -> Path:
        return dist / u.lstrip("/")

    first_screen_kb = sum(gz_size(resolve(u)) for u in scripts + styles) / 1024
    all_js_kb = sum(gz_size(p) for p in dist.rglob("*.js")) / 1024
    all_css_kb = sum(gz_size(p) for p in dist.rglob("*.css")) / 1024

    print("Bundle size (gzip):")
    print(f"  First screen: {first_screen_kb:6.1f} KB  (limit {FIRST_SCREEN_TOTAL_KB})")
    print(f"  All JS      : {all_js_kb:6.1f} KB  (limit {ALL_JS_KB})")
    print(f"  All CSS     : {all_css_kb:6.1f} KB  (limit {ALL_CSS_KB})")

    fail = False
    if first_screen_kb > FIRST_SCREEN_TOTAL_KB:
        print(f"FAIL: first screen over {FIRST_SCREEN_TOTAL_KB} KB")
        fail = True
    if all_js_kb > ALL_JS_KB:
        print(f"FAIL: all JS over {ALL_JS_KB} KB")
        fail = True
    if all_css_kb > ALL_CSS_KB:
        print(f"FAIL: all CSS over {ALL_CSS_KB} KB")
        fail = True

    manifest_path = dist / "sw-assets.json"
    if manifest_path.exists():
        urls = json.loads(manifest_path.read_text(encoding="utf-8"))
        precache_kb = sum(
            gz_size(dist / u.lstrip("/")) for u in urls if isinstance(u, str)
        ) / 1024
        print(
            f"  SW precache : {precache_kb:6.1f} KB  (limit {SW_PRECACHE_KB}, "
            f"{len(urls)} files)"
        )
        if precache_kb > SW_PRECACHE_KB:
            print(f"FAIL: SW precache over {SW_PRECACHE_KB} KB")
            fail = True
        leaked = sorted(
            u for u in urls
            if isinstance(u, str) and any(tok in u for tok in SW_PRECACHE_FORBIDDEN)
        )
        if leaked:
            print("FAIL: lazy assets leaked into SW precache: " + ", ".join(leaked))
            fail = True

    if fail:
        return 1
    print("OK: bundle within limits")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "frontend/dist"))
