"""Wayland text entry with printable evdev positions only. Never touches the clipboard."""

import ctypes as c
import os
import re
import time
from contextlib import contextmanager

if __package__:
    from . import textops
else:
    import textops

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


def layout(text):
    # Keep one keymap until the last release. Changing it with pending key
    # events can reinterpret the tail of a long message on the receiver.
    chars = list(dict.fromkeys(ch for ch in text if ch not in " \n"))
    if not text or any(
        not ch.isprintable() and ch not in ("\n", "\xa0") for ch in text
    ):
        raise ValueError("Unsupported control")
    if len(chars) > 2 * len(PRINTABLE):
        raise ValueError("Too many distinct characters for a single keymap")
    keys = {" ": (57, 0), "\n": (28, 0)}
    codes = ["<SPCE> = 65;", "<RTRN> = 36;"]
    symbols = ["key <SPCE> { [ space ] };", "key <RTRN> { [ Return ] };"]
    for i, ch in enumerate(chars[: len(PRINTABLE)]):
        code = PRINTABLE[i]
        keys[ch] = (code, 0)
        codes.append(f"<K{code}> = {code + 8};")
        upper = i + len(PRINTABLE)
        if upper < len(chars):
            other = chars[upper]
            keys[other] = (code, 1)
        else:
            other = ch
        symbols.append(
            f'key <K{code}> {{ type="TWO_LEVEL", [ U{ord(ch):04X}, U{ord(other):04X} ] }};'
        )
    data = (
        'xkb_keymap { xkb_keycodes "safe" { minimum=8; maximum=255; '
        + "".join(codes)
        + '}; xkb_types "safe" { include "complete" }; xkb_compatibility "safe" { include "complete" }; xkb_symbols "safe" {'
        + "".join(symbols)
        + "}; };\0"
    ).encode()
    return data, keys


def write(text, check, progress=None, on_input=None):
    data, keys = layout(text)
    with connect() as (send, sync):
        fd = os.memfd_create("keymap")
        try:
            os.write(fd, data)
            os.lseek(fd, 0, 0)
            send(0, 1, fd, len(data))
            sync()
        finally:
            os.close(fd)
        time.sleep(0.04)
        shift = 0
        try:
            for i, ch in enumerate(text):
                if i == 8 or i % 16 == 0 or ch == "\n":
                    sync()
                    check()
                if (
                    progress
                    and i
                    and text[i - 1] != "\n"
                    and (i == 8 or i % 64 == 0 or ch == "\n")
                ):
                    progress(i)
                code, level = keys[ch]
                if level != shift:
                    send(2, level, 0, 0, 0)
                    shift = level
                stamp = int(time.monotonic() * 1000) & 0xFFFFFFFF
                if i == 0 and on_input:
                    on_input()
                send(1, stamp, code, 1)
                send(1, stamp, code, 0)
                if i % 5 == 4:
                    sync()
                time.sleep(0.003)
        finally:
            if shift:
                send(2, 0, 0, 0, 0)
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


def edge_document(title, frame, name):
    # Edge decorates the same web title differently in Wayland and AT-SPI.
    if not name or not name.strip():
        return False
    if not frame[len(name) :].replace("\u200b", "").startswith(" - Microsoft Edge"):
        return False
    for label in (title, frame):
        if not label.startswith(name + " "):
            return False
        suffix = label[len(name) :].replace("\u200b", "")
        if " - Microsoft Edge" not in suffix:
            return False
    return True


def document(pid, title, native=False):
    """Resolve one document or native frame in the foreground process. Never return labels or window titles to the agent."""
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi as A

    A.set_timeout(220, 400)
    desktop = A.get_desktop(0)
    app = next(node for node in children(desktop) if node.get_process_id() == pid)
    windows = list(children(app))
    frames = [f for f in windows if f.get_name() == title]
    if not frames and "Microsoft Edge" in title.replace("\u200b", ""):
        candidates = []
        for frame in windows:
            frame_name = frame.get_name() or ""
            if "Microsoft Edge" not in frame_name.replace("\u200b", ""):
                continue
            if any(
                edge_document(title, frame_name, d.get_name())
                for d in matches(frame, [A.Role.DOCUMENT_WEB])
            ):
                candidates.append(frame)
        frames = candidates
    if len(frames) != 1:
        raise ValueError("Unknown window")
    docs = matches(frames[0], [A.Role.DOCUMENT_WEB])
    # Chromium materializes its accessibility tree lazily when queried.
    if not docs and (
        not native
        or any(
            browser in title
            for browser in (
                "Chromium",
                "Google Chrome",
                "Microsoft Edge",
                "Microsoft\u200b Edge",
            )
        )
    ):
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
    if (
        native
        and not docs
        and frames[0].get_name() == title
        and frames[0].get_attributes().get("toolkit") == "gtk"
    ):
        docs = [frames[0]]
    if len(docs) != 1:
        raise ValueError("Unknown document")
    if frames[0].get_name() != title and not edge_document(
        title, frames[0].get_name() or "", docs[0].get_name()
    ):
        raise ValueError("Document changed")
    return docs[0]


