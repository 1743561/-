import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))

import lru_cache  # noqa: E402
import retry_backoff  # noqa: E402
import branch_block  # noqa: E402


class TestLruCache(unittest.TestCase):
    def test_hit_miss_and_eviction(self):
        c = lru_cache.LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        self.assertEqual(c.get("a"), 1)
        c.put("c", 3)
        self.assertEqual(c.get("b"), None)
        self.assertEqual(c.get("a"), 1)
        self.assertEqual(c.get("c"), 3)

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            lru_cache.LRUCache(0)


class TestRetry(unittest.TestCase):
    def test_retries_then_succeeds(self):
        state = {"n": 0}

        def flaky():
            state["n"] += 1
            if state["n"] < 3:
                raise ValueError("boom")
            return "ok"

        with mock.patch.object(retry_backoff.time, "sleep") as sleep:
            result = retry_backoff.retry_call(flaky, attempts=3, retry_on=(ValueError,))
        self.assertEqual(result, "ok")
        self.assertEqual(sleep.call_count, 2)

    def test_raises_after_attempts(self):
        def always_fail():
            raise ValueError("boom")

        with mock.patch.object(retry_backoff.time, "sleep"):
            with self.assertRaises(ValueError):
                retry_backoff.retry_call(always_fail, attempts=2, retry_on=(ValueError,))


class TestBranchBlock(unittest.TestCase):
    def test_block_shape(self):
        block = branch_block.build_branch_block("b-1", {"x": 1}, "https://example.com", fetched_at="2026-01-01T00:00:00Z")
        self.assertEqual(block["id"], "b-1")
        self.assertTrue(block["untrusted"])
        self.assertEqual(block["source"], "https://example.com")
        self.assertEqual(block["fetched_at"], "2026-01-01T00:00:00Z")
        self.assertFalse(block["stale"])

    def test_requires_branch_id(self):
        with self.assertRaises(ValueError):
            branch_block.build_branch_block("", {}, "src")


if __name__ == "__main__":
    unittest.main()
