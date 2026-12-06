"""班次相关测试助手。

4.12.0 起不再自动开班：POS 首单、客户收款、日结页都不会凭空建钱箱。
测试要走到结账/关账分支，必须显式点钞开班。
"""


def open_cash_shift(client, usd: float = 0.0, bs: float = 0.0) -> dict:
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": usd, "opening_float_bs": bs},
    )
    assert res.status_code == 200, res.text
    return res.json()


def current_shift_id(client) -> int:
    body = open_cash_shift(client)
    return body["shift"]["id"]