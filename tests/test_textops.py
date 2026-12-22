import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from files import draft, textops
from files import wayland_keys as keys


def command(**values):
    return textops.PREFIX + json.dumps(values)


class Operations(unittest.TestCase):
    def test_plain_and_escaped(self):
        self.assertEqual(textops.parse(r"a\nb").text, r"a\nb")
        for text in ["línea\r\n中文", 'a "quote"', r"C:\archivo", "😀", "‘café’"]:
            self.assertEqual(
                textops.parse(command(op="insert", text=text)).text,
                text.replace("\r\n", "\n"),
            )

    def test_reject_untrusted_commands(self):
        for data in [
            "{}",
            "[]",
            "[",
            "null",
            '{"op":"execute","text":"x"}',
            '{"op":"replace","find":"x","text":"a","all":1}',
            '{"op":"insert","text":"a","text":"b"}',
            '{"op":"insert","text":"a","all":true}',
            '{"op":"insert","text":"a","code":1}',
            '{"op":"select","find":""}',
            '{"op":"field","text":" "}',
            '{"op":"focus","label":false}',
            '{"op":"show","label":" "}',
            '{"op":"field","text":"a"}suffix',
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                textops.parse(textops.PREFIX + data)
        for text in ["a\t", "b\x1b", "a\x00", "a" * 4001]:
            with self.assertRaises(ValueError):
                textops.parse(command(op="insert", text=text))

    def test_unique_exact_match(self):
        edit = textops.parse(command(op="replace", find="2.0", text="3"))
        self.assertEqual(textops.ranges("2x0 2.0", edit), [(4, 7)])
        for value in ["2x0", "2.0 2.0"]:
            with self.assertRaises(ValueError):
                textops.ranges(value, edit)

    def test_replace_nonrecursive(self):
        edit = textops.parse(command(op="replace", find="cat", text="cats", all=True))
        original = "cat and cat"
        for start, end in reversed(textops.ranges(original, edit)):
            original = original[:start] + edit.text + original[end:]
        self.assertEqual(original, "cats and cats")
        with self.assertRaises(ValueError):
            textops.ranges("cat " * 33, edit)

    def test_deletion_never_crosses_runs(self):
        self.assertEqual(textops.change("abc", 0, 1, ""), (0, 2, "b"))
        self.assertEqual(textops.change("abc", 2, 3, ""), (1, 3, "b"))
        with self.assertRaises(ValueError):
            textops.change("abc", 0, 3, "")

    def test_unknown_request_never_falls_back_to_keyboard(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.dict(os.environ, SKYDIVE_LEVEL=str(Path(d) / "level")),
            patch.object(keys, "active_window", return_value=None),
            patch.object(keys, "target", return_value=(22, "Editor", 3)),
            patch.object(os, "execv") as plain,
            redirect_stderr(StringIO()),
        ):
            for text in [
                "[[ui]]{}",
                "[[UI]]{",
                "[[UI]]",
                "prefix [[UI]]{}",
                "[[UI]][]",
            ]:
                self.assertEqual(keys.literal(None, [text]), 1)
            plain.assert_not_called()

    def test_reveal_checks_visibility_and_window_after_scroll(self):
        for visible, same, success in (
            (True, True, True),
            (False, True, False),
            (True, False, False),
        ):
            with self.subTest(visible=visible, same=same):
                node = Mock()
                node.get_state_set.return_value.contains.side_effect = [False, visible]
                api = Mock()
                with (
                    patch.dict(
                        "sys.modules", {"gi.repository": SimpleNamespace(Atspi=api)}
                    ),
                    patch.object(draft.time, "sleep"),
                ):
                    check = Mock(side_effect=[True, same])
                    if success:
                        draft.reveal_field(node, check)
                    else:
                        with self.assertRaises(ValueError):
                            draft.reveal_field(node, check)
                    api.Component.scroll_to.assert_called_once_with(
                        node, api.ScrollType.ANYWHERE
                    )

    def test_target_changed_after_focus(self):
        field = SimpleNamespace(path="A", app=SimpleNamespace(bus_name="fixture"))
        window = (23, "Editor", 2)
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(keys, "target", return_value=window),
            patch.object(
                draft, "inspect_editor", return_value=(False, (field, "multi"), [])
            ),
            patch.object(draft, "reveal_field"),
            patch.object(draft, "focused", return_value=True),
            patch.object(draft, "insert") as insert,
            redirect_stderr(StringIO()),
        ):
            guard = Path(d) / "guard"
            self.assertEqual(
                keys.write_field(
                    window, command(op="focus", label="Notes"), guard, mail=False
                ),
                0,
            )
            field.path = "B"
            self.assertEqual(
                keys.write_field(
                    window, command(op="insert", text="x"), guard, mail=False
                ),
                1,
            )
            insert.assert_not_called()

    def test_window_changed_inside_discovery(self):
        window = (23, "Editor", 2)
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(keys, "target", side_effect=[window, (23, "Editor", 3)]),
            patch.object(
                draft, "inspect_editor", return_value=(False, (object(), "multi"), [])
            ),
            patch.object(draft, "insert") as insert,
            redirect_stderr(StringIO()),
        ):
            self.assertEqual(
                keys.write_field(
                    window, command(op="field", text="x"), Path(d) / "guard", mail=False
                ),
                1,
            )
            insert.assert_not_called()
