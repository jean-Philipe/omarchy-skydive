"""Resident Spanish speech, isolated from GTK and the desktop agent."""

import json
import os
import queue
import re
import select
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path.home() / ".local/share/skydive-tts"
VOICES = ("luna", "alba", "ef_dora", "em_alex", "em_santa")
STYLES = {
    "luna": {"af_bella": 0.50, "af_heart": 0.25, "ef_dora": 0.25},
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
            bufsize=0,
        )
        os.set_blocking(self.proc.stdin.fileno(), False)

    def send(self, text):
        if not self.proc or self.proc.poll() is not None:
            self.flag.unlink(missing_ok=True)
            return
        if text is None:
            # Restore input independently of the synthesis and playback threads.
            self.flag.with_name("interrupted").touch(mode=0o600)
        try:
            payload = (json.dumps(text, ensure_ascii=False) + "\n").encode()
            if len(payload) > 4096 or self.proc.stdin.write(payload) != len(payload):
                self.proc.kill()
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
    if voice in STYLES:
        voice = sum(model.get_voice_style(k) * v for k, v in STYLES[voice].items())
    audio, rate = model.create(text, voice=voice, speed=1.08, lang="es")
    if rate != 24000 or not len(audio) or len(audio) > rate * 45:
        raise ValueError("audio")
    return (audio.clip(-1, 1) * 32767).astype("<i2").tobytes()


class Interruption:
    """Compare 40 ms of microphone audio to our own recent playback, in memory."""

    def __init__(self, headphones=False):
        self.headphones = headphones
        self.reference = b""
        self.started = time.monotonic()
        self.hits = 0
        self.gain = None
        self.offset = None
        self.frames = 0

    def detect(self, pcm, rate):
        import numpy as np

        mic = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
        if rate == 48000:
            mic = mic[::2]
            rate = 24000
        mic -= mic.mean()
        level = float(np.sqrt(np.mean(mic * mic)))
        if self.offset is not None:
            self.offset += 960
        speech = (
            level > 300 and np.mean(np.signbit(mic[1:]) != np.signbit(mic[:-1])) < 0.4
        )
        if speech and not self.headphones:
            elapsed = time.monotonic() - self.started
            first = max(0, int((elapsed - 0.65) * 24000))
            ref = np.frombuffer(self.reference, dtype="<i2")[
                first : first + 21600
            ].astype(np.float32)
            if rate != 24000:
                ref = (
                    np.interp(
                        np.arange(0, len(ref), 24000 / rate), np.arange(len(ref)), ref
                    ).astype(np.float32)
                    if len(ref)
                    else ref
                )
            n = len(mic)
            if len(ref) >= n:
                integral = np.cumsum(np.r_[0.0, ref.astype(np.float64) ** 2])
                energy = np.maximum(integral[n:] - integral[:-n], n * 100**2)
                scores = np.abs(np.correlate(ref, mic)) / (level * np.sqrt(n * energy))
                best = int(scores.argmax())
                if self.offset is not None:
                    predicted = round((self.offset - first) * rate / 24000)
                    window = rate // 250
                    if window < predicted < len(scores) - window:
                        close = (
                            predicted
                            - window
                            + int(
                                scores[predicted - window : predicted + window].argmax()
                            )
                        )
                        if scores[best] < 0.66 or scores[close] > 0.42:
                            best = close
                corr = float(scores[best])
                gain = level / np.sqrt(energy[best] / n)
                if corr > 0.60:
                    self.offset = first + round(best * 24000 / rate)
                    self.gain = (
                        gain if self.gain is None else self.gain * 0.85 + gain * 0.15
                    )
                speech = corr < 0.38 or (
                    corr < 0.65 and self.gain is not None and gain > 1.65 * self.gain
                )
        self.frames += 1
        # Ignore the tail of the triggering utterance and the speaker attack.
        # Headphones need no acoustic settling time.
        if not self.headphones and self.frames <= 5:
            self.hits = 0
            return False
        self.hits = self.hits + 1 if speech else 0
        return self.hits >= (2 if self.headphones else 3)


def listen(playback):
    path = playback.flag.with_name("interrupt.sock")
    path.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
        server.bind(str(path))
        server.listen(2)
        while True:
            conn, _ = server.accept()
            with conn:
                conn.settimeout(0.05)
                try:
                    packet = conn.recv(8192)
                    rate = int.from_bytes(packet[:4], "little")
                    current = playback.detector
                    interrupt = False
                    if (
                        current
                        and 8000 <= rate <= 48000
                        and len(packet) == 4 + 2 * (rate // 25)
                    ):
                        interrupt = current.detect(packet[4:], rate)
                        if interrupt and playback.detector is current:
                            playback.flag.with_name("interrupted").touch(mode=0o600)
                            playback.cancel()
                    conn.send(b"yes" if interrupt else b"no")
                except OSError:
                    pass


class Playback:
    def __init__(self, flag):
        self.flag = flag
        self.detector = None
        self.open_flag = flag.with_name("headphone-audio")
        self.generation = 0
        self.pending = queue.Queue(maxsize=3)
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
        try:
            self.pending.put_nowait((self.generation, time.monotonic(), text))
        except queue.Full:
            self.cancel()
            self.pending.put_nowait((self.generation, time.monotonic(), text))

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
                        self.flag.with_name("interrupted").unlink(missing_ok=True)
                        headphones = (BASE / "headphones").exists()
                        self.detector = Interruption(headphones)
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
                self.detector.reference += data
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
                self.detector = None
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
    playback = Playback(Path(sys.argv[2]))
    threading.Thread(target=listen, args=(playback,), daemon=True).start()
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
