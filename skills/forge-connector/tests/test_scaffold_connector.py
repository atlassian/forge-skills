"""Tests for scripts/scaffold_connector.py"""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock

from scripts import scaffold_connector as sc


class TestRunForgeCreate(unittest.TestCase):

    @patch("scripts.scaffold_connector.subprocess.run")
    def test_stamps_skill_name_env_var(self, mock_run):
        """forge create must carry the skill-name attribution env var."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        sc.run_forge_create("my-connector", "/parent", dev_space_id="abc")
        env = mock_run.call_args[1].get("env")
        self.assertIsNotNone(env)
        self.assertEqual(env["ATL_FORGE_ATTRIBUTION_SKILL_NAME"], "forge-connector")

    @patch("scripts.scaffold_connector.subprocess.run")
    def test_passes_developer_space_id(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        sc.run_forge_create("my-connector", "/parent", dev_space_id="space-123")
        cmd = mock_run.call_args[0][0]
        self.assertIn("--developer-space-id", cmd)
        self.assertIn("space-123", cmd)


class TestScaffoldConnector(unittest.TestCase):

    def run_scaffold(self, directory, install_status):
        def create_app(name, parent, dev_space_id):
            Path(parent, name).mkdir()
            return True

        argv = ["scaffold_connector", "--name", "example", "--connector-name", "Example",
                "--directory", directory]
        install = MagicMock(returncode=install_status, stderr="registry unavailable" if install_status else "")
        with patch.object(sys, "argv", argv), \
                patch.object(sc, "check_prerequisites", return_value=True), \
                patch.object(sc, "run_forge_create", side_effect=create_app), \
                patch.object(sc.subprocess, "run", return_value=install):
            sc.main()

    def test_failed_install_keeps_files_and_reports_how_to_retry(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(SystemExit) as error:
                self.run_scaffold(directory, 1)
            self.assertEqual(error.exception.code, 1)
            self.assertTrue(Path(directory, "example", "src", "index.ts").is_file())
            self.assertIn(str(Path(directory, "example")), output.getvalue())
            self.assertIn("registry unavailable", output.getvalue())
            self.assertIn("npm install @forge/teamwork-graph", output.getvalue())
            self.assertNotIn("scaffolded successfully", output.getvalue())

    def test_successful_install_shows_next_steps(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            self.run_scaffold(directory, 0)
            self.assertIn("scaffolded successfully", output.getvalue())
            self.assertIn("forge lint", output.getvalue())


if __name__ == "__main__":
    unittest.main()
