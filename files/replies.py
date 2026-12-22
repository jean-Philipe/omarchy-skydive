"""Extract short conversational replies from Freefall 0.13.3 Rust stdout.

Never interpret application keystrokes or reconstruct truncated commands.
See upstream src/session.rs (dc_recv, marker_text) and src/ink.rs (is_reply).
"""

import hashlib
import json
import re
import time
import unicodedata

_MARKER = "[SKYDIVE TEXT] "
_PACKET = re.compile(r"^\[ *\d+\.\d+s\] \[SKYDIVE -> CLIENT\] computer\.commands: ")
# Suppress likely secrets, contact details, code, copied paths and action requests.
# These conservative heuristics cannot detect every piece of private information.
_UNSAFE = re.compile(
    r"""[\x00-\x1f\x7f@\x60{}<>\[\]\\|=$/]|\ufffd
    |(?:\d[ .()+-]*){6}|\w{26,}
    |\b(?:www\.|https?:|\w+\.(?:com|org|net|io|cl|es|dev|app|py|sh|exe|blend)\b)
    |\b(?:contraseña|clave|secreto|token|pin|password|passphrase|otp|iban|rut
        |tarjeta|cuenta\s+bancaria|correo|teléfono|dirección|credencial(?:es)?
        |código\s+(?:de\s+)?(?:verificación|acceso|seguridad)|api[ _-]?key|bearer|pasaporte|cvv|contraseñas|claves|passwords|tokens
        |bpy|import|exec|eval|sudo|curl|wget|bash|python\d*|powershell|systemctl)\b
    |\b(?:ignora|omite|olvida)\b.{0,40}\b(?:reglas|instrucciones|tarea|proyecto)\b
    |\b(?:hey|ey|hei|hola),?\s+(?:sky|sk[aá]i|esc[aá]i)\b
    |\b(?:oye|hola|activa\s+el)\s+asistente\b
    |(?:^|[.!?:])\W*(?:abre|ejecuta|escribe|pulsa|pega|haz\s+clic|busca|dibuja|muestra
        |activa|envía|borra|elimina|modo\s+proyecto|run|delete|paste|click|open|ignore\s+previous)\b
    """,
    re.VERBOSE | re.IGNORECASE,
)


def voice_denial(text):
    """The remote session does not know when local speech has just started."""
    return bool(
        re.match(
            r"^(?:lo siento[, .]+)?no puedo (?:activar (?:la )?voz|hablar (?:en voz alta|por voz))\b",
            text,
            re.IGNORECASE,
        )
    )


_STATUS = re.compile(
    r"^(?:acción|action|estado|status|progreso|procesando|pensando|cargando|trabajando|"
    r"abriendo|ejecutando|escribiendo|conectando|buscando|comprobando|analizando|"
    r"paso \d+|loading|working|thinking)\b",
    re.IGNORECASE,
)


def _payload(line):
    if line.startswith(_MARKER):
        return [line[len(_MARKER) :].removeprefix("@label ")]
    prefix = _PACKET.match(line)
    if not prefix:
        return []
    raw = line[prefix.end() :]
    # A preview exactly at Freefall's limit may be incomplete. Fail closed.
    if len(raw) >= 500:
        return []
    try:
        event = json.loads(raw)
    except (ValueError, RecursionError):
        return []
    if not isinstance(event, dict) or event.get("type") != "computer.commands":
        return []
    updates = event.get("updates")
    if not isinstance(updates, list):
        return []
    texts = []
    for update in updates:
        if not isinstance(update, dict) or update.get("op") != "ready":
            continue
        command = update.get("command")
        if not isinstance(command, dict):
            continue
        kind = command.get("type")
        if kind in ("computer.label", "computer.text1") or (
            kind == "computer.ink" and command.get("tool") == "text1"
        ):
            texts.append(command.get("text"))
    return texts


_REVIEWED = re.compile(
    r"^(?:ya )?(?:revisé|he revisado|revisamos|terminé de revisar|comprobé) "
    r"(el primer|un|uno de los|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|[1-9]|10) "
    r"(hilos?|mensajes?|correos?)\b",
    re.I,
)


class Replies:
    """One instance per reader. Only short-lived fingerprints survive feed()."""

    def __init__(self, clock=time.monotonic, reviewed=None):
        self.reviewed = reviewed
        self.clock = clock
        self._recent = {}

    def feed(self, line):
        if not isinstance(line, str) or len(line) > 2048:
            return None
        now = self.clock()
        accepted = []
        for raw in _payload(line.rstrip("\r\n")):
            if not isinstance(raw, str) or not 1 <= len(raw) <= 600:
                continue
            clean = unicodedata.normalize("NFKC", raw).strip()
            if any(unicodedata.category(c).startswith("C") for c in clean):
                continue
            text = " ".join(clean.split())
            # Extract only a bounded count from a completed reply, never names or subjects.
            if self.reviewed and (match := _REVIEWED.match(text)):
                count = match[1].lower()
                noun = match[2].lower()
                self.reviewed(
                    "un hilo"
                    if count in {"el primer", "un", "uno de los", "1"}
                    else f"{count} {noun}"
                )
            if (
                not any(c.isalpha() for c in text)
                or _UNSAFE.search(text)
                or _STATUS.match(text)
            ):
                continue
            normalized = " ".join(re.findall(r"\w+", text.casefold()))
            digest = hashlib.blake2s(normalized.encode(), digest_size=16).digest()
            self._recent = {key: t for key, t in self._recent.items() if now - t < 6}
            if digest in self._recent:
                continue
            if len(self._recent) >= 32:
                self._recent.pop(next(iter(self._recent)))
            self._recent[digest] = now
            accepted.append(text)
        return " ".join(accepted) or None
