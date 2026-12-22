import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from files import draft, eco, textops
from files import wayland_keys as keys


class LiteralText(unittest.TestCase):
    def test_printable_positions(self):
        for text in (
            "".join(chr(i) for i in range(32, 127)) + "\n",
            "Árbol y río. ¿Cuál? Ñ!\n",
        ):
            data, mapping = draft.layout(text)
            self.assertTrue(set(text) <= mapping.keys())
            self.assertEqual(mapping[" "], (57, 0))
            self.assertEqual(mapping["\n"], (28, 0))
            self.assertEqual(len(set(mapping.values())), len(mapping))
            self.assertFalse(
                {1, 14, 15, 29, 42, 54, 56, 97, 100, 125, 126}
                & {code for code, _ in mapping.values()}
            )
            self.assertTrue(data.endswith(b"\0"))

    def test_no_keymap_change_during_long_text(self):
        text = "".join(chr(i) for i in range(32, 127)) * 3
        with (
            patch.object(draft, "connect") as connect,
            patch.object(draft.time, "sleep"),
        ):
            send = Mock()
            flushed = []

            def sync():
                flushed.append(sum(c.args[0] == 1 for c in send.call_args_list) // 2)

            connect.return_value.__enter__.return_value = (send, sync)
            progress = Mock(side_effect=lambda n: self.assertEqual(flushed[-1], n))
            draft.write(text, Mock(), progress)
            self.assertEqual(sum(c.args[0] == 0 for c in send.call_args_list), 1)
            self.assertEqual(
                [c.args[0] for c in progress.call_args_list], [8, 64, 128, 192, 256]
            )
            self.assertEqual(
                sum(c.args[0] == 1 for c in send.call_args_list), 2 * len(text)
            )

    def test_overflow_rejected_before_typing(self):
        with patch.object(draft, "connect") as connect, self.assertRaises(ValueError):
            draft.write("".join(chr(i) for i in range(32, 127)) + "Á", Mock())
        connect.assert_not_called()

    def test_counter_spacing(self):
        text = "1. Uno\n2) Dos\n8.25"
        self.assertEqual(
            draft.keyboard_text(text, "body"), "1.\xa0Uno\n2)\xa0Dos\n8.25"
        )
        self.assertEqual(draft.keyboard_text(text, "subject"), text)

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

    def test_outlook_paragraphs_in_one_operation(self):
        for title in (
            "Outlook - Chromium",
            "Correo - Outlook",
            "Mail - outlook.office.com",
        ):
            window = (3, title, 7)
            with (
                patch.object(keys, "target", return_value=window),
                patch.object(keys, "active_window", return_value=None),
                patch.object(draft, "insert") as insert,
            ):
                self.assertEqual(
                    keys.literal(
                        None,
                        [
                            r'[[UI]]{"op":"insert","text":"Hola,\n\nPrimera idea.\n\nOtra.\nFin"}'
                        ],
                    ),
                    0,
                )
                insert.assert_called_once()
                self.assertEqual(
                    insert.call_args.args[2], "Hola,\n\nPrimera idea.\n\nOtra.\nFin"
                )

    def test_breaks_never_escape_mail_body(self):
        with (
            patch.object(keys, "active_window", return_value=None),
            patch.object(keys, "target", return_value=(3, "Editor", 7)),
            patch.object(os, "execv") as run,
        ):
            self.assertEqual(keys.literal(None, ["uno[[P]]dos"]), 1)
            run.assert_not_called()
        self.editor.return_value = True, (self.body, "subject"), []
        with patch.object(draft, "insert") as insert, redirect_stderr(io.StringIO()):
            self.assertEqual(
                keys.write_mail(
                    self.window,
                    r'[[UI]]{"op":"insert","text":"uno\ndos"}',
                    self.guard,
                ),
                1,
            )
            insert.assert_not_called()

    def test_native_newlines_and_backslashes(self):
        self.assertEqual(textops.parse("A\r\n\r\nB").text, "A\n\nB")
        self.assertEqual(textops.parse(r"A\nB").text, r"A\nB")
        with self.assertRaises(ValueError):
            textops.parse("\n")

    def test_edge_different_title_decorations(self):
        doc = "Example - Outlook"
        title = doc + " and 3 other tabs - Microsoft\u200b Edge"
        frame = doc + " - Microsoft Edge - Work"
        self.assertTrue(draft.edge_document(title, frame, doc))
        for wrong in (
            "",
            "Example",
            "Example - Other",
            "Example - Out",
            "Example - Outlook 2",
        ):
            self.assertFalse(draft.edge_document(title, frame, wrong))
        self.assertFalse(draft.edge_document(title, "Unrelated - Microsoft Edge", doc))

    def test_body_replacement_verified_and_recoverable(self):
        with patch.object(draft, "insert") as insert, redirect_stderr(io.StringIO()):
            request = r'[[UI]]{"op":"field","text":"Uno\n\nDos"}'
            for field, bodies in [
                (None, [self.body]),
                ((self.body, "subject"), [self.body]),
                ((self.body, "body"), [self.body, self.body]),
            ]:
                self.editor.return_value = True, field, bodies
                self.assertEqual(keys.write_mail(self.window, request, self.guard), 1)
            insert.assert_not_called()
            self.assertFalse(self.guard.with_name("draft-error").exists())
            self.editor.return_value = True, (self.body, "body"), [self.body]
            self.assertEqual(keys.write_mail(self.window, request, self.guard), 0)
            self.assertEqual(insert.call_args.args[2], "Uno\n\nDos")
            self.assertTrue(insert.call_args.kwargs["replace_body"])

    def test_replace_preflight_does_not_latch(self):
        with (
            patch.object(
                draft, "insert", side_effect=[draft.NotStarted(), None]
            ) as insert,
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(
                keys.write_mail(
                    self.window,
                    '[[UI]]{"op":"replace","find":"abc","text":"def"}',
                    self.guard,
                ),
                1,
            )
            self.assertFalse(self.guard.with_name("draft-error").exists())
            self.assertEqual(
                keys.write_mail(
                    self.window,
                    '[[UI]]{"op":"replace","find":"abc","text":"def"}',
                    self.guard,
                ),
                0,
            )
            self.assertEqual(insert.call_args.kwargs["edit"].op, "replace")

    def test_reject_body_directive_outside_body(self):
        with patch.object(draft, "insert") as insert, redirect_stderr(io.StringIO()):
            self.editor.return_value = True, (self.body, "subject"), []
            for text in (
                '[[UI]]{"op":"replace","find":"abc","text":"def"}',
                '[[UI]]{"op":"replace","find":"abc","text":"def"}' + " more",
                "[[UI]]" + '[[UI]]{"op":"replace","find":"abc","text":"def"}',
            ):
                self.assertEqual(keys.write_mail(self.window, text, self.guard), 1)
            insert.assert_not_called()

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
