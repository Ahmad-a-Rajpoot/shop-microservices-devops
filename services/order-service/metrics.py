"""Request count and latency metrics exposed at /metrics for Prometheus."""
import time

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency", ["service", "endpoint"],
                    buckets=(.01, .025, .05, .1, .25, .5, 1, 2.5, 5, 10))


def instrument(app, service):
    @app.before_request
    def start():
        g.start = time.perf_counter()

    @app.after_request
    def record(response):
        endpoint = request.url_rule.rule if request.url_rule else "unknown"
        if endpoint not in ("/metrics", "/health"):
            REQUESTS.labels(service, request.method, endpoint, response.status_code).inc()
            LATENCY.labels(service, endpoint).observe(time.perf_counter() - g.start)
        return response

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
