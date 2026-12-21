"""Wayland text entry with printable evdev positions only. Never touches the clipboard."""

import ctypes as c
import os
import time
from contextlib import contextmanager

P = c.c_void_p
U = c.c_uint


class Message(c.Structure):
    _fields_ = [("name", c.c_char_p), ("signature", c.c_char_p), ("types", P)]


class Interface(c.Structure):
    _fields_ = [
        ("name", c.c_char_p),
        ("version", c.c_int),
        ("count", c.c_int),
        ("methods", c.POINTER(Message)),
        ("events", c.c_int),
        ("listeners", P),
    ]


# zwp_virtual_keyboard_v1 has no incoming events. Keep descriptors alive for the connection.
methods = (Message * 4)(
    Message(b"keymap", b"uhu"),
    Message(b"key", b"uuu"),
    Message(b"modifiers", b"uuuu"),
    Message(b"destroy", b""),
)
keyboard = Interface(b"zwp_virtual_keyboard_v1", 1, 4, methods)
create = (Message * 1)(Message(b"create_virtual_keyboard", b"on"))
manager = Interface(b"zwp_virtual_keyboard_manager_v1", 1, 1, create)


@contextmanager
def connect():
    lib = c.CDLL("libwayland-client.so.0")

    def function(name, ret, *args):
        f = getattr(lib, name)
        f.restype = ret
        f.argtypes = args
        return f

    open_display = function("wl_display_connect", P, c.c_char_p)
    close = function("wl_display_disconnect", None, P)
    marshal = function("wl_proxy_marshal_flags", P, P, U, P, U, U)
    listen = function("wl_proxy_add_listener", c.c_int, P, P, P)
    roundtrip = function("wl_display_roundtrip", c.c_int, P)
    display = open_display(None)
    if not display:
        raise OSError("Wayland unavailable")

    def sync():
        if roundtrip(display) < 0:
            raise OSError("Wayland disconnected")

    try:
        registry = marshal(
            display,
            1,
            c.byref(Interface.in_dll(lib, "wl_registry_interface")),
            1,
            0,
            None,
        )
        names = {}

        @c.CFUNCTYPE(None, P, P, U, c.c_char_p, U)
        def add(data, reg, name, iface, version):
            names.setdefault(iface, name)

        @c.CFUNCTYPE(None, P, P, U)
        def remove(data, reg, name):
            pass

        callbacks = (P * 2)(c.cast(add, P), c.cast(remove, P))
        if not registry or listen(registry, callbacks, None):
            raise OSError("registry")
        sync()

        def bind(iface):
            if iface.name not in names:
                raise OSError("Missing Wayland interface")
            result = marshal(
                registry,
                0,
                c.byref(iface),
                1,
                0,
                U(names[iface.name]),
                c.c_char_p(iface.name),
                U(1),
                None,
            )
            if not result:
                raise OSError("bind")
            return result

        seat = bind(Interface.in_dll(lib, "wl_seat_interface"))
        mgr = bind(manager)
        kb = marshal(mgr, 0, c.byref(keyboard), 1, 0, P(seat), None)
        if not kb:
            raise OSError("keyboard")

        def send(op, *args):
            marshal(kb, op, None, 1, 0, *(U(v) for v in args))

        yield send, sync
        send(3)
        sync()
    finally:
        close(display)


# Dynamic sequential assignments starting at 1 collide with Esc, Backspace and Tab.
PRINTABLE = (*range(2, 14), *range(16, 28), *range(30, 42), *range(43, 54))


def chunks(text):
    mapping = {" ": 57, "\n": 28}
    start = 0
    for i, ch in enumerate(text):
        if ch not in mapping and len(mapping) - 2 == len(PRINTABLE):
            yield text[start:i], mapping
            mapping = {" ": 57, "\n": 28}
            start = i
        if ch not in mapping:
            mapping[ch] = PRINTABLE[len(mapping) - 2]
    if text[start:]:
        yield text[start:], mapping


def keymap(mapping):
    codes = []
    symbols = []
    for ch, code in mapping.items():
        key = f"<K{code}>"
        codes.append(f"{key} = {code + 8};")
        symbol = {" ": "space", "\n": "Return"}.get(ch, f"U{ord(ch):04X}")
        symbols.append(f"key {key} {{ [ {symbol} ] }};")
    return (
        'xkb_keymap { xkb_keycodes "safe" { minimum=8; maximum=255; '
        + "".join(codes)
        + '}; xkb_types "safe" { include "complete" }; xkb_compatibility "safe" { include "complete" }; xkb_symbols "safe" {'
        + "".join(symbols)
        + "}; };\0"
    ).encode()


def write(text, check):
    if not text or any(not ch.isprintable() and ch != "\n" for ch in text):
        raise ValueError("unsupported control")
    with connect() as (send, sync):
        for part, mapping in chunks(text):
            data = keymap(mapping)
            fd = os.memfd_create("keymap")
            try:
                os.write(fd, data)
                os.lseek(fd, 0, 0)
                send(0, 1, fd, len(data))
                sync()
            finally:
                os.close(fd)
            time.sleep(0.035)
            for i, ch in enumerate(part):
                if i % 16 == 0 or ch == "\n":
                    sync()
                    check()
                stamp = int(time.monotonic() * 1000) & 0xFFFFFFFF
                send(1, stamp, mapping[ch], 1)
                send(1, stamp, mapping[ch], 0)
                if i % 5 == 4:
                    sync()
                time.sleep(0.002)
            sync()


