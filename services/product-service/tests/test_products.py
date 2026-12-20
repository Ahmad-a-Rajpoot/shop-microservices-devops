import pytest

from app import create_app, price_signature


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WORK_ITERATIONS", "10")
    return create_app(f"sqlite:///{tmp_path}/p.db").test_client()


def test_health(client):
    assert client.get("/health").json["status"] == "ok"


def test_catalogue_is_seeded(client):
    body = client.get("/products").json
    assert len(body["products"]) == 6
    assert body["signature"] == price_signature(10)


def test_unknown_product_returns_404(client):
    assert client.get("/products/999").status_code == 404


def test_reserve_reduces_stock(client):
    before = client.get("/products/1").json["stock"]
    assert client.post("/products/1/reserve", json={"quantity": 3}).status_code == 200
    assert client.get("/products/1").json["stock"] == before - 3


def test_reserve_out_of_stock_is_rejected(client):
    assert client.post("/products/6/reserve", json={"quantity": 1}).status_code == 409


@pytest.mark.parametrize("quantity", [0, -1, "2", None])
def test_reserve_rejects_bad_quantity(client, quantity):
    assert client.post("/products/1/reserve", json={"quantity": quantity}).status_code == 400


def test_metrics_endpoint(client):
    client.get("/products")
    assert b"http_requests_total" in client.get("/metrics").data
