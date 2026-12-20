#!/usr/bin/python
"""Split modified key chords in Blender only. Never replay a failed action."""

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Freefall v0.13.3 uses an evdev US virtual keyboard.
MODS = ((4, 29), (1, 42), (8, 56))


def blender_focus():
    def focused(node):
        if node.get("focused"):
            return node.get("app_id") or ""
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            app = focused(child)
            if app:
                return app
        return ""

    try:
        if os.getenv("HYPRLAND_INSTANCE_SIGNATURE"):
            output = subprocess.check_output(
                ["hyprctl", "-j", "activewindow"],
                timeout=0.25,
                stderr=subprocess.DEVNULL,
            )
            app = json.loads(output).get("class", "")
        elif os.getenv("SWAYSOCK"):
            output = subprocess.check_output(
                ["swaymsg", "-t", "get_tree", "-r"],
                timeout=0.25,
                stderr=subprocess.DEVNULL,
            )
            app = focused(json.loads(output))
        else:
            return False
        return app.lower() in ("blender", "org.blender.blender")
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return False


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
    for line in lines:
        command = json.loads(line)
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
