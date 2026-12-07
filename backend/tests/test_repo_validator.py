"""Unit and negative tests for scripts/validate_repo.py (SIP-19 / B3)."""

import pathlib
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate_repo  # noqa: E402


class TestRepoValidator(unittest.TestCase):
    """Verify repository validator catches broken links, invalid CSV statuses, and secrets."""

    def test_current_repository_passes_validation(self) -> None:
        passed, errors = validate_repo.validate_repository(REPO_ROOT)
        self.assertTrue(passed, msg=f"Unexpected validation errors: {errors}")

    def test_broken_link_invalid_status_and_secret_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "docs" / "planning").mkdir(parents=True)
            (root / "frontend").mkdir()
            (root / "frontend" / "package.json").write_text("{}", encoding="utf-8")
            (root / "frontend" / "tsconfig.json").write_text("{}", encoding="utf-8")
            (root / "README.md").write_text("[broken](does/not/exist.md)\n", encoding="utf-8")
            (root / ".env").write_text("SIP_DATABASE_URL=secret\n", encoding="utf-8")
            fake_token = "ghp_" + "1234567890abcdefghij123456"
            (root / "leak.txt").write_text(f"token={fake_token}\n", encoding="utf-8")
            (root / "docs" / "planning" / "TASK_TRACKER.csv").write_text(
                "Task ID,Jira Key,Status,Dependencies / Gate\n"
                "A3,SIP-16,Blocked,None\n",
                encoding="utf-8",
            )

            passed, errors = validate_repo.validate_repository(root)
            self.assertFalse(passed)
            joined = "\n".join(errors)
            self.assertIn("broken link", joined)
            self.assertIn("Invalid Jira workflow status", joined)
            self.assertIn("Forbidden env file committed", joined)
            self.assertIn("Potential secret", joined)


if __name__ == "__main__":
    unittest.main()
