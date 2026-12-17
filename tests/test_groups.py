import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.gate import (  # noqa: E402
    ToolSpec, capability_gate, filter_tools, is_unavailable_tool_call,
    parallel_tool_calls_allowed, split_parallel_and_serial, task_needs_gui,
)
from plugin1214.quality import (  # noqa: E402
    CallableVerifier, ConfidenceCalibrator, VerifierCalibrator, classify_task,
    compute_ece, decide_escalation, parse_confidence,
)
from plugin1214.execution import (  # noqa: E402
    choose_execution, clamp_tier, max_tier_for_budget, multi_chain_allowed,
)
from plugin1214.branch import (  # noqa: E402
    BranchRecord, BranchStats, branch_tool_allowed, build_branch_block,
    mode_spec, needs_side_agent, place_injection, prehook_result, side_agent_result,
)
from plugin1214.timeshift import (  # noqa: E402
    PeakRule, ShiftPolicy, SummaryState, classify_time_slot, delivery_semantics,
    resolve_summary, slot_priority,
)
from plugin1214.innovation import (  # noqa: E402
    AlignmentRecord, DivergenceBudget, InnovationBudgetTracker, alignment_score,
    allow_novelty_pruning, assign_split, can_start_divergence, layer_of,
    needs_human_novelty_review, novelty_score, prompt_allowed, tuning_allowed,
)


class GateTest(unittest.TestCase):
    def test_cua_gate(self):
        d = capability_gate("帮我打开浏览器点一下登录按钮")
        self.assertFalse(d.allowed)
        self.assertEqual(d.reason, "no_gui_environment")
        self.assertTrue(capability_gate("写一个 Python 函数").allowed)
        self.assertTrue(task_needs_gui("截个图看看"))

    def test_filter_tools(self):
        tools = [ToolSpec("read_file"), ToolSpec("search"), ToolSpec("cua_click", read_only=False, cua=True)]
        filtered = filter_tools(tools, cua_enabled=False)
        self.assertEqual([t.name for t in filtered], ["read_file", "search"])
        self.assertEqual(len(filter_tools(tools, cua_enabled=True)), 3)

    def test_unavailable_and_parallel(self):
        tools = [ToolSpec("read_file"), ToolSpec("search"), ToolSpec("write_file", side_effects=True)]
        self.assertTrue(is_unavailable_tool_call("cua_click", tools))
        self.assertFalse(is_unavailable_tool_call("search", tools))
        self.assertFalse(parallel_tool_calls_allowed(tools))
        parallel, serial = split_parallel_and_serial(tools)
        self.assertEqual([t.name for t in parallel], ["read_file", "search"])
        self.assertEqual([t.name for t in serial], ["write_file"])


class QualityTest(unittest.TestCase):
    def test_buckets(self):
        self.assertEqual(classify_task("帮我看看这个仓库找 bug").bucket, "repo")
        self.assertEqual(classify_task("写一个 python 函数").bucket, "code")
        self.assertEqual(classify_task("查一下这个数据是多少").bucket, "fact")
        self.assertEqual(classify_task("陪我聊聊心情").bucket, "conversation")
        self.assertEqual(classify_task("做一次财务报表").bucket, "unknown")

    def test_verifier_and_calibration(self):
        v = CallableVerifier("v1", "code", lambda artifact, ctx: {"passed": artifact == "ok", "checks": ["eq"]})
        r = v.verify("ok")
        self.assertTrue(r.passed)
        cal = VerifierCalibrator()
        for _ in range(19):
            cal.update("code", "v1", True, True)
        cal.update("code", "v1", False, True)  # 1 次误报
        st = cal.stats("code", "v1")
        self.assertEqual(st["labeled"], 20)
        self.assertAlmostEqual(st["fp_rate"], 1.0)
        self.assertTrue(cal.exceeds_max_fp("code", "v1", max_fp=0.01))

    def test_confidence(self):
        self.assertEqual(parse_confidence(structured=0.7), 0.7)
        self.assertEqual(parse_confidence(rubric="high"), 0.85)
        self.assertIsNone(parse_confidence(rubric="weird"))
        ece = compute_ece([(0.9, True), (0.1, False)])
        self.assertGreaterEqual(ece, 0)
        cc = ConfidenceCalibrator(min_samples=3)
        self.assertTrue(cc.is_cold_start)
        self.assertEqual(cc.calibrate(0.7), 0.7)
        cc.fit([(0.85, True), (0.2, False), (0.5, True), (0.5, False)])
        self.assertFalse(cc.is_cold_start)

    def test_escalation(self):
        self.assertEqual(decide_escalation(0, verify_failed=True).action, "escalate")
        self.assertEqual(decide_escalation(2, verify_failed=True).action, "stay")
        self.assertEqual(decide_escalation(1, verify_failed=True, retries_used=1).action, "stay")
        self.assertEqual(
            decide_escalation(0, confidence=0.1, confidence_threshold=0.5, cold_start=True).action,
            "verify_first",
        )
        self.assertEqual(
            decide_escalation(0, confidence=0.1, confidence_threshold=0.5).action, "escalate"
        )
        self.assertEqual(
            decide_escalation(1, confidence=0.9, confidence_threshold=0.5).action, "stay"
        )


