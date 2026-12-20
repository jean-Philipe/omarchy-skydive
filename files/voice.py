"""Resident Spanish speech, isolated from GTK and the desktop agent."""

import json
import os
import queue
import re
import select
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path.home() / ".local/share/skydive-tts"
VOICES = ("luna", "alba", "ef_dora", "em_alex", "em_santa")
STYLES = {
    "alba": {"af_heart": 0.60, "af_bella": 0.40},
}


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
    def __init__(self, folder, caption=None):
        self.caption = caption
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
            stdout=subprocess.PIPE if self.caption else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment(),
            bufsize=0,
        )
        os.set_blocking(self.proc.stdin.fileno(), False)

        if self.caption:
            threading.Thread(
                target=self._events, args=(self.proc,), daemon=True
            ).start()

    def _events(self, proc):
        with proc.stdout:
            for raw in proc.stdout:
                if proc is not self.proc:
                    return
                if raw.startswith(b"caption "):
                    self.caption(json.loads(raw[8:]))

    def send(self, text):
        if not self.proc or self.proc.poll() is not None:
            self.flag.unlink(missing_ok=True)
            return
        if text is None:
            # Restore input independently of the synthesis and playback threads.
            self.flag.with_name("interrupted").touch(mode=0o600)
        try:
            payload = (json.dumps(text, ensure_ascii=False) + "\n").encode()
            # Nonblocking writes up to PIPE_BUF are atomic. A full pipe may
            # reject a new reply, but it must never kill a playing utterance.
            if len(payload) > 4096:
                return False
            if self.proc.stdin.write(payload) != len(payload):
                if text is None:
                    self.proc.kill()
                return False
            return True
        except (OSError, ValueError):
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
        self.flag.with_name("headphone-audio").unlink(missing_ok=True)


def pieces(text):
    text = re.sub(r"\bSkydive\b", "Escáidáiv", text, flags=re.I)
    text = re.sub(r"\bBlender\b", "Blénder", text, flags=re.I)
    # Keep normal replies in one utterance so commas retain their prosody.
    while len(text) > 180:
        stops = list(re.finditer(r"(?<=[.!?])\s", text[:180]))
        cut = stops[0].start() if stops else text.rfind(" ", 0, 180)
        if cut <= 0:
            cut = 180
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
    luna = voice == "luna"
    if luna:
        voice = "ef_dora"
    elif voice in STYLES:
        voice = sum(model.get_voice_style(k) * v for k, v in STYLES[voice].items())
    audio, rate = model.create(
        text, voice=voice, speed=1.0 if luna else 1.08, lang="es-419" if luna else "es"
    )
    if rate != 24000 or not len(audio) or len(audio) > rate * 45:
        raise ValueError("audio")
    if luna:
        import numpy as np

        # Raise pitch slightly while retaining the Spanish speaker's intonation.
        # Synthesize at normal speed so the final tempo stays near 1.08x.
        audio = np.interp(np.arange(0, len(audio), 1.08), np.arange(len(audio)), audio)
    return (audio.clip(-1, 1) * 32767).astype("<i2").tobytes()


class Playback:
    def __init__(self, flag, caption=None):
        self.caption = caption
        self.flag = flag
        self.open_flag = flag.with_name("headphone-audio")
        self.generation = 0
        self.pending = queue.Queue(maxsize=64)
        self.player = None
        self.lock = threading.Lock()

    def cancel(self):
        with self.lock:
            self.generation += 1
            if self.player and self.player.poll() is None:
                self.player.kill()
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
        # Backpressure must never cancel the current sentence or evict older replies.
        try:
            self.pending.put_nowait((self.generation, text))
        except queue.Full:
            return False
        return True

    def write_audio(self, player, data, generation, marker):
        # Never let a stalled audio server pin the input gate.
        fd = player.stdin.fileno()
        os.set_blocking(fd, False)
        view = memoryview(data)
        heartbeat = 0
        while view:
            if generation != self.generation:
                return
            if marker.with_name("interrupted").exists():
                raise InterruptedError("microphone resumed")
            if not select.select([], [fd], [], 0.7)[1]:
                raise TimeoutError("audio stalled")
            written = player.stdin.write(view[:4096])
            if not written:
                raise BrokenPipeError
            view = view[written:]
            if time.monotonic() >= heartbeat:
                marker.touch(mode=0o600)
                heartbeat = time.monotonic() + 0.1

    def play(self, model, item):
        generation, text = item
        if generation != self.generation:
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
                        self.flag.with_name("interrupted").unlink(missing_ok=True)
                        headphones = (BASE / "headphones").exists()
                        marker = self.open_flag if headphones else self.flag
                        marker.touch(mode=0o600)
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
                            # Bound queued PCM to 85 ms so drain does not cut off a sentence.
                            pipesize=4096,
                        )
                        if self.caption:
                            self.caption(text)
                self.write_audio(player, data, generation, marker)
            if player:
                player.stdin.close()
                player.wait(timeout=0.7)
        except (OSError, subprocess.TimeoutExpired):
            pass
        finally:
            try:
                if player:
                    if player.poll() is None:
                        player.kill()
                    player.stdin.close()
                    player.wait(timeout=0.3)
                    if generation == self.generation:
                        time.sleep(0.12)
            finally:
                if self.caption and player:
                    self.caption(None)
                self.open_flag.unlink(missing_ok=True)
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
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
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

    def caption(text):
        print("caption " + json.dumps(text), flush=True)

    playback = Playback(Path(sys.argv[2]), caption)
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
