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
