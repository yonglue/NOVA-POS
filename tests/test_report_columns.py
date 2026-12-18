"""报表列定义只允许一个来源：PDF 明细列的键/金额口径必须与 report_center.COLUMNS 对齐。

PDF 为了横向排版使用更紧凑的标签（如 “Base Bs.” 而不是 “Base (Bs.)”），
标签允许不同；但列键、顺序、金额格式必须来自同一份定义，避免两边漂移。
"""

import pytest

from app.services.report_center import COLUMNS
from app.services.report_export import PDF_DETAIL_COLUMNS


def test_pdf_detail_columns_match_shared_schema():
    for section, columns in PDF_DETAIL_COLUMNS.items():
        by_key = {column["key"]: column for column in COLUMNS[section]}
        keys = [column["key"] for column in columns]

        assert len(keys) == len(set(keys)), f"{section} 有重复列"
        for column in columns:
            key = column["key"]
            source = by_key.get(key)
            assert source is not None, f"{section}.{key} 不在 report_center.COLUMNS"
            expected_money = source["kind"] == "money" and key not in ("bcv_rate", "bcv_rate_audit")
            assert bool(column.get("money")) is expected_money, f"{section}.{key} 金额口径不一致"
            assert {"es", "zh", "en"} <= set(column), f"{section}.{key} 缺少语言标签"
            assert column["w"] > 0


def test_every_column_label_has_three_languages():
    for section, columns in COLUMNS.items():
        for column in columns:
            label = column["label"]
            assert label.get("es") and label.get("zh") and label.get("en"), (section, column)


def test_columns_have_unique_keys_per_section():
    for section, columns in COLUMNS.items():
        keys = [column["key"] for column in columns]
        assert len(keys) == len(set(keys)), section
