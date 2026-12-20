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
    "alba": {"af_heart": 0.60, "af_bella": 0.40},
}


def enabled():
    return (BASE / "venv/bin/python").is_file() and (
        BASE / "kokoro-v1.0.onnx"
    ).is_file()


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


class Supertonic:
    """Optional local model. Keep its original sample rate through playback."""

    def __init__(self, name):
        root = BASE / "supertonic3"
        sys.path.insert(0, str(root / "sdk"))
        os.environ["HF_HUB_OFFLINE"] = "1"
        import onnxruntime as ort
        from supertonic import TTS, loader

        ort.set_default_logger_severity(3)
        loader.DEFAULT_ONNX_PROVIDERS = [
            "CUDAExecutionProvider",
            "CPUExecutionProvider",
        ]
        self.tts = TTS(
            model="supertonic-3",
            model_dir=root,
            auto_download=False,
            intra_op_num_threads=3,
            inter_op_num_threads=1,
        )
        self.style = self.tts.get_voice_style(name.upper())
        self.sample_rate = self.tts.sample_rate
        self.sess = self.tts.model.vocoder_ort
        if self.sample_rate != 44100:
            raise ValueError("Unexpected Supertonic sample rate")

    def generate(self, text):
        samples, _ = self.tts.synthesize(
            text, self.style, total_steps=8, speed=1.05, lang="es"
        )
        return samples.reshape(-1)


def sample_rate(model):
    return model.sample_rate if isinstance(model, Supertonic) else 24000


def selected_voice():
    # Older clients deleted the preference when muting.
    try:
        return (BASE / "enabled").read_text().strip()
    except FileNotFoundError:
        return "luna"


def engine():
    name = selected_voice()
    if name in ("f2", "f3"):
        return Supertonic(name)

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


def kokoro_audio(model, text):
    name = selected_voice()
    voice = name if name in VOICES else VOICES[0]
    luna = voice == "luna"
    if luna:
        voice = "ef_dora"
    elif voice in STYLES:
        voice = sum(model.get_voice_style(k) * v for k, v in STYLES[voice].items())
    audio, rate = model.create(
        text, voice=voice, speed=1.0 if luna else 1.08, lang="es-419" if luna else "es"
    )
    if rate != 24000:
        raise ValueError("Unexpected Kokoro sample rate")
    return audio


def synth(model, text):
    audio = (
        model.generate(text)
        if isinstance(model, Supertonic)
        else kokoro_audio(model, text)
    )
    if not len(audio) or len(audio) > sample_rate(model) * 45:
        raise ValueError("audio")
    return (audio.clip(-1, 1) * 32767).astype("<i2").tobytes()


class Echo:
    """Compare microphone blocks only with our own PCM, in the optional TTS process."""

    def __init__(self, flag):
        self.path = str(flag.with_name("echo.sock"))
        self.reference = None

    def track(self, data, rate):
        import numpy as np

        pcm = np.frombuffer(data, dtype="<i2")
        self.reference = (
            time.monotonic(),
            np.interp(
                np.arange(0, len(pcm), rate / 16000), np.arange(len(pcm)), pcm
            ).astype(np.float32),
        )

    def clean(self, data):
        import numpy as np

        ref = self.reference
        if ref is None:
            return data
        start, pcm = ref
        offset = int((time.monotonic() - start) * 16000)
        window = pcm[max(0, offset - 12800) : offset + 3200]
        mic = np.frombuffer(data, dtype="<i2").astype(np.float32)
        n = len(mic)
        if len(window) < n or not n:
            return data
        dots = np.correlate(window, mic)
        sums = np.cumsum(np.r_[0.0, window * window], dtype=np.float64)
        power = sums[n:] - sums[:-n] + 1
        score = dots**2 / (power * (float(mic @ mic) + 1))
        i = int(score.argmax())
        gain = dots[i] / power[i]
        # Unrelated speech must pass through. Correlation alone never triggers a stop.
        if score[i] < 0.10 or abs(gain) > 1.5:
            return data
        if score[i] > 0.88:
            return bytes(len(data))
        return (
            np.clip(mic - gain * window[i : i + n], -32768, 32767)
            .astype("<i2")
            .tobytes()
        )

    def serve(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
            try:
                Path(self.path).unlink(missing_ok=True)
                server.bind(self.path)
                server.listen(1)
            except OSError:
                return
            while True:
                conn, _ = server.accept()
                with conn:
                    try:
                        conn.settimeout(0.02)
                        data = conn.recv(1280)
                        if len(data) == 1280:
                            conn.sendall(self.clean(data))
                    except OSError:
                        pass


class Playback:
    def __init__(self, flag, caption=None):
        self.caption = caption
        self.flag = flag
        self.echo = None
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
        expected_end = 0.0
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
                                f"--rate={sample_rate(model)}",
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
                if self.echo and not headphones:
                    self.echo.track(data, sample_rate(model))
                expected_end = max(time.monotonic(), expected_end) + len(data) / (
                    2 * sample_rate(model)
                )
                self.write_audio(player, data, generation, marker)
            if player:
                player.stdin.close()
                # PulseAudio may accept a burst faster than the sink plays it.
                # Allow the remaining PCM duration to drain, still bounded on stalls.
                deadline = time.monotonic() + min(
                    3.0, 0.7 + max(0, expected_end - time.monotonic())
                )
                while generation == self.generation:
                    try:
                        player.wait(timeout=0.2)
                        break
                    except subprocess.TimeoutExpired:
                        if time.monotonic() >= deadline:
                            raise
                        marker.touch(mode=0o600)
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
                if self.echo:
                    self.echo.reference = None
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
            f.setparams((1, 2, sample_rate(model), 0, "NONE", ""))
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
    playback.echo = Echo(playback.flag)
    threading.Thread(target=playback.echo.serve, daemon=True).start()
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
