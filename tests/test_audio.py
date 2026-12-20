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

    def test_noise_does_not_interrupt_and_expired_marker_does_not_mute(self):
        script = (Path(__file__).resolve().parents[1] / "files/pacat").read_text()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            flag = path / "speaking"
            fake = path / "source"
            fake.write_text("#!/bin/sh\ncat\n")
            fake.chmod(0o700)
            bridge = path / "meter"
            bridge.write_text(script.replace("/usr/bin/pacat", str(fake)))
            for stale in (False, True):
                flag.touch()
                (path / "interrupted").unlink(missing_ok=True)
                if stale:
                    os.utime(flag, (1, 1))
                pcm = bytes([42]) * 3840 * (1 if stale else 6)
                out = subprocess.check_output(
                    ["python", bridge, "--record", "--rate=48000", "--format=s16le"],
                    env=dict(os.environ, SKYDIVE_LEVEL=d + "/level"),
                    input=pcm,
                    timeout=3,
                )
                self.assertEqual(out, pcm if stale else bytes(len(pcm)))
                self.assertFalse((path / "interrupted").exists())
