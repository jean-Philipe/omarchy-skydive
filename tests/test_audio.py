import os
import socket
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path


class Meter(unittest.TestCase):
    def test_original_samples_and_peak(self):
        # Replace the device command only in this disposable copy.
        script = (Path(__file__).resolve().parents[1] / "files/pacat").read_text()
        with (
            tempfile.TemporaryDirectory() as d,
            socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as meter,
        ):
            address = d + "/peak"
            meter.bind(address)
            meter.settimeout(1)
            fake = Path(d) / "fake"
            fake.write_text("#!/bin/sh\nexec cat\n")
            fake.chmod(0o700)
            bridge = Path(d) / "meter.py"
            bridge.write_text(script.replace("/usr/bin/pacat", str(fake)))
            pcm = struct.pack("<960h", *([0] * 959), -2048)
            out = subprocess.check_output(
                ["python", bridge, "--record", "--format=s16le"],
                env=dict(os.environ, SKYDIVE_LEVEL=address),
                input=pcm,
                timeout=4,
            )
            self.assertEqual(out, pcm)
            self.assertEqual(meter.recv(8), bytes([64]))
            (Path(d) / "speaking").touch()
            muted = subprocess.check_output(
                ["python", bridge, "--record", "--format=s16le"],
                env=dict(os.environ, SKYDIVE_LEVEL=address),
                input=pcm,
                timeout=4,
            )
            self.assertEqual(muted, bytes(len(pcm)))
            self.assertEqual(meter.recv(8), bytes([0]))

    def test_barge_in_keeps_onset(self):
        import threading

        script = (Path(__file__).resolve().parents[1] / "files/pacat").read_text()
        with (
            tempfile.TemporaryDirectory() as d,
            socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as server,
        ):
            path = Path(d)
            (path / "speaking").touch()
            server.bind(str(path / "interrupt.sock"))
            server.listen()
            server.settimeout(2)
            packets = []

            def decide():
                for verdict in (b"no", b"no", b"no", b"yes"):
                    sock, _ = server.accept()
                    with sock:
                        packets.append(sock.recv(4096))
                        sock.send(verdict)

            listener = threading.Thread(target=decide)
            listener.start()
            bridge = path / "meter"
            fake = path / "source"
            fake.write_text("#!/bin/sh\ncat\n")
            fake.chmod(0o700)
            bridge.write_text(script.replace("/usr/bin/pacat", str(fake)))
            blocks = [bytes([i]) * 3840 for i in range(1, 6)]
            output = subprocess.check_output(
                ["python", bridge, "--record", "--rate=48000", "--format=s16le"],
                env=dict(os.environ, SKYDIVE_LEVEL=d + "/level"),
                input=b"".join(blocks),
                timeout=4,
            )
            listener.join(3)
            self.assertEqual(
                packets, [(48000).to_bytes(4, "little") + b for b in blocks[:4]]
            )
            self.assertEqual(output, bytes(3840) + b"".join(blocks[1:]))
