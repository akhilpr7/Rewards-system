

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from datetime import datetime, timezone
from app.engine import decide, _calc_xp, _pick_reward_type

# Load real policy so tests reflect actual config
import json
with open("policy.json") as f:
    POLICY = json.load(f)

NOW = datetime(2024, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


def req(**overrides):
    """Base valid request — override only what you're testing."""
    base = dict(
        txn_id="txn_001", user_id="user_001", merchant_id="merch_001",
        amount=500.0, txn_type="PURCHASE", ts=NOW,
        persona="RETURNING", cac_today=0.0, last_reward_ts=None,
        policy=POLICY,
    )
    base.update(overrides)
    return base


# ── XP Calculation ────────────────────────────────────────────────────────

class TestXP:
    def test_returning_user(self):
        assert _calc_xp(100.0, "RETURNING", POLICY) == 150   # 100×1.5×1.0

    def test_power_user(self):
        assert _calc_xp(100.0, "POWER", POLICY) == 300       # 100×1.5×2.0

    def test_new_user(self):
        assert _calc_xp(100.0, "NEW", POLICY) == 225         # 100×1.5×1.5

    def test_capped_at_max(self):
        assert _calc_xp(10_000.0, "POWER", POLICY) == 500    # capped


# ── Determinism ───────────────────────────────────────────────────────────

class TestDeterminism:
    def test_same_input_same_decision_id(self):
        r = req()
        assert decide(**r)["decision_id"] == decide(**r)["decision_id"]

    def test_same_input_same_reward_type(self):
        r = req()
        assert decide(**r)["reward_type"] == decide(**r)["reward_type"]

    def test_reward_type_stable_across_calls(self):
        for _ in range(10):
            assert _pick_reward_type("fixed_seed", POLICY["reward_type_weights"]) == \
                   _pick_reward_type("fixed_seed", POLICY["reward_type_weights"])

    def test_different_txn_different_decision_id(self):
        assert decide(**req(txn_id="aaa"))["decision_id"] != \
               decide(**req(txn_id="bbb"))["decision_id"]


# ── Eligibility ───────────────────────────────────────────────────────────

class TestEligibility:
    def test_ineligible_txn_type_gives_zero(self):
        result = decide(**req(txn_type="REFUND"))
        assert result["reward_value"] == 0
        assert "INELIGIBLE_TXN_TYPE" in result["reason_codes"]

    def test_below_min_amount_gives_zero(self):
        result = decide(**req(amount=5.0))
        assert result["reward_value"] == 0
        assert "BELOW_MIN_AMOUNT" in result["reason_codes"]

    def test_exactly_min_amount_is_eligible(self):
        result = decide(**req(amount=POLICY["min_amount"]))
        assert "BELOW_MIN_AMOUNT" not in result["reason_codes"]


# ── CAC Cap ───────────────────────────────────────────────────────────────

class TestCACCap:
    def test_cap_exceeded_forces_xp(self):
        cap = POLICY["daily_cac_cap"]["RETURNING"]
        result = decide(**req(cac_today=cap + 1))
        assert result["reward_type"] == "XP"
        assert "DAILY_CAC_CAP_EXCEEDED" in result["reason_codes"]

    def test_cap_exceeded_xp_still_positive(self):
        cap = POLICY["daily_cac_cap"]["RETURNING"]
        result = decide(**req(cac_today=cap + 1, amount=200.0))
        assert result["xp"] > 0

    def test_under_cap_allows_monetary(self):
        result = decide(**req(cac_today=0.0))
        assert "DAILY_CAC_CAP_EXCEEDED" not in result["reason_codes"]

    def test_power_user_has_higher_cap(self):
        assert POLICY["daily_cac_cap"]["POWER"] > POLICY["daily_cac_cap"]["RETURNING"]


# ── Cooldown ──────────────────────────────────────────────────────────────

class TestCooldown:
    def test_blocks_reward_when_too_soon(self):
        last_ts = NOW.timestamp() - 10  # 10s ago, cooldown = 30s
        result = decide(**req(ts=NOW, last_reward_ts=last_ts))
        assert result["reward_value"] == 0
        assert any("COOLDOWN_ACTIVE" in rc for rc in result["reason_codes"])

    def test_allows_reward_after_cooldown(self):
        last_ts = NOW.timestamp() - 60  # 60s ago, cooldown = 30s
        result = decide(**req(ts=NOW, last_reward_ts=last_ts))
        assert not any("COOLDOWN_ACTIVE" in rc for rc in result["reason_codes"])

    def test_no_cooldown_on_first_transaction(self):
        result = decide(**req(last_reward_ts=None))
        assert not any("COOLDOWN_ACTIVE" in rc for rc in result["reason_codes"])
