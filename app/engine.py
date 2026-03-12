
import hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid5

# Stable namespace for deterministic decision_id generation
_UUID_NS = UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def decide(
    *,
    txn_id:         str,
    user_id:        str,
    merchant_id:    str,
    amount:         float,
    txn_type:       str,
    ts:             datetime,
    persona:        str,
    cac_today:      float,
    last_reward_ts: float | None,
    policy:         dict,
) -> dict:

    reasons: list[str] = []

    # Deterministic decision_id — same transaction always gets same UUID
    decision_id = str(uuid5(_UUID_NS, f"{txn_id}:{user_id}:{merchant_id}"))

    # ── 1. Eligibility ────────────────────────────────────────────────────
    if txn_type.upper() not in [t.upper() for t in policy["eligible_txn_types"]]:
        reasons.append("INELIGIBLE_TXN_TYPE")
        return _zero(decision_id, policy, reasons, persona)

    if amount < policy["min_amount"]:
        reasons.append("BELOW_MIN_AMOUNT")
        return _zero(decision_id, policy, reasons, persona)

    # ── 2. Cooldown check ─────────────────────────────────────────────────
    if last_reward_ts is not None:
        now_ts = _to_timestamp(ts)
        elapsed = now_ts - last_reward_ts
        if elapsed < policy["cooldown_seconds"]:
            remaining = int(policy["cooldown_seconds"] - elapsed)
            reasons.append(f"COOLDOWN_ACTIVE:{remaining}s")
            return _zero(decision_id, policy, reasons, persona)

    # ── 3. CAC cap check ─────────────────────────────────────────────────
    cap = policy["daily_cac_cap"].get(persona, 200)
    force_xp = policy.get("prefer_xp_mode", False) or (cac_today >= cap)
    if cac_today >= cap:
        reasons.append("DAILY_CAC_CAP_EXCEEDED")

    # ── 4. Reward type selection ──────────────────────────────────────────
    reward_type = "XP" if force_xp else _pick_reward_type(txn_id, policy["reward_type_weights"])

    # ── 5. XP calculation ─────────────────────────────────────────────────
    xp = _calc_xp(amount, persona, policy)

    # ── 6. Reward value ───────────────────────────────────────────────────
    if reward_type == "XP":
        reward_value = xp
    elif reward_type == "CHECKOUT":
        reward_value = int(amount * 0.01)   # 1% cashback
    else:  # GOLD
        reward_value = int(amount * 0.005)  # 0.5% gold

    reasons.append(f"PERSONA_{persona}")
    reasons.append(f"REWARD_{reward_type}")

    return {
        "decision_id":    decision_id,
        "policy_version": policy["policy_version"],
        "reward_type":    reward_type,
        "reward_value":   reward_value,
        "xp":             xp,
        "reason_codes":   reasons,
        "meta":           {"persona": persona, "amount": amount},
    }


# ── Helpers ────────────────────────────────────────────────────────────────

def _calc_xp(amount: float, persona: str, policy: dict) -> int:
    """xp = min(amount × xp_per_rupee × multiplier, max_xp_per_txn)"""
    multiplier = policy["persona_multipliers"].get(persona, 1.0)
    raw = amount * policy["xp_per_rupee"] * multiplier
    return int(min(raw, policy["max_xp_per_txn"]))


def _pick_reward_type(txn_id: str, weights: dict) -> str:

    bucket = int(hashlib.md5(txn_id.encode()).hexdigest(), 16) % 100
    cumulative = 0.0
    for rtype, weight in weights.items():
        cumulative += weight * 100
        if bucket < cumulative:
            return rtype
    return list(weights.keys())[-1]


def _to_timestamp(dt: datetime) -> float:
    if dt.tzinfo is None:
        return dt.timestamp()
    return dt.replace(tzinfo=timezone.utc).timestamp()


def _zero(decision_id: str, policy: dict, reasons: list, persona: str) -> dict:

    return {
        "decision_id":    decision_id,
        "policy_version": policy["policy_version"],
        "reward_type":    "XP",
        "reward_value":   0,
        "xp":             0,
        "reason_codes":   reasons,
        "meta":           {"persona": persona},
    }
