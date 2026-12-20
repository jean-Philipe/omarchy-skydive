"""Resident Spanish speech, isolated from GTK and the desktop agent."""

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path.home() / ".local/share/skydive-tts"
VOICES = ("ef_dora", "em_alex", "em_santa")


def enabled():
    return (BASE / "venv/bin/python").is_file() and (BASE / "enabled").is_file()


def environment():
    paths = []
    for root in (
        BASE / "venv",
        Path.home() / ".local/share/uv/tools/whisper-ctranslate2",
    ):
        paths.extend(
            str(p) for p in sorted(root.glob("lib/python*/site-packages/nvidia/*/lib"))
        )
    if os.environ.get("LD_LIBRARY_PATH"):
        paths.append(os.environ["LD_LIBRARY_PATH"])
    return dict(
        os.environ,
        LD_LIBRARY_PATH=os.pathsep.join(paths),
        OMP_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="1",
    )


class Speaker:
    def __init__(self, folder):
        self.flag = Path(folder) / "speaking"
        self.proc = None

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        if not enabled():
            return
        try:
            self._spawn()
        except OSError:
            self.proc = None
            return False

    def _spawn(self):
        self.proc = subprocess.Popen(
            [
                BASE / "venv/bin/python",
                "-I",
                Path(__file__).resolve(),
                "worker",
                self.flag,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment(),
            text=True,
        )

    def send(self, text):
        if not self.proc or self.proc.poll() is not None:
            self.flag.unlink(missing_ok=True)
            return
        try:
            self.proc.stdin.write(json.dumps(text, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            self.flag.unlink(missing_ok=True)

    def close(self):
        if self.proc:
            try:
                self.proc.stdin.close()
            except BrokenPipeError:
                pass
            try:
                self.proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc = None
        self.flag.unlink(missing_ok=True)


def pieces(text):
    text = re.sub(r"\bSkydive\b", "Escáidáiv", text, flags=re.I)
    text = re.sub(r"\bBlender\b", "Blénder", text, flags=re.I)
    while len(text) > 100:
        stops = list(re.finditer(r"(?<=[.!?;,])\s", text[:100]))
        cut = stops[0].start() if stops else text.rfind(" ", 0, 100)
        if cut <= 0:
            cut = 100
        yield text[:cut]
        text = text[cut:].strip()
    if text:
        yield text


def engine():
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    ort.set_default_logger_severity(3)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    providers = ["CPUExecutionProvider"]
    if "CUDAExecutionProvider" in ort.get_available_providers():
        providers.insert(
            0,
            (
                "CUDAExecutionProvider",
                {
                    "cudnn_conv_algo_search": "HEURISTIC",
                    "arena_extend_strategy": "kSameAsRequested",
                    "gpu_mem_limit": 1073741824,
                },
            ),
        )
    session = ort.InferenceSession(
        str(BASE / "kokoro-v1.0.onnx"), sess_options=options, providers=providers
    )
    return Kokoro.from_session(session, str(BASE / "voices-v1.0.bin"))


def synth(model, text):
    name = (BASE / "enabled").read_text().strip()
    voice = name if name in VOICES else VOICES[0]
    audio, rate = model.create(text, voice=voice, speed=1.08, lang="es")
    if rate != 24000 or not len(audio) or len(audio) > rate * 45:
        raise ValueError("audio")
    return (audio.clip(-1, 1) * 32767).astype("<i2").tobytes()


class Playback:
    def __init__(self, flag):
        self.flag = flag
        self.generation = 0
        self.pending = queue.Queue(maxsize=3)
        self.player = None
        self.lock = threading.Lock()

    def cancel(self):
        with self.lock:
            self.generation += 1
            if self.player and self.player.poll() is None:
                self.player.terminate()
            while True:
                try:
                    self.pending.get_nowait()
                except queue.Empty:
                    break

    def submit(self, text):
        if not text:
            self.cancel()
            return
        if not isinstance(text, str) or len(text) > 600:
            return
        try:
            self.pending.put_nowait((self.generation, time.monotonic(), text))
        except queue.Full:
            self.cancel()
            self.pending.put_nowait((self.generation, time.monotonic(), text))

    def play(self, model, item):
        generation, when, text = item
        if generation != self.generation or time.monotonic() - when > 8:
            return
        player = None
        try:
            for part in pieces(text):
                if generation != self.generation:
                    return
                data = synth(model, part)
                with self.lock:
                    if generation != self.generation:
                        return
                    if not player:
                        if not (BASE / "headphones").exists():
                            self.flag.touch(mode=0o600)
                        player = self.player = subprocess.Popen(
                            [
                                "/usr/bin/pacat",
                                "--playback",
                                "--raw",
                                "--format=s16le",
                                "--rate=24000",
                                "--channels=1",
                                "--latency-msec=45",
                                "--client-name=Skydive",
                            ],
                            stdin=subprocess.PIPE,
                            bufsize=0,
                        )
                view = memoryview(data)
                while view:
                    written = player.stdin.write(view)
                    if not written:
                        raise BrokenPipeError
                    view = view[written:]
        finally:
            if player:
                player.stdin.close()
                try:
                    player.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    player.kill()
                    player.wait()
                time.sleep(0.12)
            self.player = None
            self.flag.unlink(missing_ok=True)

    def run(self):
        try:
            model = engine()
            synth(model, "Hola.")
        except Exception:
            # A broken runtime must be visible to the indicator even on idle stdin.
            os._exit(1)
        while True:
            item = self.pending.get()
            try:
                self.play(model, item)
            except (OSError, ValueError, RuntimeError):
                self.flag.unlink(missing_ok=True)


def main():
    if sys.argv[1] == "sample":
        import wave

        model = engine()
        synth(model, "Hola.")
        start = time.monotonic()
        pcm = synth(
            model,
            "Ya tengo la referencia del puente. ¿Quieres que ajustemos la iluminación?",
        )
        with wave.open(sys.argv[2], "wb") as f:
            f.setparams((1, 2, 24000, 0, "NONE", ""))
            f.writeframes(pcm)
        print(
            model.sess.get_providers()[0],
            round((time.monotonic() - start) * 1000),
            "ms",
        )
        return
    playback = Playback(Path(sys.argv[2]))
    thread = threading.Thread(target=playback.run, daemon=True)
    thread.start()
    try:
        for line in sys.stdin:
            if not thread.is_alive():
                break
            playback.submit(json.loads(line))
    finally:
        playback.cancel()


if __name__ == "__main__":
    main()
