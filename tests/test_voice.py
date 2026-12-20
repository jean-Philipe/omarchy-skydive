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
        self.assertLessEqual(max(map(len, parts)), 180)

    def test_five_rapid_replies_play_and_caption_in_order(self):
        messages = ["Hola, ¿cómo estás?", "Primero.", "Segundo.", "Tercero.", "Cuarto."]
        shown = []
        self.player.caption = shown.append
        for text in messages:
            self.player.submit(text)
        with (
            patch.object(voice, "synth", return_value=b"audio") as synth,
            patch.object(voice.subprocess, "Popen"),
            patch.object(self.player, "write_audio"),
            patch.object(voice.time, "sleep"),
            patch.object(voice.time, "monotonic", return_value=100000000),
        ):
            while not self.player.pending.empty():
                self.player.play(None, self.player.pending.get())
        self.assertEqual([call.args[1] for call in synth.call_args_list], messages)
        self.assertEqual(shown, [part for text in messages for part in (text, None)])

    def test_overflow_never_stops_playback(self):
        self.player.player = Mock()
        self.player.player.poll.return_value = None
        for n in range(64):
            self.assertTrue(self.player.submit(f"Mensaje {n}"))
        self.assertFalse(self.player.submit("Extra"))
        self.assertEqual(self.player.pending.get(), (0, "Mensaje 0"))
        self.player.player.kill.assert_not_called()

    def test_no_pause_at_comma_in_short_response(self):
        phrase = "Hola, vamos a terminar la explicación completa con todas las indicaciones que me diste sobre el puente y las torres."
        self.assertEqual(list(voice.pieces(phrase)), [phrase])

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
            self.assertIsNone(self.player.player)
            self.assertIsNotNone(child.poll())
        finally:
            child.kill()
            child.wait()

    def test_explicit_stop_only(self):
        from files.eco import stop_voice

        self.assertTrue(stop_voice("Para.", True))
        self.assertTrue(stop_voice("para por favor", False))
        self.assertTrue(stop_voice("deja de hablar", True))
        self.assertFalse(stop_voice("para", False))
        for text in (
            "Hola",
            "para cambiar de ventana",
            "es necesario para",
            "quiero preguntarte algo",
            "la reproducción se ha detenido",
        ):
            self.assertFalse(stop_voice(text, True))

    def test_cancel_between_queued_replies(self):
        shown = []
        self.player.caption = shown.append
        for message in ("Hola", "Antes", "Después"):
            self.player.submit(message)

        def stop(*args):
            self.player.cancel()

        with (
            patch.object(voice, "synth", return_value=b"audio"),
            patch.object(voice.subprocess, "Popen"),
            patch.object(self.player, "write_audio", side_effect=stop),
        ):
            self.player.play(None, self.player.pending.get())
        self.assertTrue(self.player.pending.empty())
        self.assertFalse(self.player.flag.exists())
        self.assertEqual(shown, ["Hola", None])

    def test_full_control_pipe_keeps_current_speech_alive(self):
        speaker = voice.Speaker(self.base)
        speaker.proc = Mock()
        speaker.proc.poll.return_value = None
        speaker.proc.stdin.write.return_value = None
        self.assertFalse(speaker.send("otra respuesta"))
        speaker.proc.kill.assert_not_called()

    def test_luna_uses_spanish_voice_and_latin_american_phonemes(self):
        (self.base / "enabled").write_text("luna")
        model = Mock()
        # Stop at the inference boundary so this test needs no optional runtime.
        model.create.side_effect = RuntimeError("inference")
        with self.assertRaisesRegex(RuntimeError, "inference"):
            voice.synth(model, "El cielo azul.")
        model.create.assert_called_once_with(
            "El cielo azul.", voice="ef_dora", lang="es-419", speed=1.0
        )
        model.get_voice_style.assert_not_called()

    def test_supertonic_native_rate_and_spanish(self):
        model = voice.Supertonic.__new__(voice.Supertonic)
        model.style = object()
        model.sample_rate = 44100
        model.tts = Mock()
        wave = Mock()
        model.tts.synthesize.return_value = (wave, 0.5)
        self.assertIs(model.generate("¿Cómo estás?"), wave.reshape.return_value)
        model.tts.synthesize.assert_called_once_with(
            "¿Cómo estás?", model.style, total_steps=8, speed=1.05, lang="es"
        )
        with (
            patch.object(voice, "synth", return_value=b"audio"),
            patch.object(voice.subprocess, "Popen") as player,
            patch.object(self.player, "write_audio"),
        ):
            self.player.play(model, (0, "Hola"))
            self.assertIn("--rate=44100", player.call_args.args[0])

    def test_supertonic_opt_in(self):
        with patch.object(voice, "Supertonic") as engine:
            for name in ("f2", "f3"):
                (self.base / "enabled").write_text(name)
                voice.engine()
                engine.assert_called_with(name)
