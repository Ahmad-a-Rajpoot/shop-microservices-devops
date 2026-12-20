"""Web frontend: renders the shop and calls the product and order services."""
import os
import socket

import requests
from flask import Flask, jsonify, render_template, request

from metrics import instrument


def create_app(http=requests):
    app = Flask(__name__)
    product_url = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5000")
    order_url = os.getenv("ORDER_SERVICE_URL", "http://order-service:5000")
    instrument(app, "frontend")

    def page(message=None, ok=True, status=200):
        try:
            products = http.get(f"{product_url}/products", timeout=10).json()["products"]
            orders = http.get(f"{order_url}/orders", timeout=10).json()["orders"]
        except (requests.RequestException, KeyError, ValueError):
            products, orders = [], []
            message, ok, status = "A backend service is unavailable.", False, 503
        return render_template("index.html", products=products, orders=orders, message=message, ok=ok,
                               version=os.getenv("APP_VERSION", "dev"), pod=socket.gethostname()), status

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="frontend", version=os.getenv("APP_VERSION", "dev"))

    @app.get("/")
    def index():
        return page()

    @app.post("/order")
    def order():
        try:
            payload = {"customer": request.form.get("customer", ""),
                       "product_id": int(request.form["product_id"]),
                       "quantity": int(request.form["quantity"])}
            reply = http.post(f"{order_url}/orders", json=payload, timeout=10)
        except (KeyError, ValueError):
            return page("Invalid order.", False, 400)
        except requests.RequestException:
            return page("Order service is unavailable.", False, 503)
        data = reply.json()
        if reply.status_code == 201:
            return page(f"Order #{data['id']} placed: {data['product']}, total ${data['total']:.2f}")
        return page(f"Order failed: {data.get('error', 'unknown error')}", False, reply.status_code)

    return app
