"""Order service: records orders after reserving stock through the product service."""
import os
import time

import requests
from flask import Flask, jsonify, request
from sqlalchemy import Column, Integer, MetaData, Numeric, String, Table, create_engine, select
from sqlalchemy.exc import SQLAlchemyError

from metrics import instrument

metadata = MetaData()
orders = Table("orders", metadata,
               Column("id", Integer, primary_key=True, autoincrement=True),
               Column("customer", String(80), nullable=False),
               Column("product", String(80), nullable=False),
               Column("quantity", Integer, nullable=False),
               Column("total", Numeric(12, 2), nullable=False))


def init_db(engine, attempts=30):
    for attempt in range(attempts):
        try:
            metadata.create_all(engine)
            return
        except SQLAlchemyError:
            if attempt == attempts - 1:
                raise
            time.sleep(2)


def create_app(database_url=None, product_url=None, http=requests):
    app = Flask(__name__)
    engine = create_engine(database_url or os.environ["DATABASE_URL"], pool_pre_ping=True)
    init_db(engine)
    product_url = product_url or os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5000")
    instrument(app, "order-service")

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="order-service", version=os.getenv("APP_VERSION", "dev"))

    @app.get("/orders")
    def list_orders():
        with engine.connect() as conn:
            rows = conn.execute(select(orders).order_by(orders.c.id.desc()).limit(20)).all()
        return jsonify(orders=[{"id": r.id, "customer": r.customer, "product": r.product,
                                "quantity": r.quantity, "total": float(r.total)} for r in rows])

    @app.post("/orders")
    def create_order():
        data = request.get_json(silent=True) or {}
        customer = str(data.get("customer", "")).strip()
        product_id, quantity = data.get("product_id"), data.get("quantity")
        if not customer or len(customer) > 80:
            return jsonify(error="customer name is required"), 400
        if not isinstance(product_id, int) or not isinstance(quantity, int) or quantity < 1:
            return jsonify(error="product_id and a positive quantity are required"), 400
        try:
            reply = http.post(f"{product_url}/products/{product_id}/reserve",
                              json={"quantity": quantity}, timeout=5)
        except requests.RequestException:
            return jsonify(error="product service unavailable"), 503
        if reply.status_code != 200:
            return jsonify(reply.json()), reply.status_code
        product = reply.json()
        total = round(product["price"] * quantity, 2)
        with engine.begin() as conn:
            order_id = conn.execute(orders.insert().values(
                customer=customer, product=product["name"], quantity=quantity, total=total)).inserted_primary_key[0]
        return jsonify(id=order_id, product=product["name"], total=total), 201

    return app
