
import json
import os
from functools import lru_cache


POLICY_PATH = os.getenv("POLICY_PATH", "policy.json")


@lru_cache(maxsize=1)
def get_policy() -> dict:
   #Load and cache policy config. Called once at startup
    with open(POLICY_PATH) as f:
        return json.load(f)
