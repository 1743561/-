import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import safety  # noqa: E402


class WorkspaceRootTest(unittest.TestCase):
    def test_home_is_rejected(self):
        with self.assertRaises(safety.WorkspaceRootError):
            safety.resolve_workspace(str(Path.home()))

    def test_home_direct_child_is_rejected(self):
        with self.assertRaises(safety.WorkspaceRootError):
            safety.resolve_workspace(str(Path.home() / "Desktop"))

    def test_drive_root_is_rejected(self):
        anchor = Path(Path.home().anchor).resolve()
        with self.assertRaises(safety.WorkspaceRootError):
            safety.resolve_workspace(str(anchor))

    def test_current_workspace_is_accepted(self):
        self.assertEqual(safety.resolve_workspace(str(safety.WORKSPACE)).resolve(), safety.WORKSPACE)

    def test_read_outside_workspace_is_denied_by_default(self):
        with self.assertRaises(PermissionError):
            safety.assert_readable(Path.home() / "outside_1214_test.txt")

    def test_allow_read_root_is_explicit(self):
        tmp = Path(tempfile.mkdtemp(prefix="_tmp_1214_read_"))
        try:
            safety.allow_read_root(tmp)
            safety.assert_readable(tmp / "a.txt")
        finally:
            safety.ALLOWED_READ_PATHS[:] = [p for p in safety.ALLOWED_READ_PATHS if p != tmp.resolve()]
            tmp.rmdir()


if __name__ == "__main__":
    unittest.main()
