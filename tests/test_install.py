import os
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest.mock import patch


class Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        (self.home / ".cache").mkdir()
        loader = SourceFileLoader(
            "manage", str(Path(__file__).resolve().parents[1] / "manage")
        )
        self.m = module_from_spec(spec_from_loader("manage", loader))
        with patch.dict(os.environ, HOME=tmp.name):
            loader.exec_module(self.m)
        self.m.BIND.parent.mkdir(parents=True)
        self.m.BIND.write_text("-- local\n")
        self.m.preflight = lambda: None
        self.m.keys = lambda: set()
        self.m.run = lambda *args: ""
        self.m.refresh = lambda installed: None
        self.real_assets = self.m.assets
        self.m.assets = lambda archive: [
            (self.m.BASE / name, b"mock") for name in self.m.ASSETS
        ]

    def test_roundtrip(self):
        self.m.change(False, "fixture")
        self.assertIn(str(self.home), self.m.BIND.read_text())
        with self.m.BIND.open("a") as f:
            f.write("-- otro\n")
        self.m.change(True)
        self.assertEqual(self.m.BIND.read_text(), "-- local\n-- otro\n")
        self.assertFalse(self.m.CLI.exists())

    def test_conflict(self):
        self.m.keys = lambda: {"V"}
        with self.assertRaises(ValueError):
            self.m.change(False, "fixture")
        self.assertFalse(self.m.CLI.exists())

    def test_preserve_unowned(self):
        self.m.CLI.parent.mkdir(parents=True)
        self.m.CLI.write_text("local")
        with self.assertRaises(ValueError):
            self.m.change(False, "fixture")
        self.assertEqual(self.m.CLI.read_text(), "local")

    def test_preserve_changes(self):
        self.m.change(False, "fixture")
        self.m.CLI.write_text("changed")
        with self.assertRaises(ValueError):
            self.m.change(True)
        self.assertEqual(self.m.CLI.read_text(), "changed")

    def test_rollback(self):
        def refresh(installed):
            if installed:
                raise RuntimeError

        self.m.refresh = refresh
        with self.assertRaises(RuntimeError):
            self.m.change(False, "fixture")
        self.assertEqual(self.m.BIND.read_text(), "-- local\n")
        self.assertFalse(self.m.STATE.exists())

    def test_bad_checksum(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            list(self.real_assets(self.m.BIND))
