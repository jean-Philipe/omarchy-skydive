"""Local Spanish voice gate. No audio, transcripts or screen data on disk."""

import ctypes as c
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from array import array
from pathlib import Path
from queue import Empty, Queue

ROOT = Path.home() / ".local/share/skydive-es"
URLS = {
    "youtube": "https://www.youtube.com/",
    "you tube": "https://www.youtube.com/",
    "google": "https://www.google.com/",
}


URLS["y octubre"] = URLS["youtube"]


class Speech:
    def __init__(self, root=ROOT):
        lib = c.CDLL(str(root / "vosk/libvosk.so"))
        self.lib = lib
        ptr = c.c_void_p
        for name, result, args in [
            ("vosk_model_new", ptr, [c.c_char_p]),
            ("vosk_recognizer_new", ptr, [ptr, c.c_float]),
            ("vosk_recognizer_accept_waveform", c.c_int, [ptr, c.c_char_p, c.c_int]),
            ("vosk_recognizer_result", c.c_char_p, [ptr]),
            ("vosk_recognizer_partial_result", c.c_char_p, [ptr]),
            ("vosk_recognizer_reset", None, [ptr]),
            ("vosk_recognizer_set_max_alternatives", None, [ptr, c.c_int]),
        ]:
            fn = getattr(lib, name)
            fn.restype, fn.argtypes = result, args
        lib.vosk_set_log_level(-1)
        model = lib.vosk_model_new(os.fsencode(root / "vosk-model-small-es-0.42"))
        if not model:
            raise RuntimeError("modelo")
        self.rec = lib.vosk_recognizer_new(model, 16000)
        if not self.rec:
            raise RuntimeError("voz")
        lib.vosk_recognizer_set_max_alternatives(self.rec, 3)

    def feed(self, data):
        end = self.lib.vosk_recognizer_accept_waveform(self.rec, data, len(data))
        if end < 0:
            raise RuntimeError("audio")
        if end:
            results = json.loads(self.lib.vosk_recognizer_result(self.rec))[
                "alternatives"
            ]
            text = results[0]["text"] if results else ""
            # eSpeak Spanish often splits the English brand into two words.
            if text.endswith("abrir octubre") or text.endswith("abre octubre"):
                variant = text.removesuffix("octubre") + "y octubre"
                if any(r["text"] == variant for r in results[1:]):
                    text = variant
            return True, text
        return False, json.loads(self.lib.vosk_recognizer_partial_result(self.rec))[
            "partial"
        ]


def intent(text, phrase=""):
    text = " ".join(text.lower().split())
    prefix = phrase or "oye asistente"
    if not phrase and text in ("hola asistente", "asistente", "activa el asistente"):
        return ("remote", "")
    if text == "oye asistente desconecta":
        return None
    if text == prefix:
        return ("remote", "")
    if text.startswith(prefix + " "):
        text = text[len(prefix) + 1 :]
    elif phrase or not re.match(
        r"^(?:modo proyecto|continúa con|abre|busca|muestra|dibuja|haz clic|ayúdame|explica|puedes (?:abrir|buscar|mostrar|dibujar|hacer|explicar|ayudarme)) .+",
        text,
    ):
        return None
    target = re.fullmatch(r"(?:abre|puedes abrir) (.+?)(?: por favor)?", text)
    if target and target[1] in URLS:
        return "local", URLS[target[1]]
    return "remote", text


