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

    def test_third_party_missing_import_is_info_not_issue(self):
        self.store.add_code({
            "id": "code-bad-import",
            "title": "bad import",
            "purpose": "test",
            "files": [{"path": "bad.py", "content": "import definitely_missing_module_xyz\n"}],
        })
        report = code_review.review(self.store, apply=True)
        found = [x for x in report["issues"] if x["code_id"] == "code-bad-import"]
        self.assertEqual(found, [])
        info = [x for x in report["infos"] if x["code_id"] == "code-bad-import"]
        self.assertIn("unverified_dependency:definitely_missing_module_xyz", info[0]["info"])
        self.assertNotIn("needs_review", self.store.get_code("code-bad-import")["tags"])

    def test_setup_whitelist_todo_and_local_import_are_info(self):
        self.store.add_code({
            "id": "code-context-info",
            "title": "context info",
            "purpose": "test",
            "source_repo": "https://github.com/acme/myrepo",
            "files": [{"path": "myrepo-HEAD/mypkg/util.py",
                       "content": "import setuptools\nimport distutils\nfrom mypkg import thing\n# TODO later\n"}],
        })
        report = code_review.review(self.store, apply=True)
        self.assertFalse([x for x in report["issues"] if x["code_id"] == "code-context-info"])
        info = [x for x in report["infos"] if x["code_id"] == "code-context-info"][0]["info"]
        self.assertTrue(any(i.startswith("local_module_context:") for i in info))
        self.assertIn("info:todo_marker", info)
        self.assertNotIn("needs_review", self.store.get_code("code-context-info")["tags"])

    def test_hard_issue_still_flags(self):
        self.store.add_code({
            "id": "code-hard", "title": "hard", "purpose": "test",
            "files": [{"path": "hard.py", "content": "def broken(:\n"}],
        })
        report = code_review.review(self.store, apply=True)
        found = [x for x in report["issues"] if x["code_id"] == "code-hard"]
        self.assertTrue(found and any(i.startswith("syntax_error") for i in found[0]["issues"]))
        self.assertIn("needs_review", self.store.get_code("code-hard")["tags"])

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
