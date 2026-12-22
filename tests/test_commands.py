import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from files import eco, voice


class Commands(unittest.TestCase):
    def test_sky_greetings(self):
        for hello in ("Hey Sky", "¡Hola Sky!", "Ey Escái", "Hola, Sky"):
            for phrase in ("", "oye asistente"):
                self.assertEqual(eco.intent(hello, phrase), ("remote", ""))
            self.assertIsNone(eco.voice_command(hello, True))
        for hello in ("Hey Sky", "Hola Sky"):
            request = hello + ", háblame en voz alta"
            self.assertEqual(
                eco.intent(request, "oye asistente"), ("remote", "háblame en voz alta")
            )
            self.assertEqual(eco.voice_command(request, True), "voice_on")
            self.assertTrue(eco.stop_voice(hello + ", detente", True))
            self.assertTrue(eco.standby_request(hello + ", para de escuchar"))
        for other in ("hola", "hey skype", "hola skyler", "dije hey sky"):
            self.assertIsNone(eco.intent(other))

    def test_sky_requires_corroboration(self):
        self.assertEqual(eco.sky_result("cae", "hey sky"), "cae")
        self.assertEqual(
            eco.sky_result("cae", "hey sky", ["seis cae"]), "oye asistente"
        )
        self.assertEqual(eco.sky_result("o las cae", "hola sky"), "oye asistente")
        self.assertEqual(
            eco.sky_result("seis cae háblame en voz alta", "hey sky"),
            "oye asistente háblame en voz alta",
        )
        self.assertEqual(eco.sky_result("olas cae", "hola skype"), "olas cae")
        for phrase in (
            "hola qué hay",
            "hola skype",
            "o las cae no abre youtube",
            "o las cae nunca activa la voz",
            "hola es que necesito tiempo",
        ):
            self.assertEqual(eco.sky_result(phrase, "hola sky"), phrase)

    def test_require_complete_explicit_request(self):
        for phrase in (
            "Háblame por voz",
            "háblame por vos",
            "activa la voz",
            "háblame con voz por favor",
        ):
            self.assertIsNone(eco.voice_command(phrase, False))
            self.assertEqual(eco.voice_command(phrase, True), "voice_on")
        for phrase in (
            "no actives la voz",
            "hola",
            "si digo háblame por voz",
            "háblame por voz mañana",
            "voz",
            "continúa",
        ):
            self.assertIsNone(eco.voice_command(phrase, True))

    def test_stop_and_disable_are_different(self):
        for phrase in (
            "detente",
            "detente por favor",
            "oye detente",
            "detente y revisa lo otro",
        ):
            self.assertTrue(eco.stop_voice(phrase, False))
            self.assertIsNone(eco.voice_command(phrase, True))
        for phrase in (
            "para de hablar con voz",
            "deja de hablar por vos",
            "no me hables por voz",
            "solo texto",
            "modo texto",
        ):
            self.assertEqual(eco.voice_command(phrase, False), "voice_off")

    def test_old_muted_installation(self):
        with TemporaryDirectory() as root, patch.object(voice, "BASE", Path(root)):
            self.assertEqual(voice.selected_voice(), "luna")
            self.assertFalse(voice.enabled())
            self.assertFalse((Path(root) / "enabled").exists())

    def test_missing_echo_worker_passes_voice(self):
        with TemporaryDirectory() as root:
            self.assertEqual(
                eco.suppress_echo(Path(root) / "missing", b"test"), b"test"
            )

    def test_echo_reduction_preserves_unrelated_input(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional TTS environment required")
        with TemporaryDirectory() as root:
            echo = voice.Echo(Path(root) / "speaking")
            rng = np.random.default_rng(7)
            pcm = rng.integers(-10000, 10000, 1600, dtype=np.int16)
            unrelated = rng.integers(-5000, 5000, 640, dtype=np.int16).tobytes()
            echo.track(pcm.tobytes(), 16000)
            self.assertEqual(echo.clean((pcm[50:690] // 2).tobytes()), bytes(1280))
            self.assertEqual(echo.clean(unrelated), unrelated)
            mixed = (pcm[50:690] // 2 + np.frombuffer(unrelated, dtype="<i2")).tobytes()
            clean = np.frombuffer(echo.clean(mixed), dtype="<i2")
            self.assertLess(
                np.mean(np.abs(clean - np.frombuffer(unrelated, dtype="<i2"))), 500
            )

    def test_soft_speech_and_trailing_consonants(self):
        from array import array

        soft = array("h", [220, -180] * 320).tobytes()
        quiet = array("h", [13, -11] * 320).tobytes()
        clean, until = eco.stop_frame(soft, 1, 0)
        self.assertEqual(clean, soft)
        self.assertEqual(eco.stop_frame(quiet, 1.25, until)[0], quiet)
        self.assertEqual(eco.stop_frame(quiet, 1.4, until)[0], bytes(len(quiet)))
        click = array("h", [400] + [0] * 639).tobytes()
        self.assertEqual(eco.stop_frame(click, 2, until)[0], bytes(len(click)))

    def test_polite_interruptions(self):
        self.assertTrue(eco.stop_voice("por favor oye detente", False))
        self.assertFalse(eco.stop_voice("no te detengas", True))

    def test_out_loud(self):
        for phrase in (
            "Háblame en voz alta",
            "Oye asistente, háblame en voz alta",
            "¿Puedes hablarme en voz alta?",
            "Quiero que me hables en voz alta",
            "Habla en voz alta",
            "Por favor, háblame en vos alta",
        ):
            self.assertEqual(eco.voice_command(phrase, True), "voice_on")
            self.assertIsNone(eco.voice_command(phrase, False))
        for phrase in (
            "No quiero que me hables en voz alta",
            "No me hables en voz alta",
        ):
            self.assertEqual(eco.voice_command(phrase, True), "voice_off")
        for phrase in (
            "En voz alta",
            "Dijo háblame en voz alta",
            "Habla en voz alta mañana",
            "No hables en voz alta",
        ):
            self.assertIsNone(eco.voice_command(phrase, True))

    def test_wake_and_voice_are_separate(self):
        self.assertEqual(eco.intent("oye asistente"), ("remote", ""))
        self.assertIsNone(eco.intent("háblame en voz alta", "oye asistente"))
        self.assertTrue(eco.standby_request("para de escuchar"))
        self.assertIsNone(eco.intent("oye asistente desconecta"))
        self.assertIsNone(eco.intent("hoy asistente abre una ventana"))
        self.assertIsNone(eco.intent("hoy asistente", "oye asistente"))
        self.assertEqual(
            eco.intent("Oye asistente, háblame en voz alta", "oye asistente"),
            ("remote", "háblame en voz alta"),
        )

    def test_addressed_voice_question_live_and_standby(self):
        for request in (
            "Hey Sky, ¿puedes hablar?",
            "hola sky puedes hablarme",
            "Hey Sky me puedes hablar por favor",
            eco.sky_result("e isla y puedes hablar", "hey sky puedes hablar"),
        ):
            self.assertIsNone(eco.voice_command(request, False))
            self.assertEqual(eco.voice_command(request, True), "voice_on")
            for phrase in ("", "oye asistente"):
                kind, prompt = eco.intent(request, phrase)
                self.assertEqual(kind, "remote")
                self.assertEqual(eco.voice_command(prompt, True), "voice_on")
        for text in (
            "¿Puedes hablar?",
            "Hey Sky, ¿puedes hablar de arte?",
            "Hey Sky, no puedes hablar",
            "Hola Sky puedes hablar mañana",
            "Hey Skype puedes hablar",
            "oye asistente dijo puedes hablar",
        ):
            self.assertIsNone(eco.voice_command(text, True))

    def test_activation_while_connecting_only_applies_once(self):
        for prompt, during, expected in [
            ("háblame en voz alta", None, True),
            ("oye asistente puedes hablar", None, True),
            ("", "voice_on", True),
            ("háblame en voz alta", "voice_off", False),
            ("", None, False),
        ]:
            events = []
            s = eco.Session([], events.append)
            with (
                patch.object(eco.subprocess, "Popen") as proc,
                patch.object(eco.threading, "Thread"),
            ):
                proc.return_value.poll.return_value = None
                s.start(prompt)
                if during:
                    s.request_voice(during)
                self.assertEqual(events, ["connecting"])
                for _ in range(2):
                    s.events.put((s.proc, "ready"))
                    s.tick()
                self.assertEqual(
                    events, ["connecting", "live"] + (["voice_on"] if expected else [])
                )
                s.proc.stdin.write.assert_not_called()
                s.close()
                self.assertFalse(s.pending_voice)