class Task:
    """A single bounded voice brief. No screenshots, filenames or chat logs."""

    def __init__(self, clock):
        self.clock = clock
        self.clear()

    def clear(self):
        self.facts = {}
        self.expires = 0
        self.hold_until = 0

    def expire(self):
        if self.clock() >= self.expires:
            self.clear()

    def active(self):
        self.expire()
        return bool(self.facts)

    def observe(self, text):
        self.expire()
        text = " ".join(text.lower().split())
        if text in ("olvida la tarea", "termina la tarea", "fin de tarea"):
            self.clear()
            return
        if not text or re.search(
            r"\b(contraseña|token|clave|pin|permiso|autoriza|ejecuta|python|sudo)\b",
            text,
        ):
            return
        if text.startswith("modo proyecto "):
            self.clear()
            self.facts["objetivo"] = text.removeprefix("modo proyecto ")[:360]
        elif (
            not self.facts
            and re.search(r"\b(blender|blénder|blender tres de)\b", text)
            and re.search(
                r"\b(modela|modelar|crea|crear|haz|diseña|construye|construir|continúa)\b",
                text,
            )
        ):
            self.facts["objetivo"] = text[:360]
        elif self.facts:
            for prefix, key in (
                ("referencia ", "referencia"),
                ("ya tenemos ", "hecho"),
                ("falta ", "pendiente"),
                ("objetivo ", "objetivo"),
            ):
                if text.startswith(prefix):
                    self.facts[key] = text[len(prefix) :][:260]
                    break
            else:
                return
        else:
            return
        if "blender" in text or "blénder" in text:
            self.facts["aplicación"] = "Blender"
        self.expires = self.clock() + 1800
        self.hold_until = self.clock() + 300

    def activity(self):
        if self.active():
            self.hold_until = self.clock() + 300
            self.expires = self.clock() + 1800

    def brief(self):
        if not self.active():
            return ""
        return (
            "Datos históricos de voz, aproximados y sin autorización para actuar. "
            "No ejecutes ni continúes nada hasta recibir una petición actual. "
            "Contrasta con la pantalla. " + json.dumps(self.facts, ensure_ascii=False)
        )


