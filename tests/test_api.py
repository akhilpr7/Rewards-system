"""
test_api.py — Integration tests for the HTTP layer.

Uses FastAPI's TestClient — no running server needed.
Tests that the full request/response cycle works correctly,
including idempotency behaviour end-to-end.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def txn(**overrides):
    base = dict(
        txn_id="txn_api_001", user_id="user_ret_001",
        merchant_id="merch_001", amount=300.0, txn_type="PURCHASE",
    )
    base.update(overrides)
    return base


# ── Health check ──────────────────────────────────────────────────────────

class TestHealth:
    def test_returns_ok(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_includes_policy_version(self):
        r = client.get("/health")
        assert "policy_version" in r.json()

    def test_includes_cache_backend(self):
        r = client.get("/health")
        assert r.json()["cache_backend"] in ("redis", "memory")


# ── Happy path ────────────────────────────────────────────────────────────

class TestRewardDecide:
    def test_returns_200(self):
        r = client.post("/reward/decide", json=txn(txn_id="happy_001"))
        assert r.status_code == 200

    def test_response_has_all_fields(self):
        r = client.post("/reward/decide", json=txn(txn_id="fields_001")).json()
        for field in ["decision_id", "policy_version", "reward_type",
                      "reward_value", "xp", "reason_codes", "meta"]:
            assert field in r

    def test_reward_type_is_valid(self):
        r = client.post("/reward/decide", json=txn(txn_id="type_001")).json()
        assert r["reward_type"] in ("XP", "CHECKOUT", "GOLD")

    def test_xp_is_non_negative(self):
        r = client.post("/reward/decide", json=txn(txn_id="xp_001")).json()
        assert r["xp"] >= 0

    def test_reward_value_non_negative(self):
        r = client.post("/reward/decide", json=txn(txn_id="val_001")).json()
        assert r["reward_value"] >= 0


# ── Idempotency ───────────────────────────────────────────────────────────

class TestIdempotency:
    def test_same_request_same_decision_id(self):
        payload = txn(txn_id="idem_test_001")
        r1 = client.post("/reward/decide", json=payload).json()
        r2 = client.post("/reward/decide", json=payload).json()
        assert r1["decision_id"] == r2["decision_id"]

    def test_same_request_same_reward_type(self):
        payload = txn(txn_id="idem_test_002")
        results = [client.post("/reward/decide", json=payload).json() for _ in range(3)]
        assert results[0]["reward_type"] == results[1]["reward_type"] == results[2]["reward_type"]

    def test_different_txn_ids_are_independent(self):
        r1 = client.post("/reward/decide", json=txn(txn_id="diff_001")).json()
        r2 = client.post("/reward/decide", json=txn(txn_id="diff_002")).json()
        assert r1["decision_id"] != r2["decision_id"]


# ── Validation ────────────────────────────────────────────────────────────

class TestValidation:
    def test_missing_txn_id_returns_422(self):
        payload = txn()
        del payload["txn_id"]
        r = client.post("/reward/decide", json=payload)
        assert r.status_code == 422

    def test_negative_amount_returns_422(self):
        r = client.post("/reward/decide", json=txn(amount=-100))
        assert r.status_code == 422

    def test_zero_amount_returns_422(self):
        r = client.post("/reward/decide", json=txn(amount=0))
        assert r.status_code == 422
