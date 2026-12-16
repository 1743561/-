import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.versioning import (  # noqa: E402
    VersionDecision,
    VersionTracker,
    detect_version,
    normalize_caller_tag,
    parse_version_echo,
)
from plugin1214.ledger import CostLedger, CostRecord  # noqa: E402
from plugin1214.config import default_config, load_config  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402


class VersioningTest(unittest.TestCase):
    def test_echo_first(self):
        d = detect_version(echo={"model_version": "1214"}, caller_tag="not-a-version")
        self.assertEqual((d.model_version, d.source, d.mode), ("1214", "response_echo", "versioned"))

    def test_nested_echo_and_model_name(self):
        self.assertEqual(parse_version_echo({"response": {"model": "deepseek-1214"}}), "1214")
        self.assertIsNone(parse_version_echo("deepseek-1017"))

    def test_caller_tag_fallback(self):
        d = detect_version(echo=None, caller_tag="deepseek-1214")
        self.assertEqual((d.model_version, d.source), ("1214", "caller_tag"))
        self.assertEqual(normalize_caller_tag(" v1214 "), "1214")
        self.assertIsNone(normalize_caller_tag("something-else"))
        self.assertIsNone(normalize_caller_tag("deepseek-1017"))

    def test_unknown_rules_mode_and_alert(self):
        d = detect_version()
        self.assertTrue(d.is_unknown)
        self.assertEqual(d.mode, "rules_only")
        tracker = VersionTracker(threshold=3)
        self.assertFalse(tracker.observe(d))
        self.assertFalse(tracker.observe(d))
        self.assertTrue(tracker.observe(d))
        self.assertEqual(tracker.streak, 3)
        self.assertFalse(tracker.observe(VersionDecision("1214", "caller_tag", "versioned")))
        self.assertEqual(tracker.streak, 0)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_ledger_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.ledger = CostLedger(self.tmp / "ledger.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_record_validate_and_roundtrip(self):
        rec = CostRecord(req_id="r1", model_version="1214", task_bucket="code", tier=1,
                         input_tokens=10, output_tokens=5, compute_ms=120)
        self.ledger.append(rec)
        got = self.ledger.read_all()
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].req_id, "r1")
        with self.assertRaises(ValueError):
            CostRecord(req_id="bad", model_version="9999").validate()
        with self.assertRaises(ValueError):
            CostRecord(req_id="bad", tier=9).validate()

    def test_version_isolation(self):
        self.ledger.append(CostRecord(req_id="a", model_version="1214", tier=0, input_tokens=10))
        self.ledger.append(CostRecord(req_id="b", model_version="1214", tier=1, input_tokens=20))
        self.ledger.append(CostRecord(req_id="d", model_version="unknown", tier=0, input_tokens=40))
        agg = self.ledger.aggregate()
        self.assertNotIn("unknown", agg)
        self.assertEqual(agg["1214"]["requests"], 2)
        self.assertEqual(agg["1214"]["input_tokens"], 30)
        self.assertTrue(agg["1214"]["policy_update_allowed"])
        self.assertFalse(self.ledger.policy_update_allowed("1017"))
        self.assertFalse(self.ledger.policy_update_allowed("unknown"))
        self.assertTrue(self.ledger.policy_update_allowed("1214"))
        with self.assertRaises(ValueError):
            CostRecord(req_id="x", model_version="1017").validate()

    def test_stats(self):
        self.ledger.append(CostRecord(req_id="a", model_version="1214", time_slot="offpeak"))
        s = self.ledger.stats()
        self.assertEqual(s["records"], 1)
        self.assertEqual(s["by_time_slot"]["offpeak"], 1)


class ConfigTest(unittest.TestCase):
    def test_defaults_and_placeholders(self):
        c = default_config()
        self.assertEqual(c.get("plugin.target_model"), "deepseek-flash")
        self.assertEqual(c.get("cua.enabled"), False)
        self.assertIn("cost_governor.budget.per_day_tokens", c.placeholder_values())
        self.assertEqual(c.get("quality.buckets")[-1], "unknown")

    def test_deep_merge(self):
        tmp = WORKSPACE / f"_tmp_cfg_{uuid.uuid4().hex[:8]}.json"
        tmp.write_text('{"cua": {"enabled": true}, "plugin": {"profile": "lite_30"}}', encoding="utf-8")
        try:
            c = load_config(tmp)
            self.assertTrue(c.get("cua.enabled"))
            self.assertTrue(c.get("cua.task_gate"))
            self.assertEqual(c.get("plugin.profile"), "lite_30")
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
