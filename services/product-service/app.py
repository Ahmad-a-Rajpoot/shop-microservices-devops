"""Product service: catalogue and stock, stored in PostgreSQL."""
import hashlib
import os
import time

from flask import Flask, jsonify, request
from sqlalchemy import Column, Integer, MetaData, Numeric, String, Table, create_engine, func, select, update
from sqlalchemy.exc import SQLAlchemyError

from metrics import instrument

metadata = MetaData()
products = Table("products", metadata,
                 Column("id", Integer, primary_key=True),
                 Column("name", String(80), nullable=False),
                 Column("price", Numeric(10, 2), nullable=False),
                 Column("stock", Integer, nullable=False))

SEED = [
    {"id": 1, "name": "Mechanical Keyboard", "price": 45.00, "stock": 1000000},
    {"id": 2, "name": "Wireless Mouse", "price": 18.50, "stock": 1000000},
    {"id": 3, "name": "27 inch Monitor", "price": 189.99, "stock": 1000000},
    {"id": 4, "name": "USB-C Dock", "price": 62.00, "stock": 1000000},
    {"id": 5, "name": "HD Webcam", "price": 29.90, "stock": 1000000},
    {"id": 6, "name": "Limited Edition Headset", "price": 99.00, "stock": 0},
]


def price_signature(iterations):
    """CPU-bound work done on every catalogue request (signs the price list)."""
    return hashlib.pbkdf2_hmac("sha256", b"catalogue", b"price-list", iterations).hex()[:16]


def init_db(engine, attempts=30):
    for attempt in range(attempts):
        try:
            metadata.create_all(engine)
            with engine.begin() as conn:
                if conn.execute(select(func.count()).select_from(products)).scalar() == 0:
                    conn.execute(products.insert(), SEED)
            return
        except SQLAlchemyError:
            # Database still starting, or another replica created the rows first.
            if attempt == attempts - 1:
                raise
            time.sleep(2)


def create_app(database_url=None):
    app = Flask(__name__)
    engine = create_engine(database_url or os.environ["DATABASE_URL"], pool_pre_ping=True)
    init_db(engine)
    iterations = int(os.getenv("WORK_ITERATIONS", "20000"))
    instrument(app, "product-service")

    def as_dict(row):
        return {"id": row.id, "name": row.name, "price": float(row.price), "stock": row.stock}

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="product-service", version=os.getenv("APP_VERSION", "dev"))

    @app.get("/products")
    def list_products():
        with engine.connect() as conn:
            rows = conn.execute(select(products).order_by(products.c.id)).all()
        return jsonify(products=[as_dict(r) for r in rows], signature=price_signature(iterations))

    @app.get("/products/<int:product_id>")
    def get_product(product_id):
        with engine.connect() as conn:
            row = conn.execute(select(products).where(products.c.id == product_id)).first()
        return (jsonify(as_dict(row)), 200) if row else (jsonify(error="product not found"), 404)

    @app.post("/products/<int:product_id>/reserve")
    def reserve(product_id):
        quantity = (request.get_json(silent=True) or {}).get("quantity")
        if not isinstance(quantity, int) or quantity < 1:
            return jsonify(error="quantity must be a positive integer"), 400
        with engine.begin() as conn:
            row = conn.execute(select(products).where(products.c.id == product_id)).first()
            if not row:
                return jsonify(error="product not found"), 404
            changed = conn.execute(update(products)
                                   .where(products.c.id == product_id, products.c.stock >= quantity)
                                   .values(stock=products.c.stock - quantity)).rowcount
        if not changed:
            return jsonify(error="insufficient stock"), 409
        return jsonify(id=row.id, name=row.name, price=float(row.price))

    return app
