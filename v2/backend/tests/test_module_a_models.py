from app.db import models  # noqa: F401
from app.db.base import Base


def test_module_a_b_and_d_tables_are_registered() -> None:
    expected = {
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "customers",
        "product_categories",
        "products",
        "product_external_identifiers",
        "product_files",
        "file_registry",
        "app_settings",
        "audit_log",
        "orders",
        "order_items",
        "order_payments",
        "customer_advances",
        "customer_advance_allocations",
        "order_payment_refunds",
        "customer_advance_refunds",
        "finance_transactions",
        "production_jobs",
        "production_job_responsible_history",
    }
    assert expected <= set(Base.metadata.tables)
