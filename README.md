# Reward Decision Service

Decides what reward (XP / Cashback / Gold) a user gets for a transaction.

## Quick Start

```bash
# Start Redis + API
docker compose up -d 

# Test it
curl -X POST http://localhost:8000/reward/decide \
  -H "Content-Type: application/json" \
  -d '{"txn_id":"txn_001","user_id":"user_pow_001","merchant_id":"merch_001","amount":500,"txn_type":"PURCHASE"}'

# Health check
curl http://localhost:8000/health
```

## Run Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Load Test

```bash
locust -f load_test/locustfile.py --host=http://localhost:8000 \
       --users=50 --spawn-rate=10 --run-time=30s --headless
```

## Sample Response

```json
{
  "decision_id":    "6ba7b810-...",
  "policy_version": "v1.0",
  "reward_type":    "XP",
  "reward_value":   500,
  "xp":             500,
  "reason_codes":   ["PERSONA_POWER", "REWARD_XP"],
  "meta":           {"persona": "POWER", "amount": 500.0}
}
```


