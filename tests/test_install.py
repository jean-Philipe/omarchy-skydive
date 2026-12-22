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

    def test_wayland_backend_and_proxy(self):
        self.m.change(False, "fixture")
        self.assertEqual((self.m.BASE / "freefall-wayland.bin").read_bytes(), b"mock")
        self.assertEqual(
            (self.m.BASE / "freefall-wayland").read_bytes(),
            (self.m.SOURCE / "wayland_keys.py").read_bytes(),
        )
        for name in ("freefall-wayland", "freefall-wayland.bin"):
            self.assertTrue(os.access(self.m.BASE / name, os.X_OK))
        self.m.change(True)
        self.assertFalse((self.m.BASE / "freefall-wayland.bin").exists())

    def test_upgrade_legacy(self):
        import json

        m = self.m
        m.change(False, "fixture")
        meta = json.loads(m.STATE.read_bytes())
        for name in [
            "freefall-wayland.bin",
            "blender-context.txt",
            "eco.py",
            "draft.py",
            "textops.py",
        ]:
            p = m.BASE / name
            p.unlink()
            del meta["hashes"][str(p)]
        helper = m.BASE / "freefall-wayland"
        helper.write_bytes(b"legacy")
        meta["hashes"][str(helper)] = m.digest(b"legacy")
        m.STATE.write_text(json.dumps(meta))
        m.run = lambda *args: "inactive"
        original = m.BIND.read_bytes()
        m.upgrade()
        m.upgrade()
        self.assertEqual(m.BIND.read_bytes(), original)
        self.assertTrue((m.BASE / "draft.py").is_file())
        self.assertTrue((m.BASE / "textops.py").is_file())
        self.assertEqual((m.BASE / "freefall-wayland.bin").read_bytes(), b"legacy")
        self.assertEqual(
            helper.read_bytes(), (m.SOURCE / "wayland_keys.py").read_bytes()
        )
        m.change(True)

    def test_upgrade_busy_or_modified(self):
        m = self.m
        m.change(False, "fixture")
        m.run = lambda *args: "active"
        with self.assertRaisesRegex(ValueError, "Detén"):
            m.upgrade()
        m.run = lambda *args: "inactive"
        m.CLI.write_text("local")
        with self.assertRaisesRegex(ValueError, "modificado"):
            m.upgrade()
        self.assertEqual(m.CLI.read_text(), "local")

    def test_upgrade_rolls_back(self):
        m = self.m
        m.change(False, "fixture")
        m.run = lambda *args: "inactive"
        before = {p: p.read_bytes() for p in [*m.FILES, m.STATE]}
        real = m.atomic

        def fail_once(path, data, mode):
            if path.name == "launch":
                m.atomic = real
                raise OSError("failure")
            real(path, data, mode)

        m.atomic = fail_once
        with self.assertRaises(OSError):
            m.upgrade()
        self.assertEqual(before, {p: p.read_bytes() for p in before})
