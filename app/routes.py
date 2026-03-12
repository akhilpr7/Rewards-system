
from datetime import date, datetime
from fastapi import APIRouter
from datetime import datetime, timezone
from app import cache
from app.config import get_policy
from app.engine import decide
from app.schemas import RewardRequest, RewardResponse

router = APIRouter()

# Mock persona store — in production this calls a user-profile service
_PERSONAS = {
    "user_new_001": "NEW",   "user_new_002": "NEW",
    "user_ret_001": "RETURNING", "user_ret_002": "RETURNING",
    "user_pow_001": "POWER", "user_pow_002": "POWER",
}


@router.post("/reward/decide", response_model=RewardResponse)
def reward_decide(req: RewardRequest):
    policy = get_policy()

    # ── Idempotency: return stored response for duplicate requests ─────────
    idem_key = f"idem:{req.txn_id}:{req.user_id}:{req.merchant_id}"
    cached = cache.get(idem_key)
    if cached:
        return cached

    # ── Read context (cache-first for each) ────────────────────────────────
    persona = _get_persona(req.user_id, policy)

    today     = date.today().isoformat()
    cac_today = cache.get(f"cac:{req.user_id}:{today}") or 0.0

    last_reward_ts = cache.get(f"last_reward:{req.user_id}")

    # ── Core decision (pure, no I/O) ──────────────────────────────────────
    result = decide(
        txn_id=req.txn_id,
        user_id=req.user_id,
        merchant_id=req.merchant_id,
        amount=req.amount,
        txn_type=req.txn_type,
        ts = req.ts or datetime.now(timezone.utc),
        persona=persona,
        cac_today=cac_today,
        last_reward_ts=last_reward_ts,
        policy=policy,
    )

    # ── Side-effects (only on fresh decisions, not replays) ───────────────
    import time

    # Track monetary rewards toward daily CAC cap
    if result["reward_type"] != "XP" and result["reward_value"] > 0:
        cache.incr_float(f"cac:{req.user_id}:{today}", result["reward_value"])

    # Record timestamp for cooldown enforcement
    cache.set(f"last_reward:{req.user_id}", time.time(), ttl=86400)

    # Store result for idempotency replay
    cache.set(idem_key, result, ttl=policy["idempotency_ttl"])

    return result


@router.get("/health")
def health():
    return {
        "status": "ok",
        "cache_backend": cache.backend(),
        "policy_version": get_policy()["policy_version"],
    }


# ── Helpers ────────────────────────────────────────────────────────────────

def _get_persona(user_id: str, policy: dict) -> str:
    """Cache-first persona lookup. Falls back to RETURNING for unknown users."""
    key = f"persona:{user_id}"
    cached = cache.get(key)
    if cached:
        return cached
    persona = _PERSONAS.get(user_id, "RETURNING")
    cache.set(key, persona, ttl=300)  # 5-min persona cache
    return persona
