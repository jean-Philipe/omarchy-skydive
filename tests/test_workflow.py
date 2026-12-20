import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

from files.eco import Session
from files.wayland_keys import chord, relay


class Workflow(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.s = Session([], lambda _: None, clock=lambda: self.t)
        self.s.proc = MagicMock()
        self.s.proc.poll.return_value = None
        self.s.prompt = ""
        self.put("ready")

    def put(self, event):
        self.s.events.put((self.s.proc, event))
        self.s.tick()

    def test_brief(self):
        for line in (
            "modo proyecto crea una lámpara en blender",
            "referencia lámpara azul",
            "ya tenemos base",
            "falta luz",
        ):
            self.s.task.observe(line)
        self.t = 85
        self.s.tick()
        self.assertTrue(self.s.ready)
        self.put("activity")
        self.t = 384
        self.s.tick()
        self.assertTrue(self.s.ready)
        self.t = 385
        self.s.tick()
        self.assertFalse(self.s.ready)
        self.s.proc = MagicMock()
        self.s.proc.poll.return_value = None
        self.put("ready")
        msg = self.s.proc.stdin.write.call_args.args[0]
        for word in ("lámpara azul", "base", "luz", "Blender", "sin autorización"):
            self.assertIn(word, msg)
        self.s.task.observe("olvida la tarea")
        self.assertFalse(self.s.task.active())

    def test_expire(self):
        self.s.task.observe("crea una mesa en blender")
        self.s.task.observe("referencia mi contraseña privada")
        self.assertNotIn("privada", self.s.task.brief())
        self.t = 1801
        self.assertEqual(self.s.task.brief(), "")

    def test_ordinary_conversation(self):
        self.s.task.observe("mañana hay una llamada")
        self.s.task.observe("abre blender")
        self.assertFalse(self.s.task.active())


class Keyboard(unittest.TestCase):
    def test_ctrl_z(self):
        msg = {"op": "press", "code": 44, "mods": 4}
        events = chord(msg, lambda: True, set(), 0)
        self.assertEqual([e.get("code") for e in events], [29, None, 44, 44, None, 29])
        self.assertEqual(
            [e["down"] for e in events if "down" in e], [True, True, False, False]
        )
        self.assertEqual(events[-2]["mods"], 0)

    def test_passthrough(self):
        for focus, held, mask, mods in (
            (False, set(), 0, 4),
            (True, {29}, 0, 4),
            (True, set(), 4, 4),
            (True, set(), 0, 64),
        ):
            msg = {"op": "press", "code": 44, "mods": mods}
            self.assertEqual(chord(msg, lambda: focus, held, mask), [msg])

    @patch("files.wayland_keys.time.sleep")
    def test_single_ack(self, sleep):
        w = MagicMock()
        w.stdin = io.StringIO()
        w.stdout = io.StringIO("ready\n" + "ok\n" * 8)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(
                relay([json.dumps(dict(op="press", code=44, mods=5))], w, lambda: True),
                0,
            )
        self.assertEqual(out.getvalue(), "ready\nok\n")
        self.assertEqual(len(w.stdin.getvalue().splitlines()), 8)


class Verification(unittest.TestCase):
    def test_release_modifiers_after_focus_change(self):
        from files.wayland_keys import modifier_edges

        down, state = modifier_edges(0, 5, lambda: True)
        up, state = modifier_edges(state, 0, lambda: False)
        self.assertEqual(state, 0)
        self.assertEqual([e.get("code") for e in down], [29, 42, None])
        self.assertEqual([e.get("code") for e in up], [None, 42, 29])

    @patch("files.wayland_keys.time.sleep")
    def test_unchanged_is_a_warning_not_a_retry(self, sleep):
        msg = json.dumps(dict(op="press", code=57, mods=4))
        for samples, warn in (
            ([b"x", b"x"], True),
            ([b"x", b"y"], False),
            ([None], False),
        ):
            w = MagicMock()
            w.stdin = io.StringIO()
            w.stdout = io.StringIO("ready\n" + "ok\n" * 6)
            with (
                patch("files.wayland_keys.frame", side_effect=samples),
                patch("sys.stderr", new_callable=io.StringIO) as err,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(relay([msg], w, lambda: True), 0)
                self.assertEqual("unchanged" in err.getvalue(), warn)
                self.assertEqual(len(w.stdin.getvalue().splitlines()), 6)

    def test_no_background_capture(self):
        from files.wayland_keys import frame

        with (
            patch.dict("os.environ", {}, clear=True),
            patch("sys.argv", ["worker"]),
            patch("subprocess.check_output") as capture,
        ):
            self.assertIsNone(frame())
            capture.assert_not_called()

    def test_hyprland_class(self):
        from files.wayland_keys import blender_focus

        with (
            patch.dict("os.environ", {"HYPRLAND_INSTANCE_SIGNATURE": "isolated"}),
            patch(
                "subprocess.check_output",
                side_effect=[b'{"class":"blender"}', b'{"class":"kitty"}', OSError()],
            ),
        ):
            self.assertTrue(blender_focus())
            self.assertFalse(blender_focus())
            self.assertFalse(blender_focus())


class Feedback(unittest.TestCase):
    def test_feedback_only_once_per_interval(self):
        now = 0
        session = Session([], lambda _: None, clock=lambda: now)
        session.ready = True
        session.last = 0
        proc = session.proc = MagicMock()
        proc.poll.return_value = None
        for now in [0, 1, 2, 11, 12]:
            session.events.put((proc, "unchanged"))
            session.tick()
        self.assertEqual(proc.stdin.write.call_count, 2)
        self.assertIn("Verifica", proc.stdin.write.call_args.args[0])
