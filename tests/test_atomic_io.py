import json
import tempfile
import unittest
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.atomic_io import write_json  # noqa: E402


class AtomicIoTest(unittest.TestCase):
    def test_write_json_is_complete_and_leaves_no_temp(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "report.json"
            write_json(p, {"ok": True, "n": 3})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"ok": True, "n": 3})
            self.assertEqual([x.name for x in Path(td).iterdir()], ["report.json"])


if __name__ == "__main__":
    unittest.main()
