from fastapi.testclient import TestClient

from shop.api import app
from shop.services import OrderService

client = TestClient(app, raise_server_exceptions=False)


def test_total():
    assert OrderService().total("pen", 3) == 30.0


def test_unknown_product_returns_404():
    response = client.post("/orders?name=car&quantity=1")
    assert response.status_code == 404
