"""A+ 权限矩阵回归：动作拆分、旧总括权限兼容、岗位边界。"""

from app.deps import Actor, _has_permission
from app.models import ALL_PERMISSIONS, GRANTABLE_PERMISSIONS, RESERVED_PERMISSIONS


def actor(permissions, role="staff"):
    return Actor(username="qa", role=role, permissions=permissions)


def test_new_codes_are_registered():
    for code in (
        "procurement:create",
        "procurement:receive",
        "procurement:cancel",
        "procurement:pay",
        "procurement:suppliers",
        "parts:stock_adjust",
        "settings:rate_manage",
        "fiscal:manage",
        "fiscal:manual",
        # 历史兼容：口径 v5 起已无判定点，但权限码必须仍在，避免老员工档案丢权限。
        "fiscal:internal_sale",
        "sales:history_all",
        "clients:pii",
        "audit:view",
    ):
        assert code in ALL_PERMISSIONS

    # 审计是 super_admin 专属；audit:view 只保留给历史档案，不再允许新授予。
    assert RESERVED_PERMISSIONS == {"audit:view"}
    assert "audit:view" not in GRANTABLE_PERMISSIONS
    assert set(GRANTABLE_PERMISSIONS) == set(ALL_PERMISSIONS) - RESERVED_PERMISSIONS


def test_warehouse_can_receive_but_not_create_cancel_or_pay():
    warehouse = actor([
        "parts:view",
        "parts:stock_adjust",
        "procurement:view",
        "procurement:receive",
        "transactions:history",
    ])
    assert _has_permission(warehouse, "procurement:receive") is True
    assert _has_permission(warehouse, "procurement:create") is False
    assert _has_permission(warehouse, "procurement:cancel") is False
    assert _has_permission(warehouse, "procurement:pay") is False
    assert _has_permission(warehouse, "procurement:suppliers") is False
    assert _has_permission(warehouse, "settings:rate_manage") is False


def test_warehouse_can_adjust_stock_without_product_edit():
    warehouse = actor(["parts:view", "parts:stock_adjust"])
    assert _has_permission(warehouse, "parts:stock_adjust") is True
    assert _has_permission(warehouse, "parts:manage") is False


def test_cashier_cannot_change_bcv_rate():
    cashier = actor(["pos:access", "pos:checkout"])
    assert _has_permission(cashier, "settings:rate_manage") is False


def test_legacy_umbrella_permissions_keep_working():
    legacy_procurement = actor(["procurement:manage"])
    assert _has_permission(legacy_procurement, "procurement:create") is True
    assert _has_permission(legacy_procurement, "procurement:receive") is True
    assert _has_permission(legacy_procurement, "procurement:pay") is True

    legacy_parts = actor(["parts:manage"])
    assert _has_permission(legacy_parts, "parts:stock_adjust") is True

    legacy_settings = actor(["settings:manage"])
    assert _has_permission(legacy_settings, "settings:rate_manage") is True

    # 流水历史并入库存后，只给旧流水权限的账号仍要能进库存页读历史。
    legacy_history = actor(["transactions:history"])
    assert _has_permission(legacy_history, "parts:view") is True


def test_users_manage_no_longer_implies_audit_view():
    actor_with_users = actor(["users:manage"])
    assert _has_permission(actor_with_users, "audit:view") is False
    assert _has_permission(actor_with_users, "pos:refund") is False


def test_settings_manage_no_longer_implies_fiscal_admin():
    settings_only = actor(["settings:manage"])
    assert _has_permission(settings_only, "fiscal:manage") is False
    assert _has_permission(settings_only, "fiscal:manual") is False

    manager = actor(["settings:manage", "users:manage", "fiscal:manage", "fiscal:manual"], role="manager")
    assert _has_permission(manager, "fiscal:manage") is True
    assert _has_permission(manager, "fiscal:manual") is True


def test_admin_and_super_admin_bypass():
    assert _has_permission(actor([], role="admin"), "procurement:pay") is True
    assert _has_permission(actor([], role="super_admin"), "parts:manage") is True
