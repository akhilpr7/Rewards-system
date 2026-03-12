
import random
import uuid
from locust import HttpUser, task, between, events


USERS     = ["user_ret_001", "user_ret_002", "user_pow_001", "user_new_001"]
MERCHANTS = ["merch_001", "merch_002", "merch_003"]
TXN_TYPES = ["PURCHASE", "SUBSCRIPTION", "TOPUP"]


class RewardUser(HttpUser):
    wait_time = between(0.001, 0.005)

    @task(8)
    def fresh_transaction(self):

        self.client.post("/reward/decide", json={
            "txn_id":      str(uuid.uuid4()),
            "user_id":     random.choice(USERS),
            "merchant_id": random.choice(MERCHANTS),
            "amount":      round(random.uniform(50, 2000), 2),
            "txn_type":    random.choice(TXN_TYPES),
        }, name="/reward/decide [fresh]")

    @task(2)
    def repeated_transaction(self):

        self.client.post("/reward/decide", json={
            "txn_id":      "load-test-fixed-idem",
            "user_id":     "user_ret_001",
            "merchant_id": "merch_001",
            "amount":      500.0,
            "txn_type":    "PURCHASE",
        }, name="/reward/decide [cached]")


@events.quitting.add_listener
def print_summary(environment, **_):
    s = environment.runner.stats.total
    print(f"\n{'─'*45}")
    print(f"  Requests : {s.num_requests}")
    print(f"  Failures : {s.num_failures}")
    print(f"  Avg (ms) : {s.avg_response_time:.1f}")
    print(f"  p95 (ms) : {s.get_response_time_percentile(0.95):.1f}")
    print(f"  p99 (ms) : {s.get_response_time_percentile(0.99):.1f}")
    print(f"  RPS      : {s.current_rps:.1f}")
    print(f"{'─'*45}\n")