def show(pid, title, label, same_window):
    """Scroll to one accessible target, without clicking it or executing a page script."""
    doc = document(pid, title)
    from gi.repository import Atspi as A

    targets = matches(doc, [A.Role.HEADING, A.Role.LINK, A.Role.PUSH_BUTTON], 256)
    nodes = [
        n
        for n in targets
        if (n.get_name() or "").strip().casefold() == label.strip().casefold()
    ]
    if len(nodes) != 1 or not same_window():
        raise ValueError("No unique element")
    node = nodes[0]

    def visible():
        box = A.Component.get_extents(node, A.CoordType.WINDOW)
        view = A.Component.get_extents(doc, A.CoordType.WINDOW)
        return (
            box.width > 0
            and box.height > 0
            and view.x <= box.x + box.width / 2 < view.x + view.width
            and view.y <= box.y + box.height / 2 < view.y + view.height
        )

    if not visible():
        A.Component.scroll_to(node, A.ScrollType.ANYWHERE)
        time.sleep(0.2)
    if not same_window() or not visible():
        raise ValueError("Unverified scroll")


def reveal_field(node, same_window):
    from gi.repository import Atspi as A

    if not same_window():
        raise ValueError("Window changed")
    if not node.get_state_set().contains(A.StateType.SHOWING):
        A.Component.scroll_to(node, A.ScrollType.ANYWHERE)
        time.sleep(0.2)
    if not same_window() or not node.get_state_set().contains(A.StateType.SHOWING):
        raise ValueError("Field not visible")


def inspect_editor(pid, title, *, generic=False, label=None):
    doc = document(pid, title, native=generic)
    from gi.repository import Atspi as A

    nodes = matches(doc, [A.Role.ENTRY, A.Role.TEXT, A.Role.DIALOG])
    candidates = []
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
        if generic:
            attrs = node.get_attributes()
            if (
                attrs.get("text-input-type", "text").lower()
                in ("password", "hidden", "file")
                or node.get_role() == A.Role.PASSWORD_TEXT
            ):
                continue
            if (
                state.contains(A.StateType.FOCUSED)
                if label is None
                else name == label.strip().casefold()
                and state.contains(A.StateType.VISIBLE)
            ):
                candidates.append((node, "multi" if multiline else "single"))
            continue
        body = multiline and name in (
            "message body",
            "cuerpo del mensaje",
            "cuerpo del correo",
            "cuerpo del mensaje de correo electrónico",
            "cuerpo del mensaje de correo",
            "message body, press alt+f10 to exit",
            "cuerpo del mensaje, presione alt+f10 para salir",
            "mensaje",
            "body",
        )
        subject = name in ("subject", "asunto")
        composing |= multiline or subject
        if body:
            bodies.append(node)
        if state.contains(A.StateType.FOCUSED):
            focused = (node, "body" if body else "subject" if subject else "other")
    if generic:
        if len(candidates) != 1:
            raise ValueError("No unique editable target")
        return False, candidates[0], []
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


BLOCKS = ("div", "p", "ol", "ul", "li")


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
        if child.get_attributes().get("tag") in BLOCKS:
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


class NotStarted(ValueError):
    """No text key was sent. A corrected request can safely be evaluated."""


def locate(node, start, end, depth=0):
    """Map a flat range back to one accessible text run; never select generated markers."""
    from gi.repository import Atspi as A

    if depth > 12 or start < 0 or end <= start:
        raise ValueError("Invalid range")
    raw = A.Text.get_text(node, 0, -1)
    if node.get_attributes().get("tag") == "::marker":
        raise ValueError("Generated text")
    nested = "\ufffc" in raw
    if not nested and node.get_attributes().get("tag") != "li":
        if end > len(raw):
            raise ValueError("Range outside text")
        return node, start, end
    offset = 0
    for i, child in enumerate(children(node)):
        if nested and i and child.get_attributes().get("tag") in BLOCKS:
            offset += 1
        value = content(child, depth + 1)
        if nested and value == "\n" and child.get_attributes().get("tag") in BLOCKS:
            value = ""
        if start >= offset and end <= offset + len(value):
            return locate(child, start - offset, end - offset, depth + 1)
        offset += len(value)
    raise ValueError("Match spans different elements")


def selection_is(node, start, end):
    from gi.repository import Atspi as A

    if A.Text.get_n_selections(node) != 1:
        return False
    sel = A.Text.get_selection(node, 0)
    return (sel.start_offset, sel.end_offset) == (start, end)