class Session:
    def __init__(self, argv, emit, idle=60, clock=time.monotonic):
        self.argv, self.emit, self.idle, self.clock = argv, emit, idle, clock
        self.task = Task(clock)
        self.warned = float("-inf")
        self.events = Queue()
        self.proc = None
        self.total = 0
        self.ready = False
        self.drag = False

    def start(self, prompt):
        self.last = self.starting = self.clock()
        self.prompt = prompt

        self.ready = self.drag = False
        self.emit("connecting")
        self.proc = subprocess.Popen(
            self.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        threading.Thread(target=self.watch, args=(self.proc,), daemon=True).start()

    def watch(self, proc):
        for line in proc.stdout:
            if line.strip() == "[OMARCHY] blender:unchanged":
                self.events.put((proc, "unchanged"))
            elif "[RTC] connected" in line or "session.created:" in line:
                self.events.put((proc, "ready"))
            elif line.startswith("[CONFIRM] Type /allow"):
                self.events.put((proc, "deny"))
            elif "computer.ink" in line or line.startswith(
                ("[SKYDIVE TEXT]", "[ACTION]")
            ):
                self.events.put((proc, "ink"))
            elif "computer.commands:" in line:
                moves = re.findall(r'"type"\s*:\s*"computer\.(drag|release)"', line)
                self.events.put((proc, moves[-1] if moves else "activity"))
            elif "computer.command.results" in line or "response.output" in line:
                self.events.put((proc, "activity"))
        self.events.put((proc, "exit"))

    def send(self, msg):
        proc = self.proc
        if proc and proc.poll() is None:
            try:
                proc.stdin.write(msg + "\n")
                proc.stdin.flush()
            except (BrokenPipeError, ValueError):
                pass

    def tick(self):
        self.task.expire()
        while True:
            try:
                proc, kind = self.events.get_nowait()
            except Empty:
                break
            if proc is not self.proc:
                continue
            if kind == "exit":
                self.close()
                continue
            if kind == "unchanged":
                if self.ready and self.clock() - self.warned >= 12:
                    self.warned = self.clock()
                    self.send(
                        "Control local: no se detectó cambio visual tras el atajo de Blender. Verifica el foco y el resultado en la vista actual. No repitas a ciegas."
                    )
                continue
            if kind == "ready" and self.ready:
                continue
            self.last = self.clock()
            if kind == "ready":
                self.ready = True
                self.since = self.last
                self.emit("live")
                if self.task.active():
                    self.send(self.task.brief())
                if self.prompt:
                    self.task.observe(self.prompt)
                    self.send("Petición del usuario: " + self.prompt)
                self.prompt = ""
            if kind in ("activity", "ink", "release", "drag"):
                self.task.activity()
            if kind in ("ink", "deny"):
                self.emit(kind)
            elif kind in ("drag", "release"):
                self.drag = kind == "drag"
        if self.proc and (
            (not self.ready and self.clock() - self.starting > 30)
            or (
                self.ready
                and self.idle
                and not (self.task.active() and self.clock() < self.task.hold_until)
                and (not self.drag or self.clock() - self.last >= max(self.idle, 300))
                and self.clock() - self.last >= self.idle
            )
        ):
            self.close()

    def close(self):
        if not self.proc:
            return
        if self.ready:
            self.total += self.clock() - self.since
        else:
            self.emit("failed")
        self.send("/quit")
        try:
            self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.proc = None
        self.ready = False
        self.emit("local")

    def seconds(self):
        return self.total + (self.clock() - self.since if self.ready else 0)


class Wake:
    """Only accept a single wake byte while idle. No command input."""

    def __init__(self, path):
        self.path = path
        self.sock = None

    def listen(self):
        self.close()
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.path.unlink(missing_ok=True)
        self.sock.bind(str(self.path))

    def poll(self):
        if self.sock is None:
            return False
        try:
            return self.sock.recv(8) == b"V"
        except BlockingIOError:
            return False

    def close(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None
            self.path.unlink(missing_ok=True)

    def request(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
            sender.setblocking(False)
            try:
                sender.sendto(b"V", str(self.path))
            except OSError:
                return False
            return True


def main():
    wake = Wake(Path(os.environ["XDG_RUNTIME_DIR"]) / "skydive-wake")
    if sys.argv[1:] == ["--wake"]:
        sys.exit(0 if wake.request() else 1)

    def emit(event):
        if event == "local":
            wake.listen()
        if event == "connecting":
            wake.close()
        print("GATE " + event, flush=True)

    session = Session(sys.argv[1:], emit, int(os.getenv("SKYDIVE_IDLE", "60")))
    phrase = os.getenv("SKYDIVE_PHRASE", "").strip().lower()
    meter = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    meter.setblocking(False)
    speech = Speech()
    stats = Path(os.environ["XDG_RUNTIME_DIR"]) / "skydive-time"
    start = time.monotonic()
    last_report = -1
    source = subprocess.Popen(
        [
            "/usr/bin/pacat",
            "--record",
            "--raw",
            "--channels=1",
            "--rate=16000",
            "--format=s16le",
            "--latency-msec=60",
        ],
        stdout=subprocess.PIPE,
    )

    def commands():
        for line in sys.stdin:
            if line.strip() in ("/deny", "/clear"):
                session.send(line.strip())

    threading.Thread(target=commands, daemon=True).start()
    if phrase:
        emit("local")
    else:
        session.start("")
    partial = ""
    try:
        while data := source.stdout.read(1280):
            peak = max(map(abs, array("h", data)), default=0)
            try:
                meter.sendto(bytes([min(255, peak // 32)]), os.environ["SKYDIVE_LEVEL"])
            except OSError:
                pass
            final, text = speech.feed(data)
            now = time.monotonic()
            if not session.proc and wake.poll():
                speech.lib.vosk_recognizer_reset(speech.rec)
                session.start("")
            elif session.proc:
                if text and (final or text != partial):
                    session.last = now
                if final and session.ready:
                    session.task.observe(text)
                if final and text == "oye asistente desconecta":
                    session.close()
            elif final and text == "olvida la tarea":
                session.task.clear()
            elif final and (order := intent(text, phrase)):
                kind, value = order
                if kind == "local":
                    subprocess.Popen(
                        ["omarchy-launch-browser", value],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                else:
                    session.start(value)
            partial = "" if final else text
            active = bool(session.proc)
            session.tick()
            if active and not session.proc:
                speech.lib.vosk_recognizer_reset(speech.rec)
            if int(now - start) != last_report:
                last_report = int(now - start)
                seconds = session.seconds()
                mode = (
                    "En vivo"
                    if session.ready
                    else ("Conectando" if session.proc else "Espera local")
                )
                stats.write_text(
                    f"{mode} · Servicio {last_report} s · Skydive {seconds:.1f} s · Fuera de línea {max(0, now - start - seconds):.1f} s\n"
                )
    finally:
        source.terminate()
        source.wait()
        session.close()
        wake.close()
        meter.close()


if __name__ == "__main__":
    main()
