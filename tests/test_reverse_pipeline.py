import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import reverse_pipeline  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.seed import seed_all  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class ReversePipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_reverse_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "t.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_seed_produces_source_anchored_l2_l3(self):
        seed_all(self.store)
        report = reverse_pipeline.run(self.store, code_ids=["code-workspace-retry"])
        self.assertEqual(report["summary"]["created"], 2)
        ideas = self.store.list_ideas(code_id="code-workspace-retry")
        derived = [i for i in ideas if i["id"].startswith("idea-rev-")]
        self.assertEqual(len(derived), 2)
        self.assertTrue(all(any(e.startswith("anchor:") for e in i["evidence"]) for i in derived))
        self.assertEqual({i["extra"]["layer"] for i in derived}, {"L2", "L3"})

    def test_without_anchor_goes_to_pending(self):
        self.store.add_code({
            "id": "code-no-anchor", "title": "no anchor", "purpose": "test",
            "files": [{"path": "README.md", "content": "not python"}],
        })
        report = reverse_pipeline.run(self.store, code_ids=["code-no-anchor"])
        self.assertEqual(report["summary"]["created"], 0)
        self.assertEqual(report["summary"]["pending"], 1)

    def test_multi_source_rule_escalates_confidence(self):
        for i in (1, 2):
            self.store.add_code({
                "id": f"code-multi-{i}", "title": f"multi {i}", "purpose": "test",
                "contract": {"entry": "f", "rule_key": "same invariant", "guarantee": "g"},
                "files": [{"path": f"m{i}.py", "content": "def f():\n    return 1\n"}],
            })
        report = reverse_pipeline.run(self.store)
        multi = [x for x in report["created"] if x["multi_source"] >= 2]
        self.assertTrue(multi)
        self.assertTrue(all(x["confidence"] >= 0.7 for x in multi))


if __name__ == "__main__":
    unittest.main()
