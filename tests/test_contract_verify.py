import shutil
import sys
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import contract_verify  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.seed import seed_all  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class ContractVerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_contract_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "test.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_seed_contracts_pass_in_isolated_runner(self):
        seed_all(self.store)
        report = contract_verify.run(self.store)
        self.assertEqual(report["summary"]["eligible"], 3)
        self.assertEqual(report["summary"]["passed"], 3)
        self.assertEqual(report["summary"]["failed"], 0)
        self.assertTrue(any(o.get("source") == "contract_verify"
                            for o in self.store.get_code("code-workspace-retry")["outcomes"]))

    def test_failed_contract_writes_failure_outcome(self):
        self.store.add_code({
            "id": "code-contract-fail", "title": "bad contract", "purpose": "test", "trust_level": "reviewed",
            "contract": {"entry": "f", "tests": ["assert f() == 2"]},
            "files": [{"path": "x.py", "content": "def f():\n    return 1\n"}],
        })
        report = contract_verify.run(self.store)
        item = report["results"][0]
        self.assertFalse(item["ok"])
        outcomes = self.store.get_code("code-contract-fail")["outcomes"]
        self.assertEqual(outcomes[0]["result"], "failure")
        self.assertEqual(report["summary"]["failed"], 1)

    def test_untrusted_contract_tests_are_skipped_by_default(self):
        self.store.add_code({
            "id": "code-untrusted-contract", "title": "untrusted", "purpose": "test",
            "contract": {"entry": "f", "tests": ["assert f() == 1"]},
            "files": [{"path": "x.py", "content": "def f():\n    return 1\n"}],
        })
        report = contract_verify.run(self.store)
        self.assertEqual(report["summary"]["eligible"], 0)
        self.assertIn("code-untrusted-contract", report["skipped_untrusted"])


if __name__ == "__main__":
    unittest.main()
