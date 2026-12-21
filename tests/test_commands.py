import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from files import eco, voice


class Commands(unittest.TestCase):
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
