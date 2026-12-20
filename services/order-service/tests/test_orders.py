import pytest
import requests

from app import create_app


class Reply:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class FakeProducts:
    """Stands in for the product service."""

    def __init__(self, status=200, body=None, fail=False):
        self.reply = Reply(status, body or {"id": 1, "name": "Mouse", "price": 18.5})
        self.fail = fail

    def post(self, url, **kwargs):
        if self.fail:
            raise requests.ConnectionError()
        return self.reply


def make(tmp_path, http):
    return create_app(f"sqlite:///{tmp_path}/o.db", "http://products", http).test_client()


ORDER = {"customer": "Ali", "product_id": 1, "quantity": 2}


def test_order_is_saved_with_total(tmp_path):
    client = make(tmp_path, FakeProducts())
    created = client.post("/orders", json=ORDER)
    assert created.status_code == 201
    assert created.json["total"] == 37.0
    assert client.get("/orders").json["orders"][0]["customer"] == "Ali"


def test_insufficient_stock_is_passed_through(tmp_path):
    client = make(tmp_path, FakeProducts(409, {"error": "insufficient stock"}))
    assert client.post("/orders", json=ORDER).status_code == 409
    assert client.get("/orders").json["orders"] == []


def test_product_service_down(tmp_path):
    assert make(tmp_path, FakeProducts(fail=True)).post("/orders", json=ORDER).status_code == 503


@pytest.mark.parametrize("bad", [{"customer": ""}, {"quantity": 0}, {"product_id": "1"}])
def test_invalid_order(tmp_path, bad):
    assert make(tmp_path, FakeProducts()).post("/orders", json={**ORDER, **bad}).status_code == 400
