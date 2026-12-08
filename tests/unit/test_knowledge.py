import tempfile
import unittest
from pathlib import Path

from mapc import Database, KnowledgeConflict, KnowledgeRepository, scan_project


class KnowledgeTests(unittest.TestCase):
    def test_scan_excludes_credentials_links_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / ".git").mkdir()
            (root / "__pycache__").mkdir()
            (root / "src" / "app.py").write_text("token = 'secret-value'\nprint('ok')\n", encoding="utf-8")
            (root / ".env").write_text("TOKEN=private\n", encoding="utf-8")
            (root / ".git" / "config").write_text("hidden", encoding="utf-8")
            (root / "__pycache__" / "x.pyc").write_bytes(b"hidden")
            outside = root.parent / (root.name + "-outside")
            outside.write_text("outside", encoding="utf-8")
            try:
                try:
                    (root / "link.txt").symlink_to(outside)
                except (OSError, NotImplementedError):
                    pass
                result = scan_project(root)
                paths = [item["path"] for item in result["files"]]
                self.assertEqual(paths, ["src/app.py"])
                self.assertIn("[REDACTED]", result["files"][0]["summary"])
                self.assertNotIn("secret-value", result["files"][0]["summary"])
            finally:
                outside.unlink(missing_ok=True)

    def test_commit_conflict_and_rollback_are_new_versions(self):
        repo = KnowledgeRepository(Database(":memory:"))
        first = repo.commit("p", [{"document_id": "a", "content": "one"}], source="scanner")
        self.assertEqual(first["version"], 1)
        with self.assertRaises(KnowledgeConflict):
            repo.commit("p", [], base_version=0, source="agent")
        second = repo.commit("p", [{"document_id": "a", "content": "two"}], base_version=1, source="agent")
        rolled = repo.rollback("p", 1, base_version=2)
        self.assertEqual(second["version"], 2)
        self.assertEqual(rolled["version"], 3)
        self.assertEqual(rolled["documents"][0]["content"], "one")
        self.assertEqual(rolled["metadata"]["rollback_of"], 1)
        self.assertEqual(repo.list_versions("p")[-1]["source"], "rollback")


if __name__ == "__main__":
    unittest.main()
