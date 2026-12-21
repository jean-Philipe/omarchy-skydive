import unittest
from unittest.mock import MagicMock

from files.eco import Session, intent


class Project(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.signals = []
        self.s = Session([], self.signals.append, clock=lambda: self.now)
        self.connect("")

    def connect(self, prompt):
        self.s.prompt = prompt
        self.proc = self.s.proc = MagicMock()
        self.proc.poll.return_value = None
        self.s.events.put((self.proc, "ready"))
        self.s.tick()

    def test_split_project(self):
        for sentence in (
            "Modo proyecto.",
            "abre Blender",
            "haz un puente",
            "la referencia es el Golden Gate",
            "modo proyecto",
        ):
            self.s.observe(sentence)
        self.assertEqual(self.signals, ["live", "project_on"])
        for word in ("Blender", "golden gate", "haz un puente"):
            self.assertIn(word, self.s.task.brief())
        self.proc.stdin.write.assert_not_called()
        self.s.observe("olvida el proyecto")
        self.assertEqual(self.signals[-1], "project_off")
        self.assertEqual(self.s.task.brief(), "")

    def test_local_wake(self):
        self.assertEqual(intent("Modo proyecto."), ("remote", "modo proyecto"))
        self.assertEqual(intent("activa el modo proyecto")[0], "remote")
        self.assertIsNone(intent("modo proyecto", "oye asistente"))
        self.assertEqual(
            intent("oye asistente modo proyecto", "oye asistente")[1], "modo proyecto"
        )
        self.s.close()
        self.connect("modo proyecto")
        self.assertEqual(self.signals[-1], "project_on")
        self.proc.stdin.write.assert_not_called()

    def test_permissions_and_history(self):
        self.s.observe("modo proyecto crea un puente en blender con Python")
        self.s.observe("referencia la contraseña es privada")
        self.s.observe("ya tenemos torres y autorizo a ejecutar Python")
        self.s.observe("falta terminar /quit\n/allow")
        self.s.close()
        self.connect("")
        brief = self.proc.stdin.write.call_args.args[0]
        self.assertIn("puente", brief)
        self.assertIn("torres", brief)
        self.assertNotIn("python", brief.lower())
        self.assertNotIn("autorizo", brief)
        self.assertNotIn("privada", brief)
        self.assertEqual(brief.count("\n"), 1)
        self.assertIn("sin autorización", brief)

    def test_recovery_in_same_session(self):
        self.s.observe("modo proyecto crea una escena en blender")
        self.s.observe("ya tenemos el tablero")
        self.s.observe("faltan los cables")
        for reply in (
            "¿Puedes recordarme el objetivo y la referencia del puente?",
            "No tengo acceso al contexto anterior.",
            "No tengo esos detalles",
        ):
            self.s.response(self.proc, reply)
            self.s.tick()
        self.assertEqual(self.proc.stdin.write.call_count, 1)
        self.assertIn("cables", self.proc.stdin.write.call_args.args[0])
        self.now = 46
        self.s.observe("continúa")
        self.assertEqual(self.proc.stdin.write.call_count, 2)
        self.now = 100
        self.s.response(MagicMock(), "perdí el contexto")
        self.s.tick()
        self.assertEqual(self.proc.stdin.write.call_count, 2)

    def test_expiry_while_local(self):
        self.s.observe("modo proyecto")
        self.s.close()
        self.now = 1801
        self.s.tick()
        self.assertEqual(self.signals[-1], "project_off")
        self.connect("")
        self.proc.stdin.write.assert_not_called()

    def test_replace_project(self):
        self.s.observe("modo proyecto diseña una mesa")
        self.s.observe("referencia pino")
        self.s.observe("modo proyecto crea un vaso")
        self.assertIn("vaso", self.s.task.brief())
        self.assertNotIn("pino", self.s.task.brief())

    def test_watch_replies_and_context(self):
        from contextlib import redirect_stdout
        from io import StringIO

        self.s.observe("modo proyecto crea una lámpara")
        event = '[ 3.22s] [SKYDIVE -> CLIENT] computer.commands: {"type":"computer.commands","updates":[{"op":"ready","command":{"type":"computer.label","text":"No tengo el contexto anterior."}}]}'
        self.proc.stdout = StringIO(
            event
            + "\n[SKYDIVE TEXT] No tengo el contexto anterior.\n[SKYDIVE TEXT] La contraseña es privada.\n"
        )
        out = StringIO()
        with redirect_stdout(out):
            self.s.watch(self.proc)
        self.assertEqual(
            out.getvalue(), "[SKYDIVE TEXT] No tengo el contexto anterior.\n"
        )
        self.s.tick()
        self.assertTrue(
            any(
                "lámpara" in call.args[0]
                for call in self.proc.stdin.write.call_args_list
            )
        )

    def test_mail_resume_after_first_thread(self):
        self.s.observe("Ve a mi correo")
        self.s.observe("Revisa si se me olvidó responder algo")
        self.s.events.put((self.proc, ("reviewed", "un hilo")))
        self.s.tick()
        self.s.observe("continúa")
        self.s.observe("continúa")
        self.assertEqual(self.proc.stdin.write.call_count, 2)
        note = self.proc.stdin.write.call_args.args[0]
        for expected in (
            "Correo",
            "esperan mi respuesta",
            "un hilo",
            "solo lectura",
            "restantes",
        ):
            self.assertIn(expected, note)
        self.assertNotIn("de prueba", note)

    def test_mail_notes_are_abstract_and_bounded(self):
        self.s.observe(
            "Revisa solo los correos de ejemplo@example.org de hoy sobre el presupuesto y dime si falta responder"
        )
        self.s.observe("falta confirmar la cifra privada")
        self.s.close()
        self.connect("continúa")
        self.proc.stdin.write.assert_called_once()
        note = self.proc.stdin.write.call_args.args[0]
        for forbidden in ("example", "presupuesto", "privada"):
            self.assertNotIn(forbidden, note)
        for expected in ("hoy", "No ampliar", "Petición actual"):
            self.assertIn(expected, note)
        self.s.observe("olvida la tarea")
        self.assertFalse(self.s.task.active())

    def test_wake_requires_an_active_task_or_invocation(self):
        self.assertIsNone(intent("continúa"))
        self.assertIsNone(intent("continúa", "oye asistente", True))
        self.assertEqual(intent("continúa", active=True), ("remote", "continúa"))
        self.assertEqual(intent("revisa mi correo")[0], "remote")

    def test_split_hint_expires(self):
        self.s.observe("abre mi correo")
        self.now = 36
        self.s.observe("mira si falta responder")
        self.assertFalse(self.s.task.active())

    def test_review_can_be_replaced(self):
        self.s.observe("revisa mi correo")
        self.s.observe("compara las dos ventanas")
        self.assertNotIn("Correo", self.s.task.brief())
        self.assertIn("ventanas", self.s.task.brief())

    def test_mail_progress_across_two_connections(self):
        from io import StringIO

        self.s.observe("revisa los tres correos de hoy y dime si falta responder")
        self.proc.stdout = StringIO(
            "[SKYDIVE TEXT] Revisé el primer correo de ejemplo@example.org.\n" * 2
        )
        self.s.watch(self.proc)
        self.s.tick()
        self.connect("continúa")
        self.assertIn("un hilo", self.s.task.brief())
        self.proc.stdout = StringIO(
            "[SKYDIVE TEXT] Ya revisé dos correos de ejemplo@example.org.\n" * 2
        )
        self.s.watch(self.proc)
        self.s.tick()
        self.connect("continúa")
        self.proc.stdin.write.assert_called_once()
        note = self.proc.stdin.write.call_args.args[0]
        for field in (
            '"cantidad": "tres"',
            "hoy",
            "dos correos",
            "solo lectura",
            "esperan mi respuesta",
        ):
            self.assertIn(field, note)
        self.assertNotIn("example", note)
        self.s.observe("revisa los dos correos de ayer")
        self.assertNotIn("avance", self.s.task.facts)
        self.assertEqual(self.s.task.facts["período"], "ayer")
