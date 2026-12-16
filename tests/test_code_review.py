import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import code_review  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class CodeReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_review_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "test.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_import_is_flagged(self):
        self.store.add_code({
            "id": "code-bad-import",
            "title": "bad import",
            "purpose": "test",
            "files": [{"path": "bad.py", "content": "import definitely_missing_module_xyz\n"}],
        })
        report = code_review.review(self.store, apply=True)
        found = [x for x in report["issues"] if x["code_id"] == "code-bad-import"]
        self.assertEqual(len(found), 1)
        self.assertIn("missing_import:definitely_missing_module_xyz", found[0]["issues"])
        self.assertIn("needs_review", self.store.get_code("code-bad-import")["tags"])

    def test_clean_code_not_flagged(self):
        self.store.add_code({
            "id": "code-clean",
            "title": "clean",
            "purpose": "test",
            "files": [{"path": "clean.py", "content": "def add(a, b):\n    return a + b\n"}],
        })
        report = code_review.review(self.store, apply=True)
        self.assertFalse([x for x in report["issues"] if x["code_id"] == "code-clean"])


if __name__ == "__main__":
    unittest.main()
