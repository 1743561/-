import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import harvest  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class HarvestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="_tmp_1214_harvest_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_classify_and_candidate_gate(self):
        self.assertEqual(harvest.classify("design by contract invariant"), "contract")
        cid = harvest.add_candidate(self.tmp, {
            "title": "x", "url": "https://example.com/x.py", "license": "MIT", "category": "contract",
        })
        cand = harvest.load_candidates(self.tmp)[0]
        self.assertEqual(cand["id"], cid)
        result = harvest.check_candidate(cand)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["checks"]["syntax"], "pending")

    def test_rejected_reason_and_weekly_report(self):
        cid = harvest.add_candidate(self.tmp, {"title": "bad", "url": "https://example.com/x.py"})
        harvest.reject_candidate(self.tmp, cid, "missing_license")
        report = harvest.weekly_report(self.tmp)
        self.assertEqual(report["candidate_pool"], 1)
        self.assertEqual(report["by_status"].get("rejected"), 1)
        self.assertEqual(report["failure_reasons"].get("missing_license"), 1)
        self.assertEqual(report["target_min"], 100)
        self.assertEqual(report["target_max"], 300)

    def test_weekly_report_counts_recent_code_and_target_fields(self):
        root = Path(tempfile.mkdtemp(prefix="_tmp_1214_harvest_db_", dir=str(WORKSPACE)))
        try:
            store = Store(root / "library.db")
            store.add_code({
                "title": "sample", "purpose": "contract test", "license": "MIT",
                "tags": ["contract", "auto_harvest"],
                "files": [{"path": "x.py", "content": "def x():\n    return 1\n"}],
            })
            store.close()
            report = harvest.weekly_report(root, root / "library.db")
            self.assertEqual(report["accepted_last_7d"], 1)
            self.assertEqual(report["accepted_by_category"]["contract"], 1)
            self.assertEqual(report["remaining_to_min"], 99)
            self.assertFalse(report["target_met"])
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
