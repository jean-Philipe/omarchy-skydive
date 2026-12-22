#!/usr/bin/python
"""Wayland input policy for editors. Never replay a failed action."""

import hashlib
import json
import os
import re
import select
import socket
import subprocess
import sys
import time
from pathlib import Path

if __package__:
    from . import draft, textops
else:
    import draft
    import textops

# Freefall v0.13.3 uses an evdev US virtual keyboard.
MODS = ((4, 29), (1, 42), (8, 56))


def window_info():
    def focused(node):
        if node.get("focused"):
            return node
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            app = focused(child)
            if app:
                return app
        return {}

    try:
        if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
            output = subprocess.check_output(
                ["hyprctl", "-j", "activewindow"],
                timeout=0.25,
                stderr=subprocess.DEVNULL,
            )
            node = json.loads(output)
        elif os.getenv("SWAYSOCK"):
            output = subprocess.check_output(
                ["swaymsg", "-t", "get_tree", "-r"],
                timeout=0.25,
                stderr=subprocess.DEVNULL,
            )
            node = focused(json.loads(output))
        else:
            return None
        return node
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        pass
    return None


def active_window():
    node = window_info() or {}
    app = node.get("class") or node.get("app_id") or ""
    if app.lower() in ("blender", "org.blender.blender"):
        return node.get("pid") or -1
    return None


def target():
    node = window_info() or {}
    return (
        node.get("pid"),
        node.get("title") or node.get("name") or "",
        node.get("address") or node.get("id"),
    )


def mail_window(window):
    return bool(re.search(r"\b(?:gmail|outlook)\b|mail\.google\.com", window[1], re.I))


def blocked_mail(command, window, mask, held):
    op = command["op"]
    if (op == "press" and command.get("code") in (1, 15, 28, 96)) or op == "modifiers":
        return True
    if mask or held or op == "key":
        return True
    composing, field, _ = draft.inspect_editor(*window[:2])
    if target() != window:
        return True
    if op == "button":
        # No virtual clicks in a compose surface, including unsaved or minimized dialogs.
        return (
            composing
            or marker().with_name("draft-body").exists()
            or command.get("code") != 272
        )
    if op == "press":
        code = command.get("code")
        mods = command.get("mods", 0)
        if not composing:
            return mods != 0 or code not in (103, 105, 106, 108, 104, 109)
        if not field or field[1] not in ("body", "subject"):
            return True
        pin = marker().with_name("draft-body")
        if pin.exists() and (
            field[1] != "body" or pin.read_bytes() != body_id(window, field[0])
        ):
            return True
        return not (
            (code == 30 and mods == 4)
            or (code in (102, 103, 105, 106, 107, 108) and mods in (0, 1, 4, 5))
        )
    return True


def mail_event(command, mask, held):
    op = command.get("op")
    if (
        op in ("move", "motion", "scroll", "axis")
        or (op in ("key", "button") and command.get("down") is False)
        or (op == "modifiers" and command.get("mods") == 0)
    ):
        return False
    guard = marker()
    if not guard:
        return False
    if guard.with_name("draft-busy").exists():
        return True
    window = target()
    if not mail_window(window):
        # A draft may have lost focus. Do not route its next action to another app.
        return (
            guard.with_name("draft-body").exists()
            or guard.with_name("draft-error").exists()
        )
    if guard.with_name("draft-error").exists():
        return True
    try:
        return blocked_mail(command, window, mask, held)
    except Exception:
        # Accessibility can disappear between events. Never fall back to a blind click.
        return True


def body_id(window, node):
    # The pin contains neither the window title nor any field content.
    address = f"{window[0]}:{window[2]}:{node.app.bus_name}:{node.path}"
    return hashlib.sha256(address.encode()).digest()


def formatted(text):
    # Retired markers must not leak into a document from an older session.
    return "[[UI" in text.upper() or re.search(r"\[\[(?:P|BR|REEMPLAZAR|SIN_GUIONES)\]\]", text)


def write_mail(window, text, guard):
    return write_field(window, text, guard, mail=True)


