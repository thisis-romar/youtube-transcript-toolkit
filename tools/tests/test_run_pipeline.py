"""Catch worker path regressions without a network request."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
VIDEO = "DEMO0000001"


class WorkerPathsTest(unittest.TestCase):
    def test_required_scripts_exist_in_checkout(self):
        sys.path.insert(0, str(TOOLS))
        try:
            from run_pipeline import FETCH_SCRIPT, PROCESS_SCRIPT
        finally:
            sys.path.remove(str(TOOLS))

        expected = ROOT / "plugins" / "youtube-toolkit" / "scripts"
        for script in (FETCH_SCRIPT, PROCESS_SCRIPT):
            self.assertEqual(script.parent, expected)
            self.assertTrue(script.is_file(), script)

    def test_missing_fetcher_reports_missing_tool(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            tools = root / "tools"
            tools.mkdir()
            for script in ("run_pipeline.py", "detect_video_id.py", "write_metadata.py"):
                shutil.copyfile(TOOLS / script, tools / script)

            result = subprocess.run(
                [sys.executable, str(tools / "run_pipeline.py"), VIDEO, "--stage", "fetch"],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
            output = root / "outputs"
            metadata = json.loads((output / f"{VIDEO}.metadata.json").read_text())
            self.assertEqual(metadata["status"], "tool_missing")
            self.assertIn(
                "Required worker script missing: ",
                (output / f"{VIDEO}.fetch.log").read_text(),
            )


if __name__ == "__main__":
    unittest.main()
