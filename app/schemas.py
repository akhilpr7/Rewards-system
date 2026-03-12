
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class RewardRequest(BaseModel):
    txn_id:      str
    user_id:     str
    merchant_id: str
    amount:      float = Field(gt=0)
    txn_type:    str
    ts:          Optional[datetime] = None


class RewardResponse(BaseModel):
    decision_id:    str
    policy_version: str
    reward_type:    str   # XP | CHECKOUT | GOLD
    reward_value:   int
    xp:             int
    reason_codes:   list[str]
    meta:           dict
