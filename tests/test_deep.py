import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.store import Store  # noqa: E402
from plugin1214.seed import seed_all  # noqa: E402
from plugin1214.ledger import CostLedger, CostRecord  # noqa: E402
from plugin1214.versioning import detect_version, parse_version_echo  # noqa: E402
from plugin1214.quality import classify_task, decide_escalation, ConfidenceCalibrator  # noqa: E402
from plugin1214.gate import capability_gate  # noqa: E402
from plugin1214.branch import BranchRecord, BranchStats, build_branch_block, place_injection  # noqa: E402
from plugin1214.timeshift import ShiftPolicy, SummaryState, resolve_summary  # noqa: E402
from plugin1214.innovation import InnovationBudgetTracker, novelty_score  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402


class DeepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_deep_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "library.db")
        self.ledger = CostLedger(self.tmp / "ledger.jsonl")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_end_to_end_pipeline_1214(self):
        # 版本：只认 1214，1017 已删除
        d = detect_version(echo={"model": "deepseek-1214"})
        self.assertEqual(d.model_version, "1214")
        self.assertIsNone(parse_version_echo("deepseek-1017"))
        with self.assertRaises(ValueError):
            CostRecord(req_id="old", model_version="1017").validate()

        # 代码库 + 成功/失败源
        seed_all(self.store)
        self.assertEqual(self.store.stats()["codes"], 3)
        self.assertEqual(self.store.stats()["ideas"], 8)
        self.store.annotate_outcome("code-workspace-lru", "failure", "deep test 追加失败源", source="deep-test")
        self.assertEqual(self.store.get_code("code-workspace-lru")["failure_count"], 2)
        self.assertTrue(self.store.list_ideas(query="LRU"))

        # 分桶 + CUA 闸门
        self.assertEqual(classify_task("帮我修这个 python 函数的报错").bucket, "code")
        self.assertEqual(classify_task("打开浏览器点一下登录").bucket, "unknown")
        gate = capability_gate("打开浏览器并截图")
        self.assertFalse(gate.allowed)

        # 账本：1214 记录写入并聚合；unknown 排除
        self.ledger.append(CostRecord(req_id="r1", model_version="1214", task_bucket="code", tier=0, input_tokens=10))
        self.ledger.append(CostRecord(req_id="r2", model_version="1214", task_bucket="fact", tier=1, input_tokens=20))
        self.ledger.append(CostRecord(req_id="r3", model_version="unknown", task_bucket="unknown", tier=0, input_tokens=30))
        agg = self.ledger.aggregate()
        self.assertEqual(agg["1214"]["requests"], 2)
        self.assertEqual(agg["1214"]["input_tokens"], 30)
        self.assertNotIn("unknown", agg)
        self.assertTrue(self.ledger.policy_update_allowed("1214"))

        # 升档策略
        self.assertEqual(decide_escalation(0, verify_failed=True).action, "escalate")
        self.assertEqual(decide_escalation(2, verify_failed=True).action, "stay")
        cc = ConfidenceCalibrator(min_samples=2)
        cc.fit([(0.9, True), (0.1, False)])
        self.assertFalse(cc.is_cold_start)

        # 支流注入与采纳
        block = build_branch_block("b1", {"v": 1}, "src")
        msgs = place_injection([{"role": "system", "content": "s"}], block)
        self.assertEqual(msgs[-1]["role"], "data")
        stats = BranchStats()
        stats.add(BranchRecord("b1", "prehook", tokens=10, compute_ms=5, adopted=True, bucket="fact"))
        stats.add(BranchRecord("b2", "prehook", tokens=10, compute_ms=5, adopted=False, bucket="fact"))
        self.assertAlmostEqual(stats.adoption_rate(), 0.5)

        # 时移与摘要回退
        self.assertEqual(ShiftPolicy(enabled=False).should_defer("summary"), (False, "disabled_unverified"))
        self.assertEqual(resolve_summary(SummaryState.PENDING, "old", "raw")["source"], "old_stale")

        # 创新预算与新奇性
        score = novelty_score([1.0, 0.0], [[1.0, 0.0]])
        self.assertAlmostEqual(score, 0.0)
        t = InnovationBudgetTracker(max_compute_ms=100, max_tokens=100, max_variants=2)
        t.record(30, 20, accepted=True)
        self.assertEqual(t.cost_per_accepted(), 50.0)

    def test_stress_ledger_aggregate(self):
        for i in range(500):
            self.ledger.append(CostRecord(
                req_id=f"req-{i}",
                model_version="1214" if i % 5 else "unknown",
                tier=i % 3,
                task_bucket="code" if i % 2 else "fact",
                input_tokens=1,
            ))
        agg = self.ledger.aggregate()
        self.assertEqual(agg["1214"]["requests"], 400)
        self.assertEqual(agg["1214"]["input_tokens"], 400)
        self.assertEqual(self.ledger.stats()["records"], 500)


if __name__ == "__main__":
    unittest.main()
