import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from files import textops


class Launch(unittest.TestCase):
    def test_demo_is_one_shot(self):
        src = Path(__file__).resolve().parents[1] / "files"
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            for name in ("launch", "blender-context.txt"):
                shutil.copy(src / name, work / name)
            env = dict(os.environ, HOME=d, XDG_RUNTIME_DIR=d)
            (work / "skydive-demo").mkdir()
            for expected in [True, False]:
                result = subprocess.check_output(
                    [
                        "bash",
                        "-c",
                        'function exec { printf "%s\\n" "$@"; }; source "$0"',
                        str(work / "launch"),
                    ],
                    env=env,
                    text=True,
                )
                self.assertEqual("--no-overlay" in result, expected)
                self.assertIn("--no-planner", result)
                self.assertIn("bpy", result)
                self.assertIn("--mic", result)
                examples = re.findall(r"\[\[UI\]\]\{[^}]+\}", result)
                self.assertEqual(
                    {textops.parse(v).op for v in examples},
                    {"show", "focus", "select", "insert", "replace", "field"},
                )
