"""Optional read-only Blender text verifier, started with blender -P."""

import hashlib
import os
import socket
import time
from pathlib import Path


def snapshot(screen):
    texts = [
        a.spaces.active.text
        for a in screen.areas
        if a.type == "TEXT_EDITOR" and a.spaces.active.text
    ]
    if len(texts) != 1:
        return None
    doc = texts[0]
    body = doc.current_line.body
    pos = doc.current_character
    selected = (doc.current_line_index, pos) != (
        doc.select_end_line_index,
        doc.select_end_character,
    )
    return doc.as_pointer(), doc.current_line_index, body[:pos], selected


def watch():
    import bpy

    address = (
        Path(os.environ["XDG_RUNTIME_DIR"]) / f"skydive-blender-{os.getpid()}.sock"
    )
    address.unlink(missing_ok=True)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(address))
    listener.listen(2)
    listener.setblocking(False)
    previous = None
    expires = 0

    def poll():
        nonlocal previous, expires
        if time.monotonic() > expires:
            previous = None
        try:
            connection, _ = listener.accept()
        except BlockingIOError:
            return 0.025
        with connection:
            connection.settimeout(0.01)
            try:
                request = connection.recv(64)
                screen = bpy.context.screen
                current = snapshot(screen) if screen else None
                if request == b"begin":
                    previous = current
                    expires = time.monotonic() + 2
                    if not current:
                        answer = b"skip"
                    elif current[-1]:
                        answer = b"selection"
                    else:
                        answer = b"ready"
                elif (
                    previous
                    and current
                    and previous[:2] == current[:2]
                    and current[2].startswith(previous[2])
                ):
                    suffix = current[2][len(previous[2]) :]
                    answer = (
                        b"ok"
                        if hashlib.sha256(suffix.encode()).digest() == request
                        else b"pending"
                    )
                else:
                    answer = b"pending"
                if answer == b"ok":
                    previous = None
                connection.sendall(answer)
            except OSError:
                pass
        return 0.01

    bpy.app.timers.register(poll, persistent=True)


if __name__ == "__main__":
    watch()