def apply_ranges(node, kind, edit, check, on_input):
    from gi.repository import Atspi as A

    check()
    expected = content(node)
    changes = []
    for start, end in textops.ranges(expected, edit):
        part, a, b = locate(node, start, end)
        value = content(part)
        if value[a:b] != edit.find:
            raise ValueError("Inconsistent range")
        text = edit.text
        original = a
        if edit.op == "replace":
            a, b, text = textops.change(value, a, b, text)
            layout(keyboard_text(text, kind))
        left = start - (original - a)
        if changes and left < changes[-1][1]:
            raise ValueError("Overlapping changes")
        changes.append((left, left + b - a, text))
    for left, right, text in reversed(changes):
        check()
        if content(node) != expected:
            raise ValueError("Editor changed")
        part, a, b = locate(node, left, right)
        if content(part)[a:b] != expected[left:right]:
            raise ValueError("Range changed")
        if A.Text.get_n_selections(part):
            A.Text.set_selection(part, 0, a, b)
        else:
            A.Text.add_selection(part, a, b)
        time.sleep(0.055)

        def selected():
            check()
            if content(node) != expected or not selection_is(part, a, b):
                raise ValueError("Selection changed")

        selected()
        if edit.op == "select":
            return
        write_checked(
            node, kind, text, expected, (left, right), check, selected, on_input
        )
        expected = expected[:left] + text + expected[right:]


def insert(node, kind, text, same_window, replace_body=False, edit=None):
    started = False

    def on_input():
        nonlocal started
        started = True

    def check():
        if not same_window() or not focused(node):
            raise ValueError("Focus changed")

    try:
        if kind not in ("body", "subject", "single", "multi") or (
            "\n" in text and kind in ("single", "subject")
        ):
            raise ValueError("Unsupported field")
        if edit and edit.op in ("select", "replace"):
            return apply_ranges(node, kind, edit, check, on_input)
        return insert_text(node, kind, text, check, replace_body, on_input)
    except Exception as exc:
        if not started:
            raise NotStarted("Editor not ready") from exc
        raise


def keyboard_text(text, kind):
    # A nonbreaking separator renders as a space without typing the
    # auto-list shortcut. AT-SPI normalizes it back to a space for comparison.
    return (
        re.sub(r"(?m)^( *[0-9]{1,3}[.)]) ", lambda m: m[1] + "\xa0", text)
        if kind == "body"
        else text
    )


def insert_text(node, kind, text, check, replace_body, on_input):
    from gi.repository import Atspi as A

    literal = keyboard_text(text, kind)
    layout(literal)
    check()
    before = content(node)
    selection = None
    if replace_body and before:
        if not text.strip():
            raise ValueError("Body replacement requires nonempty text")
        check()
        size = A.Text.get_character_count(node)
        if not size:
            raise ValueError("Empty editor")
        if A.Text.get_n_selections(node):
            A.Text.set_selection(node, 0, 0, size)
        else:
            A.Text.add_selection(node, 0, size)
        time.sleep(0.06)
        check()
        if A.Text.get_n_selections(node) != 1 or content(node) != before:
            raise ValueError("Unverified selection")
    if A.Text.get_n_selections(node) > 1:
        raise ValueError("Multiple selections")
    if A.Text.get_n_selections(node):
        selected = A.Text.get_selection(node, 0)
        selected_range = selection = selected.start_offset, selected.end_offset
        if A.Text.get_text(node, 0, -1).replace("\xa0", " ") != before:
            if selection == (0, A.Text.get_character_count(node)):
                selection = (0, len(before))
            else:
                raise ValueError("Ambiguous selection")
    if replace_body and before and selection != (0, len(before)):
        raise ValueError("Incomplete selection")

    def selected():
        check()
        if content(node) != before:
            raise ValueError("Editor changed before input")
        if selection:
            if not selection_is(node, selected_range[0], selected_range[1]):
                raise ValueError("Selection changed")
        elif A.Text.get_n_selections(node):
            raise ValueError("Selection changed")

    write_checked(node, kind, text, before, selection, check, selected, on_input)


def write_checked(node, kind, text, before, selection, check, selected, on_input):
    literal = keyboard_text(text, kind)

    def progress(length):
        deadline = time.monotonic() + 0.4
        while True:
            check()
            if verified(before, content(node), text[:length], selection):
                return
            if time.monotonic() >= deadline:
                raise ValueError("Unexpected editor transformation")
            time.sleep(0.025)

    first = True

    def check_input():
        nonlocal first
        if first:
            first = False
            selected()
        else:
            check()

    write(literal, check_input, progress, on_input)
    deadline = time.monotonic() + 0.55
    while True:
        check()
        if verified(before, content(node), text, selection):
            return
        if time.monotonic() >= deadline:
            raise ValueError("Readback mismatch")
        time.sleep(0.035)
