import json
import shutil
import sys
import unittest
import uuid
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import ingest  # noqa: E402
from plugin1214 import cli  # noqa: E402
from plugin1214.safety import WORKSPACE  # noqa: E402
from plugin1214.store import Store  # noqa: E402


class LicenseGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = WORKSPACE / f"_tmp_license_test_{uuid.uuid4().hex[:8]}"
        self.tmp.mkdir(parents=True)
        self.store = Store(self.tmp / "test.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_import_url_requires_license(self):
        with self.assertRaises(ValueError):
            ingest.import_url(self.store, "https://example.com/x.py", title="x", purpose="test", license=None)
        self.assertEqual(self.store.stats()["codes"], 0)

    def test_import_url_rejects_file_and_private_hosts(self):
        for url in ("file:///etc/passwd", "http://127.0.0.1/x.py", "https://localhost/x.py"):
            with self.assertRaises(ValueError):
                ingest.import_url(self.store, url, title="x", purpose="test", license="MIT")
        self.assertEqual(self.store.stats()["codes"], 0)

    def test_export_excludes_license_prefix(self):
        for cid, lic in (("code-gpl-test", "GPL-3.0"), ("code-mit-test", "MIT")):
            self.store.add_code({
                "id": cid, "title": cid, "purpose": "test", "license": lic,
                "files": [{"path": "x.py", "content": "def x():\n    return 1\n"}],
            })
        out = self.tmp / "out"
        self.store.export_jsonl(out, exclude_license=["GPL"])
        rows = [json.loads(line) for line in (out / "codes.jsonl").read_text(encoding="utf-8").splitlines() if line]
        self.assertEqual([r["id"] for r in rows], ["code-mit-test"])

    def test_export_sanitizes_secret_like_strings(self):
        self.store.add_code({
            "id": "code-secret-test", "title": "secret", "purpose": "test", "license": "MIT",
            "files": [{"path": "x.py", "content": "API_KEY='sk-abcdefghijklmnop1234'\n"}],
        })
        out = self.tmp / "out"
        self.store.export_jsonl(out)
        text = (out / "codes.jsonl").read_text(encoding="utf-8")
        self.assertIn("[REDACTED]", text)
        self.assertNotIn("sk-abcdefghijklmnop1234", text)

    def test_purge_requires_yes_and_removes_artifacts(self):
        ledger = self.tmp / "cost_ledger.jsonl"
        ledger.write_text("{}\n", encoding="utf-8")
        experiments = self.tmp / "experiments"
        experiments.mkdir()
        (experiments / "x.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(SystemExit):
            cli.cmd_purge(self.store, SimpleNamespace(yes=False))
        self.assertTrue(ledger.exists())
        cli.cmd_purge(self.store, SimpleNamespace(yes=True))
        self.assertFalse(ledger.exists())
        self.assertFalse(experiments.exists())


if __name__ == "__main__":
    unittest.main()
