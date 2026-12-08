"""角色 → 权限预设（后端单一真源）。

前端 `utils/staffPermissions.js` 有一份同名副本用于新建员工时自动打勾，
但后端必须自己有一份：否则任何不经过界面的调用（脚本、导入、API）
都能造出「店长没有成本权限」或「收银员有退款权限」的账号。

两套重点预设（与《NOVA POS 优化总纲》第 4 批一致）：

  * manager   店长：能看成本（data:cost_view）与利润（data:profit_view），
              但成本只读——真正改价仍受 pos:price_override 与管理员密码约束。
  * cashier   收银员：只看自己（无 sales:history_all / financial:view），
              因此 data_scope() 落到 own，订单、班次、流水都只返回本人。
"""

ROLE_TEMPLATES: dict[str, list[str]] = {
    "staff": [
        "pos:access",
        "pos:checkout",
        "parts:view",
        "clients:view",
    ],
    "cashier": [
        "pos:access",
        "pos:checkout",
        "pos:hold",
        "parts:view",
        "clients:view",
        "clients:edit",
        "fiado:pay",
        "fiscal:internal_sale",
    ],
    "warehouse": [
        "parts:view",
        "parts:stock_adjust",
        "procurement:view",
        "procurement:receive",
        "transactions:history",
    ],
    "manager": [
        "pos:access",
        "pos:checkout",
        "pos:refund",
        "pos:hold",
        "pos:discount",
        "pos:price_override",
        "parts:view",
        "parts:manage",
        "parts:stock_adjust",
        "parts:import",
        "clients:view",
        "clients:manage",
        "clients:edit",
        "fiado:pay",
        "quotations:export",
        "procurement:view",
        "procurement:create",
        "procurement:receive",
        "procurement:cancel",
        "procurement:pay",
        "procurement:suppliers",
        "financial:view",
        "financial:manage",
        "data:cost_view",
        "data:profit_view",
        "sales:history_all",
        "clients:pii",
        "shift:report",
        "shift:manage",
        "transactions:history",
        "settings:manage",
        "settings:rate_manage",
        "users:manage",
        "fiscal:manage",
        "fiscal:manual",
        "fiscal:internal_sale",
        "payroll:view",
        "payroll:manage",
        "payroll:approve",
        "payroll:pay",
        "accounting:view",
        "accounting:manage",
        "accounting:reissue",
        "accounting:export",
    ],
    "accountant": [
        "parts:view",
        "clients:view",
        "quotations:export",
        "procurement:view",
        "procurement:pay",
        "financial:view",
        "financial:manage",
        "data:cost_view",
        "data:profit_view",
        "sales:history_all",
        "clients:pii",
        "shift:report",
        "transactions:history",
        "payroll:view",
        "payroll:approve",
        "accounting:view",
        "accounting:manage",
        "accounting:reissue",
        "accounting:export",
    ],
}


def template_for(role: str) -> list[str]:
    """未知角色回落到 staff，绝不返回空列表（空列表 = 新账号什么都干不了）。"""
    return list(ROLE_TEMPLATES.get(role, ROLE_TEMPLATES["staff"]))


def assert_templates_use_known_permissions(known: list[str]) -> None:
    """启动自检：模板里出现拼错的权限会让岗位静默少权限。"""
    allowed = set(known)
    for role, permissions in ROLE_TEMPLATES.items():
        unknown = [p for p in permissions if p not in allowed]
        if unknown:
            raise ValueError(f"Role template '{role}' has unknown permissions: {unknown}")
