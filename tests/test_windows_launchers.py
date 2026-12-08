"""Regression tests for the Windows match and spectator launchers."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "nt" and sys.version_info[:2] == (3, 14),
                     "Requires Windows and Python 3.14")
class TestWindowsLaunchers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.checkout = Path(tmp.name)
        shutil.copytree(ROOT / "launchers", self.checkout / "launchers")
        shutil.copytree(ROOT / "tools", self.checkout / "tools")
        (self.checkout / "run.py").write_text(
            "import os, sys\n"
            "print('RUN', *sys.argv[1:])\n"
            "print('IDLE', os.environ.get('TM_IDLE_ABORT', ''))\n"
            "sys.exit(7)\n", encoding="ascii")
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TM_")}
        self.env.update(LOCALAPPDATA=tmp.name, TM_PORT="18734")

    def call(self, launcher):
        return subprocess.run(["cmd.exe", "/d", "/c", "call", f"launchers\\{launcher}"],
                              cwd=self.checkout, env=self.env, input=b"", capture_output=True,
                              encoding=None, timeout=15)

    def test_agent_launcher_runs_without_confirmation_and_returns_service_status(self):
        result = self.call("AI Start.bat")
        output = result.stdout.decode("gbk", errors="replace")
        self.assertIn("RUN", output)
        self.assertNotIn("press y within 5 seconds", output.lower())
        self.assertIn("IDLE 0", output)
        self.assertEqual(result.returncode, 7)

    def test_watch_shortcut_only_passes_spectator_command(self):
        result = self.call("Watch AI Match.bat")
        output = result.stdout.decode("gbk", errors="replace")
        self.assertIn("RUN spectator 127.0.0.1 18734", output)
        self.assertEqual(result.returncode, 7)

    def test_external_host_without_confirmation_does_not_run_service(self):
        result = self.call("Host AI Match.bat")
        output = result.stdout.decode("gbk", errors="replace")
        self.assertIn("press Y within 5 seconds", output)
        self.assertNotIn("RUN", output)
        self.assertEqual(result.returncode, 0)
