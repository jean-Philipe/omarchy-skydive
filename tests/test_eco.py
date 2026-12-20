import unittest
from unittest.mock import MagicMock

from files.eco import Session, intent


class Routing(unittest.TestCase):
    def test_allowlist(self):
        for text in (
            "abre youtube",
            "puedes abrir you tube por favor",
            "puedes abrir y octubre",
        ):
            self.assertEqual(intent(text), ("local", "https://www.youtube.com/"))
        self.assertEqual(intent("abre google")[0], "local")
        self.assertEqual(intent("abre youtube y busca el puente")[0], "remote")
        self.assertEqual(intent("dibuja un puente")[0], "remote")

    def test_phrase(self):
        for text in (
            "me gusta youtube",
            "no abras youtube",
            "hace calor",
            "estamos hablando",
        ):
            self.assertIsNone(intent(text))
        self.assertIsNone(intent("abre google", "oye asistente"))
        self.assertEqual(
            intent("oye asistente abre google", "oye asistente")[0], "local"
        )
        self.assertEqual(intent("oye asistente"), ("remote", ""))

    def setUp(self):
        self.t = 0
        self.signals = []
        self.s = Session([], self.signals.append, 90, lambda: self.t)
        self.s.prompt = "busca un mapa"
        self.proc = self.s.proc = MagicMock()
        self.proc.poll.return_value = None
        self.push("ready")

    def push(self, kind):
        self.s.events.put((self.proc, kind))
        self.s.tick()

    def test_send_once(self):
        self.push("ready")
        self.proc.stdin.write.assert_called_once_with(
            "Petición del usuario: busca un mapa\n"
        )

    def test_idle(self):
        self.t = 89
        self.push("activity")
        self.t = 175
        self.s.tick()
        self.assertTrue(self.s.ready)
        self.t = 179
        self.s.tick()
        self.assertEqual(self.signals, ["live", "local"])
        self.assertEqual(self.s.seconds(), 179)
        self.proc.stdin.write.assert_called_with("/quit\n")

    def test_hold(self):
        self.push("drag")
        self.t = 120
        self.s.tick()
        self.assertTrue(self.s.ready)
        self.push("release")
        self.t = 211
        self.s.tick()
        self.assertFalse(self.s.ready)