class ExecutionTest(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(choose_execution("long_horizon", 2), "single_chain_longrun")
        self.assertFalse(multi_chain_allowed("long_horizon", 2))
        self.assertEqual(choose_execution("repo", 2), "request_level_parallel")
        self.assertTrue(multi_chain_allowed("repo", 2))
        self.assertEqual(choose_execution("repo", 1), "single_chain")
        self.assertEqual(choose_execution("code", 0, parallel_ready_tools=True), "intra_request_tool_parallel")
        self.assertEqual(choose_execution("code", 2, is_innovation=True), "request_level_parallel")

    def test_budget_tier(self):
        self.assertEqual(max_tier_for_budget(0.5), 2)
        self.assertEqual(max_tier_for_budget(0.85), 1)
        self.assertEqual(max_tier_for_budget(1.0), 0)
        self.assertEqual(clamp_tier(2, 0.85), 1)


class BranchTest(unittest.TestCase):
    def test_block_and_injection(self):
        block = build_branch_block("b1", {"v": 1}, "src", fetched_at="2026-01-01T00:00:00Z")
        self.assertTrue(block["untrusted"])
        msgs = place_injection([{"role": "system", "content": "sys"}], block)
        self.assertEqual(msgs[-1]["role"], "data")
        with self.assertRaises(ValueError):
            place_injection([], block, position="system")

    def test_tools_and_side_agent(self):
        self.assertTrue(branch_tool_allowed(ToolSpec("search")))
        self.assertFalse(branch_tool_allowed(ToolSpec("write_file", side_effects=True)))
        self.assertFalse(branch_tool_allowed(ToolSpec("cua_click", cua=True)))
        self.assertEqual(mode_spec("prehook").timeout_seconds, 8.0)
        self.assertEqual(mode_spec("side_agent").timeout_seconds, 15.0)
        self.assertTrue(needs_side_agent(300, 1))
        self.assertTrue(needs_side_agent(10, 3))
        self.assertFalse(needs_side_agent(10, 1))

    def test_timeouts_and_adoption(self):
        self.assertEqual(prehook_result(False, data={"a": 1})["status"], "ok")
        self.assertEqual(prehook_result(True, last_value={"a": 0})["status"], "timeout_stale")
        self.assertEqual(prehook_result(True)["status"], "timeout_missing")
        self.assertEqual(side_agent_result(True)["status"], "timeout")
        stats = BranchStats()
        stats.add(BranchRecord("b1", "prehook", tokens=10, compute_ms=5, adopted=True, bucket="fact"))
        stats.add(BranchRecord("b2", "prehook", tokens=10, compute_ms=5, adopted=False, bucket="fact"))
        self.assertAlmostEqual(stats.adoption_rate(), 0.5)
        self.assertEqual(stats.cost_per_adopted(), 30.0)
        self.assertEqual(stats.by_bucket()["fact"]["calls"], 2)


class TimeShiftTest(unittest.TestCase):
    def test_window_and_policy(self):
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 1, 3, 0)), "offpeak")
        holiday_rule = PeakRule(holidays=frozenset({"2026-01-01"}))
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 1, 10, 0), holiday_rule), "offpeak")
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 5, 10, 0)), "peak")
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 5, 12, 0)), "offpeak")
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 5, 15, 0)), "peak")
        self.assertEqual(classify_time_slot(dt.datetime(2026, 1, 3, 10, 0)), "offpeak")
        p = ShiftPolicy(enabled=False)
        self.assertEqual(p.should_defer("summary"), (False, "disabled_unverified"))
        p.enabled = True
        self.assertEqual(p.should_defer("summary"), (True, "defer"))
        self.assertEqual(p.should_defer("code_gen"), (False, "not_shiftable"))

    def test_delivery_and_summary(self):
        self.assertEqual(delivery_semantics("non_interactive_rerun"), "ledger_only")
        self.assertEqual(delivery_semantics("summary"), "deferred_cache")
        r = resolve_summary(SummaryState.PENDING, "old", "raw")
        self.assertEqual(r["source"], "old_stale")
        r2 = resolve_summary(SummaryState.FAILED, None, "raw")
        self.assertEqual(r2["source"], "raw_context")
        self.assertEqual(slot_priority(True, "offpeak"), "offpeak_priority")


class InnovationTest(unittest.TestCase):
    def test_layers(self):
        self.assertEqual(layer_of("code"), "L1")
        self.assertFalse(prompt_allowed("L1"))
        self.assertTrue(prompt_allowed("L2"))
        self.assertEqual(layer_of("verifier_template"), "L3")

    def test_novelty(self):
        score = novelty_score([1.0, 0.0], [[1.0, 0.0], [0.0, 1.0]])
        self.assertAlmostEqual(score, 0.0)
        self.assertIsNone(novelty_score([], []))
        self.assertTrue(needs_human_novelty_review())
        self.assertFalse(allow_novelty_pruning(True))
        self.assertTrue(allow_novelty_pruning(False))

    def test_split_and_budget(self):
        self.assertEqual(assign_split("2025-01-01", "2025-06-01"), "dev")
        self.assertEqual(assign_split("2025-07-01", "2025-06-01"), "holdout")
        self.assertEqual(assign_split("2025-07-01", "2025-06-01", canary=True), "canary")
        self.assertTrue(tuning_allowed("dev"))
        self.assertFalse(tuning_allowed("holdout"))
        b = DivergenceBudget(max_candidates=2)
        self.assertTrue(can_start_divergence(1, b))
        self.assertFalse(can_start_divergence(2, b))

    def test_alignment_and_tracker(self):
        self.assertAlmostEqual(alignment_score(["a", "b"], ["b", "c"]), 1 / 3)
        with self.assertRaises(ValueError):
            AlignmentRecord("t1", ["a"], ["b"], 0.5, use="kpi")
        t = InnovationBudgetTracker(max_compute_ms=100, max_tokens=50, max_variants=2)
        self.assertTrue(t.can_spend(10, 10))
        t.record(10, 10, accepted=True)
        self.assertEqual(t.cost_per_accepted(), 20.0)
        self.assertTrue(t.can_spend(10, 10, new_variants=1))
        t.record(90, 40, accepted=False)
        self.assertFalse(t.can_spend(1, 1))


if __name__ == "__main__":
    unittest.main()