def matches(root, roles, limit=64):
    from gi.repository import Atspi as A

    mode = A.CollectionMatchType
    rule = A.MatchRule.new(
        None, mode.ALL, None, mode.ALL, roles, mode.ANY, None, mode.ALL, False
    )
    result = A.Collection.get_matches(
        root, rule, A.CollectionSortOrder.CANONICAL, limit, True
    )
    if len(result) >= limit:
        raise ValueError("Ambiguous document")
    return result


def inspect_editor(pid, title):
    """Query only the active mail document. Never return labels or window titles to the agent."""
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi as A

    A.set_timeout(220, 400)
    desktop = A.get_desktop(0)
    app = next(node for node in children(desktop) if node.get_process_id() == pid)
    frames = [f for f in children(app) if f.get_name() == title]
    if len(frames) != 1:
        raise ValueError("Unknown window")
    docs = matches(frames[0], [A.Role.DOCUMENT_WEB])
    # Chromium materializes its accessibility tree lazily when queried.
    if not docs:
        frames[0].get_child_count()
        frames[0].get_state_set()
        frames[0].get_role()
        frames[0].get_attributes()
        for _ in range(8):
            time.sleep(0.05)
            docs = matches(frames[0], [A.Role.DOCUMENT_WEB])
            if docs:
                break
    if len(docs) > 1:
        # Embedded frames may expose additional web documents in Chromium.
        docs = [
            doc for doc in docs if doc.get_name() and title.startswith(doc.get_name())
        ]
    if len(docs) != 1:
        raise ValueError("Unknown document")
    nodes = matches(docs[0], [A.Role.ENTRY, A.Role.TEXT, A.Role.DIALOG])
    bodies = []
    focused = None
    composing = False
    for node in nodes:
        if node.get_role() == A.Role.DIALOG:
            composing = True
            continue
        state = node.get_state_set()
        if not state.contains(A.StateType.EDITABLE):
            continue
        name = (node.get_name() or "").strip().casefold()
        multiline = state.contains(A.StateType.MULTI_LINE)
        body = multiline and name in (
            "message body",
            "cuerpo del mensaje",
            "cuerpo del correo",
            "mensaje",
            "body",
        )
        subject = name in ("subject", "asunto")
        composing |= multiline or subject
        if body:
            bodies.append(node)
        if state.contains(A.StateType.FOCUSED):
            focused = (node, "body" if body else "subject" if subject else "other")
    return composing, focused, bodies


def children(node):
    return (node.get_child_at_index(i) for i in range(node.get_child_count()))


def focused(node):
    from gi.repository import Atspi as A
    from gi.repository import GLib

    context = GLib.MainContext.default()
    for _ in range(16):
        if not context.pending():
            break
        context.iteration(False)
    node.clear_cache()
    return node.get_state_set().contains(A.StateType.FOCUSED)


def content(node, depth=0):
    """Chromium exposes wrapped block elements as object placeholders in AT-SPI."""
    from gi.repository import Atspi as A

    if depth > 12 or node.get_child_count() > 512:
        raise ValueError("Complex document")
    raw = A.Text.get_text(node, 0, -1)
    if "\ufffc" not in raw:
        return raw.replace("\xa0", " ")
    parts = []
    for child in children(node):
        if not child.is_text():
            raise ValueError("Non-text object")
        value = content(child, depth + 1)
        if child.get_attributes().get("tag") in ("div", "p"):
            if parts:
                parts.append("\n")
            if value == "\n":
                value = ""
        parts.append(value)
    if not parts:
        raise ValueError("No text")
    return "".join(parts)


def verified(before, after, text, selection):
    if not text:
        return False
    if selection is not None:
        left, right = selection
        return (
            0 <= left < right <= len(before)
            and after == before[:left] + text + before[right:]
        )
    if len(after) != len(before) + len(text):
        return False
    # An insertion may share characters with the following text.
    at = after.find(text)
    while at >= 0:
        if before == after[:at] + after[at + len(text) :]:
            return True
        at = after.find(text, at + 1)
    return False


def insert(node, kind, text, same_window):
    from gi.repository import Atspi as A

    if kind not in ("body", "subject") or (kind == "subject" and "\n" in text):
        raise ValueError("Unsupported field")

    def check():
        if not same_window() or not focused(node):
            raise ValueError("Focus changed")

    check()
    before = content(node)
    selection = None
    if A.Text.get_n_selections(node):
        selected = A.Text.get_selection(node, 0)
        selection = selected.start_offset, selected.end_offset
        if A.Text.get_text(node, 0, -1).replace("\xa0", " ") != before:
            if selection == (0, A.Text.get_character_count(node)):
                selection = (0, len(before))
            else:
                raise ValueError("Ambiguous selection")
    write(text, check)
    deadline = time.monotonic() + 0.55
    while True:
        check()
        if verified(before, content(node), text, selection):
            return
        if time.monotonic() >= deadline:
            raise ValueError("Readback mismatch")
        time.sleep(0.035)
