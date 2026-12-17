import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.store import Store  # noqa: E402
from plugin1214.seed import seed_all  # noqa: E402
from plugin1214.safety import WORKSPACE, FISH_HOME, assert_not_fish, assert_workspace_write  # noqa: E402


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_lib_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "test.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_code_and_outcomes(self):
        cid = self.store.add_code({
            "id": "code-t1",
            "title": "demo",
            "purpose": "用于测试",
            "tags": ["a", "b"],
            "files": [{"path": "demo.py", "content": "def f():\n    return 1\n"}],
            "outcomes": [{"result": "success", "task": "t", "source": "unit"}],
        })
        self.assertEqual(cid, "code-t1")
        self.store.annotate_outcome(cid, "failure", "坏用例", source="review", evidence="ev")
        got = self.store.get_code(cid)
        self.assertEqual(got["success_count"], 1)
        self.assertEqual(got["failure_count"], 1)
        self.assertEqual(len(got["files"]), 1)
        self.assertEqual(got["files"][0]["content"], "def f():\n    return 1\n")
        self.assertEqual(len(self.store.list_codes(query="demo")), 1)
        self.assertEqual(len(self.store.list_codes(tag="b")), 1)

    def test_idea_validation(self):
        with self.assertRaises(ValueError):
            self.store.add_idea({"title": "x", "key_insight": "y", "kind": "reverse_derived"})
        with self.assertRaises(ValueError):
            self.store.add_idea({"title": "x", "key_insight": "y", "kind": "open_source_core"})

    def test_seed_and_search(self):
        counts = seed_all(self.store)
        self.assertEqual(counts["codes"], 3)
        self.assertEqual(counts["ideas"], 8)
        stats = self.store.stats()
        self.assertEqual(stats["codes"], 3)
        self.assertEqual(stats["ideas"], 8)
        self.assertEqual(stats["ideas_by_kind"]["reverse_derived"], 3)
        self.assertEqual(stats["ideas_by_kind"]["open_source_core"], 5)
        self.assertGreaterEqual(stats["success"], 3)
        self.assertGreaterEqual(stats["failure"], 3)
        # 搜索
        self.assertTrue(self.store.list_ideas(query="LRU"))
        self.assertTrue(self.store.list_ideas(kind="open_source_core", query="pytest"))
        self.assertTrue(self.store.list_ideas(code_id="code-workspace-lru"))
        # 幂等
        seed_all(self.store)
        self.assertEqual(self.store.stats()["codes"], 3)

    def test_export_import_roundtrip(self):
        seed_all(self.store)
        out = self.tmp / "export"
        self.store.export_jsonl(out)
        other = Store(self.tmp / "other.db")
        try:
            r1 = other.import_jsonl(out / "codes.jsonl")
            r2 = other.import_jsonl(out / "ideas.jsonl")
            self.assertEqual(r1["codes"], 3)
            self.assertEqual(r2["ideas"], 8)
            self.assertEqual(other.stats()["links"], 3)
            self.assertEqual(other.get_code("code-workspace-lru")["outcomes"][0]["result"], "success")
        finally:
            other.close()

    def test_fts5_index_and_search(self):
        self.assertTrue(self.store.fts5_available)
        seed_all(self.store)
        n = self.store.conn.execute(
            "SELECT COUNT(*) FROM code_fts WHERE code_fts MATCH ?", ("LRU",)
        ).fetchone()[0]
        self.assertGreater(n, 0)
        self.assertTrue(self.store.list_codes(query="LRU"))
        self.assertTrue(self.store.list_ideas(query="LRU"))

    def test_safety_guards(self):
        outside = Path(tempfile.gettempdir()) / "1214-outside-test.db"
        with self.assertRaises(PermissionError):
            assert_not_fish(FISH_HOME / "x.txt")
        with self.assertRaises(PermissionError):
            assert_workspace_write(outside)
        with self.assertRaises(PermissionError):
            Store(FISH_HOME / "lib.db")
        with self.assertRaises(PermissionError):
            Store(outside)


if __name__ == "__main__":
    unittest.main()