def write_field(window, text, guard, *, mail):
    pending = guard.with_name("draft-busy")
    error = guard.with_name("draft-error")
    if error.exists():
        return 1
    try:
        pending.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        return 1
    started = False
    try:
        if formatted(text) and not text.startswith(textops.PREFIX):
            raise ValueError("Invalid request")
        edit = textops.parse(text)
        pin = guard.with_name("draft-body")
        previous = pin.read_bytes() if pin.exists() else None
        if not mail and previous:
            raise ValueError("Mail editor pinned")
        if target() != window or not window[0] or not window[2]:
            raise ValueError("Window changed")
        follow = guard.with_name("edit-target")
        if edit.op == "show":
            if mail:
                raise ValueError("Protected document")
            draft.show(*window[:2], edit.label, lambda: target() == window)
            return 0
        if mail:
            _, field, bodies = draft.inspect_editor(*window[:2])
            if edit.op == "focus":
                if (
                    len(bodies) != 1
                    or bodies[0].get_name().strip().casefold()
                    != edit.label.strip().casefold()
                ):
                    raise ValueError("Only the unique mail body may receive focus")
                field = (bodies[0], "body")
            if not field or field[1] not in ("body", "subject"):
                raise ValueError("Unverified editor")
            if field[1] == "body":
                identity = body_id(window, field[0])
                if (
                    len(bodies) != 1
                    or identity != body_id(window, bodies[0])
                    or (previous and previous != identity)
                ):
                    raise ValueError("Ambiguous body")
            elif previous or edit.op != "insert" or "\n" in edit.text:
                raise ValueError("Protected field")
        else:
            _, field, _ = draft.inspect_editor(
                *window[:2], generic=True, label=edit.label or None
            )
        node, kind = field
        if target() != window:
            raise ValueError("Window changed")
        if edit.op != "focus" and follow.exists():
            if follow.read_bytes() != body_id(window, node):
                raise ValueError("Target changed after focus or selection")
        if edit.op == "focus":
            draft.reveal_field(node, lambda: target() == window)
            if not draft.focused(node):
                node.grab_focus()
                time.sleep(0.1)
            if not draft.focused(node) or target() != window:
                raise ValueError("Focus not confirmed")
            follow.write_bytes(body_id(window, node))
            return 0
        if mail and kind == "body" and not previous:
            with pin.open("xb") as out:
                out.write(identity)
        started = True
        draft.insert(
            node,
            kind,
            edit.text,
            lambda: target() == window,
            replace_body=edit.op == "field",
            edit=edit,
        )
        if edit.op == "select":
            follow.write_bytes(body_id(window, node))
        else:
            follow.unlink(missing_ok=True)
        return 0
    except Exception as exc:
        if not started or isinstance(exc, draft.NotStarted):
            print("[OMARCHY] draft:unverified", file=sys.stderr, flush=True)
            return 1
        error.touch(mode=0o600)
        print("[OMARCHY] draft:failed", file=sys.stderr, flush=True)
        return 1
    finally:
        pending.unlink(missing_ok=True)


def blender_focus():
    return active_window() is not None


US = {}
for base, plain, shift in (
    (2, "1234567890-=", "!@#$%^&*()_+"),
    (16, "qwertyuiop[]", "QWERTYUIOP{}"),
    (30, "asdfghjkl;'", 'ASDFGHJKL:"'),
    (41, "`", "~"),
    (43, "\\", "|"),
    (44, "zxcvbnm,./", "ZXCVBNM<>?"),
    (57, " ", ""),
):
    for mods, row in enumerate((plain, shift)):
        for code, key in enumerate(row, base):
            US[key] = (
                json.dumps(dict(op="press", code=code, mods=mods)).encode() + b"\n"
            )


def marker():
    level = os.getenv("SKYDIVE_LEVEL")
    return Path(level).parent / "typing-error" if level else None


def probe(path, data):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        sock.connect(str(path))
        sock.sendall(data)
        return sock.recv(16)


