import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import project  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class ProjectTest(unittest.TestCase):
    def test_project_id_is_stable_and_global_requires_explicit_word(self):
        a = project.project_info(WORKSPACE)
        b = project.project_info(WORKSPACE)
        self.assertEqual(a["project_id"], b["project_id"])
        self.assertTrue(a["project_id"].startswith("proj-"))
        current = project.judge_user_project("必须只用当前项目，不能跨项目", WORKSPACE)
        self.assertEqual(current["project_scope"], "current")
        self.assertTrue(current["constraints"])
        glob = project.judge_user_project("搜索所有项目的代码", WORKSPACE)
        self.assertEqual(glob["project_scope"], "global")

    def test_list_filters_other_project_and_allows_global(self):
        tmp = WORKSPACE / f"_tmp_project_test_{uuid.uuid4().hex[:8]}"
        tmp.mkdir(parents=True)
        store = Store(tmp / "t.db")
        try:
            for cid, pid in (("code-a", "proj-a"), ("code-b", "proj-b")):
                store.add_code({
                    "id": cid, "title": cid, "purpose": "test",
                    "extra": {"project_id": pid},
                    "files": [{"path": f"{cid}.py", "content": "def f():\n    return 1\n"}],
                })
            store.add_code({
                "id": "code-global", "title": "global", "purpose": "test",
                "extra": {"project_id": "proj-b", "project_scope": "global"},
                "files": [{"path": "g.py", "content": "def f():\n    return 1\n"}],
            })
            ids = {x["id"] for x in store.list_codes(project_id="proj-a")}
            self.assertIn("code-a", ids)
            self.assertIn("code-global", ids)
            self.assertNotIn("code-b", ids)
        finally:
            store.close()
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
