from app.main import app


def test_module_a_routes_are_registered() -> None:
    paths = {route.path for route in app.routes}
    assert "/api/v1/module-a/customers" in paths
    assert "/api/v1/module-a/categories" in paths
    assert "/api/v1/module-a/products" in paths
