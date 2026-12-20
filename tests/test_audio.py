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
            pcm = struct.pack("<1920h", *([0] * 1919), -2048)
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
