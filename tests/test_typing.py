import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from files import wayland_keys as keyboard
from files.blender_watch import snapshot


class Typing(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.enterContext(
            patch.dict(
                os.environ,
                XDG_RUNTIME_DIR=work.name,
                SKYDIVE_LEVEL=str(self.base / "meter"),
            )
        )
        self.enterContext(
            patch.object(keyboard, "target", return_value=(41, "Blender", 1))
        )
        self.focus = self.enterContext(
            patch.object(keyboard, "active_window", return_value=41)
        )
        self.type = self.enterContext(patch.object(keyboard, "type_chunk"))
        self.probe = self.enterContext(patch.object(keyboard, "probe"))
        self.enterContext(patch.object(Path, "is_socket", return_value=True))

    def send(self, text):
        return keyboard.literal(self.base, ["-s", "45", "--", text])

    def test_blocks_and_readback(self):
        self.probe.side_effect = [b"ready", b"ok", b"ready", b"ok"]

        def verify_busy(*args):
            self.assertTrue(keyboard.marker().with_name("typing-active").exists())
            self.assertFalse(keyboard.marker().exists())

        self.type.side_effect = verify_busy
        text = "a + b = 4 " * 30
        self.assertEqual(self.send(text), 0)
        chunks = [c.args[1] for c in self.type.call_args_list]
        self.assertEqual("".join(chunks), text)
        self.assertEqual(
            self.probe.call_args_list[1].args[1],
            hashlib.sha256(chunks[0].encode()).digest(),
        )
        self.assertFalse(keyboard.marker().exists())

    def test_focus_loss_no_retry(self):
        self.focus.side_effect = [41, 41, 42]
        self.probe.side_effect = [b"ready", b"ok"]
        self.assertEqual(self.send("ab" * 135), 1)
        self.assertEqual(self.type.call_count, 1)
        self.assertTrue(keyboard.marker().exists())

    def test_mismatch_never_replayed(self):
        self.probe.side_effect = [b"ready", b"pending"]
        with patch.object(keyboard.time, "monotonic", side_effect=[0, 0, 0, 2]):
            self.assertEqual(self.send("abc" * 100), 1)
        self.assertEqual(self.send("abc" * 100), 1)
        self.assertEqual(self.type.call_count, 1)

    def test_repeat_blocks_run_and_click(self):
        self.assertEqual(self.send("u" * 40), 1)
        self.type.assert_not_called()
        worker = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("ready\nok\n"))
        events = [
            dict(op="press", code=25, mods=8),
            dict(op="button", code=272, down=True),
            dict(op="button", code=272, down=False),
        ]
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()):
            keyboard.relay(map(json.dumps, events), worker)
        self.assertIn("typing-failed", err.getvalue())
        self.assertEqual(json.loads(worker.stdin.getvalue()), events[-1])

    def test_letter_hold_released(self):
        worker = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("ready\nok\n"))
        with redirect_stdout(io.StringIO()):
            keyboard.relay([json.dumps(dict(op="key", code=22, down=True))], worker)
        self.assertEqual(
            json.loads(worker.stdin.getvalue()), dict(op="press", code=22, mods=0)
        )

    def test_ascii_map(self):
        self.assertEqual(set(keyboard.US), set(map(chr, range(32, 127))))
        for event in keyboard.US.values():
            self.assertEqual(json.loads(event)["op"], "press")

    def test_reader_only_sees_cursor_prefix(self):
        text = SimpleNamespace(
            current_line=SimpleNamespace(body="abc xyz"),
            current_character=3,
            current_line_index=0,
            select_end_line_index=0,
            select_end_character=3,
            as_pointer=lambda: 1,
        )
        view = SimpleNamespace(
            type="TEXT_EDITOR",
            spaces=SimpleNamespace(active=SimpleNamespace(text=text)),
        )
        self.assertEqual(snapshot(SimpleNamespace(areas=[view])), (1, 0, "abc", False))
        self.assertIsNone(snapshot(SimpleNamespace(areas=[view, view])))
