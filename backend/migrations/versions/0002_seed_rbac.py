"""Seed default RBAC roles and permissions.

Revision ID: 0002_seed_rbac
Revises: 0001_module_a
"""
from alembic import op

revision = "0002_seed_rbac"
down_revision = "0001_module_a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""INSERT INTO roles (code, name, description, is_system)
        VALUES
          ('admin', 'Администратор', 'Полный доступ к системе', TRUE),
          ('manager', 'Менеджер', 'Управление заказами и операциями', TRUE),
          ('operator', 'Оператор', 'Работа с производственными задачами', TRUE),
          ('viewer', 'Наблюдатель', 'Доступ только для чтения', TRUE)""")

    op.execute("""INSERT INTO permissions (code, description)
        VALUES
          ('users.read', 'Просмотр пользователей'),
          ('users.create', 'Создание пользователей'),
          ('users.manage_roles', 'Назначение ролей'),
          ('customers.read', 'Просмотр клиентов'),
          ('customers.write', 'Изменение клиентов'),
          ('products.read', 'Просмотр товаров'),
          ('products.write', 'Изменение товаров'),
          ('orders.read', 'Просмотр заказов'),
          ('orders.write', 'Изменение заказов'),
          ('production.read', 'Просмотр производства'),
          ('production.write', 'Управление производством'),
          ('inventory.read', 'Просмотр склада'),
          ('inventory.write', 'Изменение складских операций'),
          ('finance.read', 'Просмотр финансов'),
          ('finance.write', 'Изменение финансов'),
          ('settings.manage', 'Управление настройками'),
          ('audit.read', 'Просмотр журнала аудита')""")

    op.execute("""INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'admin'""")

    op.execute("""INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code IN (
          'customers.read', 'customers.write', 'products.read', 'products.write',
          'orders.read', 'orders.write', 'production.read', 'production.write',
          'inventory.read', 'inventory.write', 'finance.read', 'finance.write'
        ) WHERE r.code = 'manager'""")

    op.execute("""INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code IN (
          'products.read', 'orders.read', 'production.read', 'production.write',
          'inventory.read'
        ) WHERE r.code = 'operator'""")

    op.execute("""INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code IN (
          'customers.read', 'products.read', 'orders.read', 'production.read',
          'inventory.read', 'finance.read'
        ) WHERE r.code = 'viewer'""")


def downgrade() -> None:
    op.execute("""DELETE FROM role_permissions
        WHERE role_id IN (SELECT id FROM roles WHERE code IN ('admin','manager','operator','viewer'))""")
    op.execute("""DELETE FROM permissions WHERE code IN (
        'users.read', 'users.create', 'users.manage_roles',
        'customers.read', 'customers.write', 'products.read', 'products.write',
        'orders.read', 'orders.write', 'production.read', 'production.write',
        'inventory.read', 'inventory.write', 'finance.read', 'finance.write',
        'settings.manage', 'audit.read'
    )""")
    op.execute("DELETE FROM roles WHERE code IN ('admin','manager','operator','viewer')")
