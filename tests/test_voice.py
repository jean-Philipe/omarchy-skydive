import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from files import voice


class Voice(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(voice, "BASE", self.base))
        self.player = voice.Playback(self.base / "speaking")

    def test_cancel(self):
        self.player.submit("Hola")
        stale = self.player.pending.get()
        self.player.submit("Adiós")
        self.player.player = Mock()
        self.player.player.poll.return_value = None
        self.player.cancel()
        self.player.player.kill.assert_called_once()
        self.assertTrue(self.player.pending.empty())
        with patch.object(voice, "synth") as synth:
            self.player.play(None, stale)
            synth.assert_not_called()

    def test_voice_gates_mic_only_on_speakers(self):
        for headphones in (False, True):
            if headphones:
                (self.base / "headphones").touch()
            self.player.submit("Hola")
            with (
                patch.object(voice, "synth", return_value=b"audio"),
                patch.object(voice.subprocess, "Popen"),
            ):

                def write(*args):
                    self.assertEqual(self.player.flag.exists(), not headphones)

                with patch.object(
                    self.player, "write_audio", side_effect=write
                ) as writer:
                    self.player.play(None, self.player.pending.get())
                    writer.assert_called_once()
            self.assertFalse(self.player.flag.exists())

    def test_short_segments(self):
        parts = list(voice.pieces("Hola. " + "Una frase larga " * 30))
        self.assertEqual(parts[0], "Hola.")
        self.assertLessEqual(max(map(len, parts)), 100)

    def test_echo_and_interruption(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Needs the optional voice environment")
        rng = np.random.default_rng(18)
        ref = np.repeat(rng.normal(0, 3500, 4800), 5)
        samples = ref.astype("<i2").tobytes()

        def block(data):
            return np.repeat(data, 2).astype("<i2").tobytes()

        detector = voice.Interruption()
        detector.reference = samples
        for i in range(0, 9600, 960):
            self.assertFalse(detector.detect(block(0.3 * ref[i : i + 960]), 48000))
        self.assertFalse(detector.detect(bytes(3840), 48000))
        speech = block(np.repeat(rng.normal(0, 3200, 192), 5))
        self.assertFalse(detector.detect(speech, 48000))
        self.assertFalse(detector.detect(speech, 48000))
        self.assertTrue(detector.detect(speech, 48000))
        direct = voice.Interruption(headphones=True)
        self.assertFalse(direct.detect(speech, 48000))
        self.assertTrue(direct.detect(speech, 48000))

    def test_stalled_player_recovers(self):
        import subprocess
        import sys
        import time

        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(8)"],
            stdin=subprocess.PIPE,
            bufsize=0,
            pipesize=4096,
        )
        try:
            with (
                patch.object(voice.subprocess, "Popen", return_value=child),
                patch.object(voice, "synth", return_value=bytes(200000)),
            ):
                self.player.submit("Hola")
                start = time.monotonic()
                self.player.play(None, self.player.pending.get())
                self.assertLess(time.monotonic() - start, 2)
            self.assertFalse(self.player.flag.exists())
            self.assertIsNone(self.player.detector)
            self.assertIsNotNone(child.poll())
        finally:
            child.kill()
            child.wait()

    def test_short_onset_does_not_cancel(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Needs the optional voice environment")
        detector = voice.Interruption()
        pcm = np.repeat(np.arange(192) % 2 * 5000 - 2500, 5).astype("<i2").tobytes()
        for _ in range(5):
            self.assertFalse(detector.detect(pcm, 24000))
        self.assertFalse(detector.detect(bytes(len(pcm)), 24000))
