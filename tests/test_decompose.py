import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import decompose  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class DecomposeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_decompose_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "test.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_static_decomposition_flags_risks_without_executing(self):
        self.store.add_code({
            "id": "code-ext-risk", "title": "ext", "purpose": "test",
            "source_kind": "open_source", "source_repo": "https://github.com/acme/risky",
            "files": [{"path": "risky.py",
                       "content": "import subprocess\nclass Tool:\n    def run(self):\n        subprocess.run(['x'])\n"}],
        })
        report = decompose.run(self.store)
        item = next(x for x in report["items"] if x["code_id"] == "code-ext-risk")
        self.assertIn("process_or_dynamic_exec", item["risk_flags"])
        self.assertTrue(item["classes"])
        self.assertIn("decomposed", self.store.get_code("code-ext-risk")["tags"])
        self.assertIn("external_untrusted", self.store.get_code("code-ext-risk")["tags"])


if __name__ == "__main__":
    unittest.main()
