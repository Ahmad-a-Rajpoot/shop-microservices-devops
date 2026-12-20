import requests

from app import create_app


class Reply:
    def __init__(self, body, status=200):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class FakeBackends:
    def get(self, url, **kwargs):
        if url.endswith("/products"):
            return Reply({"products": [{"id": 1, "name": "Wireless Mouse", "price": 18.5, "stock": 5}]})
        return Reply({"orders": []})

    def post(self, url, **kwargs):
        return Reply({"id": 7, "product": "Wireless Mouse", "total": 37.0}, 201)


class Down:
    def get(self, url, **kwargs):
        raise requests.ConnectionError()


def test_home_lists_products():
    page = create_app(FakeBackends()).test_client().get("/")
    assert page.status_code == 200 and b"Wireless Mouse" in page.data


def test_order_shows_confirmation():
    client = create_app(FakeBackends()).test_client()
    page = client.post("/order", data={"customer": "Ali", "product_id": "1", "quantity": "2"})
    assert b"Order #7 placed" in page.data


def test_invalid_form():
    client = create_app(FakeBackends()).test_client()
    assert client.post("/order", data={"customer": "Ali"}).status_code == 400


def test_backend_down_gives_503():
    assert create_app(Down()).test_client().get("/").status_code == 503
