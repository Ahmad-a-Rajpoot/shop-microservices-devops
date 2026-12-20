"""Workload generator. Set STAGES="users:seconds,..." for a stepped ramp."""
import os

from locust import HttpUser, LoadTestShape, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(8)
    def browse(self):
        self.client.get("/", name="GET /")

    @task(1)
    def order(self):
        self.client.post("/order", name="POST /order",
                         data={"customer": "locust", "product_id": "2", "quantity": "1"})


if os.getenv("STAGES"):
    class Stepped(LoadTestShape):
        steps = [tuple(map(int, s.split(":"))) for s in os.environ["STAGES"].split(",")]

        def tick(self):
            elapsed, end = self.get_run_time(), 0
            for users, seconds in self.steps:
                end += seconds
                if elapsed < end:
                    return users, 10
            return None
