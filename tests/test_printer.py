from app.services.printer import print_receipt


def test_print_receipt_handles_invalid_totals_and_multiline_order_no():
    assert print_receipt({"order_no": "D-1", "total_usd": None})["ok"] is True
    assert print_receipt({"order_no": "D-2", "total_usd": "not-a-number"})["ok"] is True
    assert print_receipt({"order_no": "D-3", "total_usd": "12.50"})["ok"] is True
    assert print_receipt({"order_no": "D-4\nFAKE", "total_usd": 5})["ok"] is True
