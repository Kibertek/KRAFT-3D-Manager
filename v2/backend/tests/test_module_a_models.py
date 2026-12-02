from app.db import models  # noqa: F401
from app.db.base import Base


def test_module_a_tables_are_registered() -> None:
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
    }
    assert expected <= set(Base.metadata.tables)