def expect(worker, message, deadline):
    if (
        not select.select(
            [worker.stdout], [], [], max(0, min(0.35, deadline - time.monotonic()))
        )[0]
        or worker.stdout.readline() != message
    ):
        raise OSError("No keyboard acknowledgement")


def type_chunk(base, text, deadline):
    # The native worker sends each press AND release before acknowledging it.
    if not all(ch in US for ch in text):
        subprocess.run(
            ["/usr/bin/wtype", "-s", "45", "--", text],
            check=True,
            timeout=max(0.01, min(1.2, deadline - time.monotonic())),
        )
        return
    with subprocess.Popen(
        [base / "freefall-wayland.bin"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as worker:
        try:
            expect(worker, b"ready\n", deadline)
            for n, ch in enumerate(text):
                if n and not n % 8:
                    time.sleep(0.002)
                worker.stdin.write(US[ch])
                worker.stdin.flush()
                expect(worker, b"ok\n", deadline)
            worker.stdin.close()
            if worker.wait(timeout=0.2):
                raise OSError("Keyboard failed to close")
        finally:
            if worker.poll() is None:
                worker.kill()


def literal(base, args):
    text = args[-1]
    pid = active_window()
    blocked = marker()
    if formatted(text) and (not blocked or pid is not None):
        return 1
    pending = blocked.with_name("typing-active") if blocked else None
    if blocked and (
        blocked.with_name("draft-error").exists()
        or blocked.with_name("draft-busy").exists()
    ):
        return 1
    if blocked and pid and blocked.with_name("draft-body").exists():
        return 1
    if pid and blocked and (blocked.exists() or pending.exists()):
        return 1
    if pid is None and blocked:
        window = target()
        if mail_window(window):
            return write_mail(window, text, blocked)
        if text.startswith(textops.PREFIX):
            return write_field(window, text, blocked, mail=False)
        if formatted(text) or blocked.with_name("draft-body").exists():
            return 1
        if not window[0] and (
            os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or os.getenv("SWAYSOCK")
        ):
            return 1
    if pid is None or len(text) < 8:
        os.execv("/usr/bin/wtype", ["wtype", *args])
    path = Path(os.environ["XDG_RUNTIME_DIR"]) / f"skydive-blender-{pid}.sock"
    guarded = path.is_socket()
    deadline = time.monotonic() + 2.4
    try:
        if blocked:
            pending.touch(mode=0o600, exist_ok=False)
        if re.search(r"([a-zA-Z])\1{11}", text) or any(
            ord(c) < 32 or ord(c) == 127 for c in text
        ):
            raise ValueError("Unexpected repetition or control character")
        for i in range(0, len(text), 192):
            chunk = text[i : i + 192]
            if active_window() != pid or time.monotonic() > deadline:
                raise ValueError("Deadline or window changed")
            status = probe(path, b"begin") if guarded else b"skip"
            if status not in (b"ready", b"skip") or (
                guarded and status == b"skip" and len(text) > 64
            ):
                raise ValueError("Unverified cursor")
            type_chunk(base, chunk, deadline)
            if status == b"ready":
                digest = hashlib.sha256(chunk.encode()).digest()
                until = min(deadline, time.monotonic() + 0.45)
                while probe(path, digest) != b"ok":
                    if time.monotonic() >= until:
                        raise ValueError("Readback mismatch")
                    time.sleep(0.025)
        if blocked:
            pending.unlink()
        return 0
    except (OSError, ValueError, subprocess.SubprocessError):
        if blocked:
            blocked.touch(mode=0o600)
            pending.unlink(missing_ok=True)
        return 1


def chord(command, focus, held, mask):
    mods = command.get("mods", 0)
    code = command.get("code")
    if (
        command.get("op") != "press"
        or mask
        or held
        or not mods
        or mods & ~13
        or code in (29, 42, 54, 56, 97, 100, 125, 126)
        or not focus()
    ):
        return [command]
    keys = [key for bit, key in MODS if mods & bit]
    return [
        *({"op": "key", "code": k, "down": True} for k in keys),
        {"op": "modifiers", "mods": mods},
        {"op": "key", "code": code, "down": True},
        {"op": "key", "code": code, "down": False},
        {"op": "modifiers", "mods": 0},
        *({"op": "key", "code": k, "down": False} for k in reversed(keys)),
    ]


def modifier_edges(previous, target, focus):
    # A hold and a press can arrive as distinct RPCs. Release our own keys
    # even if the focused window changed in between.
    down = target & 13 if target and not target & ~13 and focus() else 0
    events = [
        {"op": "key", "code": code, "down": True}
        for bit, code in MODS
        if down & bit and not previous & bit
    ]
    events.append({"op": "modifiers", "mods": target})
    events.extend(
        {"op": "key", "code": code, "down": False}
        for bit, code in reversed(MODS)
        if previous & bit and not down & bit
    )
    return events, down


def frame():
    """Compare only a low resolution, in-memory sample of the shared output."""
    command = ["grim", "-s", "0.12", "-t", "ppm"]
    if "--output" in sys.argv:
        command += ["-o", sys.argv[sys.argv.index("--output") + 1]]
    elif not os.getenv("SWAYSOCK"):
        return None
    try:
        data = subprocess.check_output(
            [*command, "-"], stderr=subprocess.DEVNULL, timeout=0.28
        )
    except (subprocess.SubprocessError, OSError):
        return None
    return hashlib.blake2s(data).digest() if data.startswith(b"P6") else None


def relay(lines, worker, focus=blender_focus):
    held = set()
    mask = physical = 0
    if worker.stdout.readline().strip() != "ready":
        return 1
    print("ready", flush=True)
    guard = marker()
    warned = False
    mail_warned = False
    letters = {*range(16, 26), *range(30, 39), *range(44, 51)}
    for line in lines:
        command = json.loads(line)
        if mail_event(command, mask, held):
            if guard:
                guard.with_name("draft-blocked").touch(mode=0o600)
            if not mail_warned:
                print("[OMARCHY] draft:blocked", file=sys.stderr, flush=True)
                mail_warned = True
            print("ok", flush=True)
            continue
        if (
            guard
            and (guard.exists() or guard.with_name("typing-active").exists())
            and (command["op"] == "press" or command.get("down"))
            and focus()
        ):
            if not warned:
                print("[OMARCHY] blender:typing-failed", file=sys.stderr, flush=True)
                warned = True
            print("ok", flush=True)
            continue
        if (
            command["op"] == "key"
            and command.get("down")
            and command["code"] in letters
            and not mask
            and focus()
        ):
            # Autorepeat starts before a round trip to the model completes.
            # A later standalone release is harmless (native worker is idempotent).
            command = {"op": "press", "code": command["code"], "mods": 0}
        if command["op"] == "modifiers":
            events, physical = modifier_edges(physical, command["mods"], focus)
        else:
            events = chord(command, focus, held, mask)
        verify = (
            command["op"] == "press"
            and command["code"] in (44, 57)
            and (physical or len(events) > 1)
            and (command["mods"] | physical) & 4
        )
        before = frame() if verify else None
        for i, event in enumerate(events):
            if i and event["op"] == "key":
                time.sleep(0.018)
            worker.stdin.write(json.dumps(event) + "\n")
            worker.stdin.flush()
            if worker.stdout.readline().strip() != "ok":
                return 1
        if command["op"] == "modifiers":
            mask = command["mods"]
        if command["op"] == "key":
            (held.add if command["down"] else held.discard)(command["code"])
        if before:
            time.sleep(0.17)
            if before == frame():
                print("[OMARCHY] blender:unchanged", file=sys.stderr, flush=True)
        print("ok", flush=True)
    return 0


def main():
    binary = Path(__file__).with_name("freefall-wayland.bin")
    with subprocess.Popen(
        [binary, *sys.argv[1:]],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as worker:
        try:
            return relay(sys.stdin, worker)
        finally:
            worker.stdin.close()
            try:
                worker.wait(timeout=0.7)
            except subprocess.TimeoutExpired:
                worker.terminate()


if __name__ == "__main__":
    sys.exit(main())
