
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
import pytest
from app import cache

# Force in-memory backend for these tests
cache._redis = None


class TestCacheGetSet:
    def test_set_and_get(self):
        cache.set("test:key1", "hello", ttl=60)
        assert cache.get("test:key1") == "hello"

    def test_missing_key_returns_none(self):
        assert cache.get("test:nonexistent_xyz") is None

    def test_stores_dict(self):
        data = {"reward_type": "XP", "xp": 150}
        cache.set("test:dict1", data, ttl=60)
        assert cache.get("test:dict1") == data

    def test_stores_number(self):
        cache.set("test:num1", 42.5, ttl=60)
        assert cache.get("test:num1") == 42.5

    def test_expired_key_returns_none(self):
        cache.set("test:expire1", "vanish", ttl=1)
        time.sleep(1.1)
        assert cache.get("test:expire1") is None

    def test_overwrite_existing_key(self):
        cache.set("test:overwrite", "first", ttl=60)
        cache.set("test:overwrite", "second", ttl=60)
        assert cache.get("test:overwrite") == "second"


class TestIncrFloat:
    def test_increments_from_zero(self):
        val = cache.incr_float("test:cac:user1", 50.0)
        assert val == 50.0

    def test_increments_existing_value(self):
        cache.set("test:cac:user2", 100.0, ttl=60)
        val = cache.incr_float("test:cac:user2", 50.0)
        assert val == 150.0

    def test_multiple_increments(self):
        cache.incr_float("test:cac:user3", 100.0)
        cache.incr_float("test:cac:user3", 75.0)
        val = cache.incr_float("test:cac:user3", 25.0)
        assert val == 200.0
