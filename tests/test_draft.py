import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from files import draft, eco
from files import wayland_keys as keys


class LiteralText(unittest.TestCase):
    def test_printable_positions(self):
        text = "".join(chr(i) for i in range(32, 127)) + "\n\nÁrbol y río."
        parts = list(draft.chunks(text))
        self.assertEqual("".join(chunk for chunk, _ in parts), text)
        self.assertGreater(len(parts), 1)
        for chunk, mapping in parts:
            self.assertEqual(mapping[" "], 57)
            self.assertEqual(mapping["\n"], 28)
            self.assertEqual(len(set(mapping.values())), len(mapping))
            self.assertFalse(
                {1, 14, 15, 29, 42, 54, 56, 97, 100, 125, 126} & set(mapping.values())
            )
            self.assertTrue(draft.keymap(mapping).endswith(b"\0"))

    def test_integrity(self):
        self.assertTrue(draft.verified("A C", "A B C", "B ", None))
        self.assertTrue(draft.verified("A C", "A B", "B", (2, 3)))
        self.assertFalse(draft.verified("", "A B", "A B C", None))
        self.assertFalse(draft.verified("", "ABC", "A B C", None))
        self.assertFalse(draft.verified("a", "b", "b", None))

    def test_controls_never_reach_keyboard(self):
        for t in ("\x1b", "\t", "\r", "\x00"):
            with self.assertRaises(ValueError):
                draft.write(t, Mock())


class Protection(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, SKYDIVE_LEVEL=str(folder / "level")))
        self.window = (3, "QA - Gmail", 7)
        self.enterContext(patch.object(keys, "target", return_value=self.window))
        self.body = SimpleNamespace(path="/test", app=SimpleNamespace(bus_name="test"))
        self.editor = self.enterContext(
            patch.object(
                draft,
                "inspect_editor",
                return_value=(True, (self.body, "body"), [self.body]),
            )
        )
        self.guard = keys.marker()

    def test_relay_denies_activation_and_preserves_releases(self):
        events = [
            dict(op="press", code=code, mods=mods)
            for code, mods in [
                (1, 0),
                (28, 4),
                (28, 5),
                (15, 0),
                (17, 4),
                (96, 0),
                (14, 0),
            ]
        ]
        events.extend(
            [
                dict(op="modifiers", mods=4),
                dict(op="key", code=28, down=True),
                dict(op="button", code=272, down=True),
            ]
        )
        release = dict(op="button", code=272, down=False)
        worker = SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("ready\nok\n"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(keys.relay(map(json.dumps, [*events, release]), worker), 0)
        self.assertEqual(json.loads(worker.stdin.getvalue()), release)

    def test_no_unverified_click(self):
        self.editor.side_effect = TimeoutError()
        self.assertTrue(
            keys.mail_event(dict(op="button", code=272, down=True), 0, set())
        )

    def test_verified_selection_only(self):
        select = dict(op="press", code=30, mods=4)
        self.assertFalse(keys.mail_event(select, 0, set()))
        self.editor.return_value = True, None, [self.body]
        self.assertTrue(keys.mail_event(select, 0, set()))

    def test_changed_editor_never_receives_followup(self):
        with patch.object(draft, "insert") as write, redirect_stderr(io.StringIO()):
            self.assertEqual(keys.write_mail(self.window, "abc", self.guard), 0)
            self.body.path = "/other"
            self.assertEqual(keys.write_mail(self.window, "abc", self.guard), 1)
            write.assert_called_once()

    def test_no_retry_after_mismatch(self):
        with (
            patch.object(draft, "insert", side_effect=ValueError()) as write,
            redirect_stderr(io.StringIO()),
        ):
            for _ in range(2):
                self.assertEqual(keys.write_mail(self.window, "abc", self.guard), 1)
            write.assert_called_once()
        self.assertTrue(self.guard.with_name("draft-error").exists())
        self.assertFalse(self.guard.with_name("draft-busy").exists())

    def test_abstract_editing_context(self):
        task = eco.Task(lambda: 0)
        task.observe("edita el borrador de astronomía")
        task.observe("falta el telescopio")
        brief = task.brief(resume=True)
        self.assertIn("Borrador", brief)
        self.assertNotIn("astronomía", brief)
        self.assertNotIn("telescopio", brief)
        task.observe("olvida la tarea")
        self.assertFalse(task.active())
