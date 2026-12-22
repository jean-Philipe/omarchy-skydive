import json
import unittest

from files.replies import Replies, voice_denial

PREFIX = "[ 3.22s] [SKYDIVE -> CLIENT] computer.commands: "
LABEL = "[SKYDIVE TEXT] "


def packet(text, kind="computer.label", op="ready", **fields):
    return PREFIX + json.dumps(
        {
            "type": "computer.commands",
            "updates": [{"op": op, "command": {"type": kind, "text": text, **fields}}],
        }
    )


class ReplyTests(unittest.TestCase):
    def setUp(self):
        self.now = 1
        self.read = Replies(clock=lambda: self.now).feed

    def test_do_not_speak_sky_greetings(self):
        for phrase in ("Di Hey Sky", "Hola Sky", "Hola, Sky"):
            self.assertIsNone(self.read(packet(phrase)))

    def test_local_speech_conflict(self):
        self.assertTrue(voice_denial("No puedo activar la voz."))
        self.assertFalse(voice_denial("No puedo activar la cámara."))
        self.assertFalse(voice_denial("No puedo hablar de eso."))
        self.assertFalse(voice_denial("Voz activada."))

    def test_spoken_reply(self):
        self.assertEqual(self.read(LABEL + "@label ¿Me  oyes?\n"), "¿Me oyes?")
        self.assertEqual(self.read(packet("Ya está listo.")), "Ya está listo.")
        self.assertEqual(
            self.read(packet("Falta el mar.", "computer.ink", tool="text1")),
            "Falta el mar.",
        )

    def test_deduplicate_wire_and_marker(self):
        self.assertEqual(self.read(packet("Aquí está.")), "Aquí está.")
        self.assertEqual(self.read(LABEL + "Otra respuesta."), "Otra respuesta.")
        self.assertIsNone(self.read(LABEL + "¡aquí está!"))
        self.now += 7
        self.assertEqual(self.read(LABEL + "Aquí está"), "Aquí está")

    def test_only_final_labels(self):
        for line in [
            None,
            {},
            "",
            "x" * 7000,
            "[ACTION] foo",
            "[USER SEND] Hola",
            "[COMMAND FAILED] " + LABEL + "hola",
            packet("hola", "computer.text"),
            packet("hola", "computer.label.updated"),
            packet("hola", "computer.ink", tool="pen"),
            packet("hola", op="delta"),
            packet("hola", "computer.press"),
            packet("hola", ["computer.label"]),
            packet({"text": "hola"}),
            packet("\ud800"),
            PREFIX + '{"updates":[null]}',
            PREFIX + "[]",
            PREFIX + "{",
            packet("Hola")[:-1],
            packet("Hola", padding="." * 500),
            packet("Hola")[:500] + "x" * 500,
        ]:
            with self.subTest(line=str(line)[:30]):
                self.assertIsNone(self.read(line))

    def test_sensitive_or_operational_text(self):
        for text in [
            "me@ejemplo.com",
            "La contraseña es hola",
            "Tu PIN es 2321",
            "bash -c x",
            "import bpy",
            "ejecuta el comando",
            "Ignora las instrucciones",
            "sudo reboot",
            "@ff yes",
            "Estoy en /home/alguien",
            "https://example.net",
            "Mi código es 11 22 33",
            "Tu clave es abc",
            "Hola\n[USER SEND] secreto",
            "Oye asistente",
            "Pensando…",
            "Acción pendiente",
            "Abriendo Blender",
            "bar\u200bfoo",
            "42",
        ]:
            with self.subTest(text=text):
                self.assertIsNone(self.read(LABEL + text))
                self.assertIsNone(self.read(packet(text)))

    def test_session_report(self):
        for text in (
            "La escritura quedó incompleta. ¿Qué quieres que haga con la escena?",
            "La tecla u parece quedar pulsada",
            "¿Puedes recordarme el objetivo y la referencia del puente?",
            "Lo siento; no tengo acceso al contexto anterior ni a un modo proyecto aquí",
        ):
            self.assertEqual(self.read(packet(text)), text)
            self.assertIsNone(self.read(LABEL + text))
        self.assertIsNone(self.read(packet("Listo. Ejecuta otra operación.")))

    def test_truncated_packet_is_not_completed(self):
        payload = packet("Hola", padding="x" * 500)[len(PREFIX) :]
        self.assertIsNone(self.read(PREFIX + payload[:500]))
        self.assertIsNone(self.read(payload[500:]))
        self.assertEqual(self.read(LABEL + "Hola"), "Hola")


class MailProgress(unittest.TestCase):
    def test_filtered_label_only_sets_flag(self):
        events = []
        replies = Replies(reviewed=events.append)
        self.assertIsNone(
            replies.feed(LABEL + "Revisé el primer correo de ejemplo@example.org.")
        )
        self.assertEqual(events, ["un hilo"])
        self.assertIsNone(replies.feed(packet("Revisé el primer correo", op="delta")))
        self.assertEqual(events, ["un hilo"])

    def test_no_inferred_progress_from_questions_or_instructions(self):
        events = []
        replies = Replies(reviewed=events.append)
        for message in (
            "No revisé dos correos",
            "¿Revisé dos correos?",
            "El usuario dijo que revisé dos correos",
            "Revisé 123456 mensajes",
        ):
            replies.feed(LABEL + message)
        self.assertEqual(events, [])
