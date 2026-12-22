"""A non-interactive Wayland status surface. Never persist session output."""

import math
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

import cairo
import gi
from replies import Replies, voice_denial
from voice import Speaker

# A tiny 2D meter shouldn't hold a GPU context throughout silent standby.
# Scope the renderer to this window, never the agent or an application it launches.
renderer_env = {k: os.environ.get(k) for k in ("GDK_DISABLE", "GSK_RENDERER")}
os.environ.update(GSK_RENDERER="cairo", GDK_DISABLE="gl,vulkan")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GLibUnix", "2.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, GLibUnix, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

os.environ.pop("LD_PRELOAD", None)
Gtk.init()
if not Layer.is_supported():
    sys.exit("Se necesita Wayland con layer-shell.")

loop = GLib.MainLoop()
win = Gtk.Window()
Layer.init_for_window(win)
Layer.set_namespace(win, "skydive-voice")
Layer.set_layer(win, Layer.Layer.OVERLAY)
Layer.set_anchor(win, Layer.Edge.BOTTOM, True)
Layer.set_margin(win, Layer.Edge.BOTTOM, 24)
Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
css = Gtk.CssProvider()
css.load_from_data(
    b"window {background: transparent; box-shadow: none;} label.caption {background: rgba(14,18,26,.94);color: #f8fafc;border-radius: 14px; padding: 9px 16px; font-size: 16px; font-weight: 500;}"
)
Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
area = Gtk.DrawingArea()
area.set_size_request(68, 36)
area.set_halign(Gtk.Align.CENTER)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
subtitle = Gtk.Label()
subtitle.add_css_class("caption")
subtitle.set_wrap(True)
subtitle.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
subtitle.set_max_width_chars(52)
subtitle.set_justify(Gtk.Justification.CENTER)
subtitle.set_visible(False)
box.append(subtitle)
box.append(area)
win.set_child(box)
caption_timer = None


def hide_caption():
    global caption_timer
    if caption_timer:
        GLib.source_remove(caption_timer)
        caption_timer = None
    subtitle.set_visible(False)
    subtitle.set_text("")
    return False


def caption(text):
    global caption_timer
    if os.getenv("SKYDIVE_DEMO") or not os.getenv("SKYDIVE_CAPTIONS"):
        return False
    if caption_timer:
        GLib.source_remove(caption_timer)
        caption_timer = None
    if text and connected:
        subtitle.set_text(text)
        subtitle.set_visible(True)
        caption_timer = GLib.timeout_add_seconds(70, hide_caption)
    elif subtitle.get_visible():
        caption_timer = GLib.timeout_add(900, hide_caption)
    return False


win.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))
connected = False
local = False
last_clear = None
level = 0.0
child = None
project = False
voice_error = False
voice_active = False
voice_started = 0.0
typing_error = False
mail_warned = False
preview = sys.argv[1:] == ["--preview"]


def draw(_, cr, w, h):
    cr.translate(w / 2, h / 2)
    radius = 14
    spread = level * 15
    cr.arc(spread, 0, radius, -math.pi / 2, math.pi / 2)
    cr.arc(-spread, 0, radius, math.pi / 2, math.pi * 1.5)
    cr.close_path()
    cr.set_source_rgba(0.045, 0.06, 0.10, 0.96)
    cr.fill_preserve()
    if typing_error:
        cr.set_source_rgb(1, 0.36, 0.23)
    elif project:
        cr.set_source_rgb(0.89, 0.65, 1)
    else:
        cr.set_source_rgba(1, 1, 1, 0.35)
    cr.set_line_width(2 if project or typing_error else 1)
    cr.stroke()
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(2.5)
    if voice_active:
        cr.set_source_rgb(1, 0.76, 0.26)
        cr.arc(spread + 11, -10, 3, 0, math.tau)
        cr.fill()
    if local:
        cr.set_source_rgb(0.54, 0.72, 1)
        cr.arc(0, 0, 4, 0, math.tau)
        cr.fill()
        return
    if not connected:
        cr.set_source_rgb(1, 0.73, 0.28)
        angle = time.monotonic() * 5
        cr.arc(0, 0, 6, angle, angle + 4)
        cr.stroke()
        return
    for i in range(-2, 3):
        cr.set_source_rgb(0.44 + 0.11 * i, 0.94, 0.85 + 0.06 * i)
        x = i * (3.5 + level * 1.8)
        height = (1, 3, 5)[2 - abs(i)] + level * (
            3 + 2 * math.sin(15 * time.monotonic() + i * 2)
        )
        cr.move_to(x, -height)
        cr.line_to(x, height)
        cr.stroke()


def tick():
    global level, connected, voice_error, typing_error, mail_warned
    if speaker.proc and speaker.proc.poll() is not None and not voice_error:
        voice_error = True
        silence()
        hide_caption()
        notice("La voz local se detuvo. La sesión sigue disponible.")
    if not typing_error and os.path.exists(tmp + "/draft-error"):
        typing_error = True
        area.queue_draw()
        notice(
            "Edición pausada. Revisa el campo y el texto antes de reiniciar Skydive."
        )
    if not mail_warned and os.path.exists(tmp + "/draft-blocked"):
        mail_warned = True
        if not typing_error:
            notice(
                "Acción bloqueada. Mantén el campo enfocado. Envío y cierre manuales."
            )
    pending = os.path.join(tmp, "typing-active")
    try:
        stalled = time.time() - os.stat(pending).st_mtime > 3
    except FileNotFoundError:
        stalled = False
    if not typing_error and (stalled or os.path.exists(tmp + "/typing-error")):
        typing_error = True
        area.queue_draw()
        notice(
            "Escritura incompleta. Revisa Blender y reinicia Skydive antes de continuar."
        )
    peak = 0
    try:
        for _ in range(32):
            data = meter.recv(1)
            if data:
                peak = max(peak, data[0])
    except BlockingIOError:
        pass
    if preview:
        elapsed = time.monotonic() - started
        connected = elapsed > 0.5
        peak = 220 if 1 < elapsed < 2 else 0
        if elapsed > 3:
            loop.quit()
            return False
    new = max(min(1, max(0, peak - 12) / 120), level * 0.80)
    if local or new < 0.01:
        new = 0
    if new or level or (not connected and not local):
        area.queue_draw()
    level = new
    return True


def send(command):
    if child and child.poll() is None:
        try:
            child.stdin.write(command + "\n")
            child.stdin.flush()
        except BrokenPipeError:
            loop.quit()


def clear():
    global last_clear
    last_clear = None
    send("/clear")
    return False


def notice(text):
    subprocess.Popen(["notify-send", "-t", "3500", "-a", "Skydive", text])


def event(kind):
    global connected, last_clear, local, project
    if kind == "voice_on":
        enable_voice()
        return
    if kind == "voice_off":
        silence()
        return
    if kind == "stop_voice":
        if voice_active:
            interrupt()
        return
    if kind in ("project_on", "project_off"):
        project = kind == "project_on"
        area.queue_draw()
        return
    if kind in ("local", "connecting", "live"):
        if connected and kind == "live":
            return
        local = kind == "local"
        connected = kind == "live"
        if local:
            hide_caption()
            silence()
        if last_clear:
            GLib.source_remove(last_clear)
            last_clear = None
        area.queue_draw()
        return
    if kind == "failed":
        notice("No se pudo conectar. Se mantiene la escucha local.")
        return
    if kind == "ink":
        if last_clear:
            GLib.source_remove(last_clear)
        last_clear = GLib.timeout_add_seconds(12, clear)
    elif kind == "deny":
        send("/deny")
        notice("Acción pendiente rechazada. Complétala tú si corresponde.")
    elif kind == "end":
        if not connected:
            notice("No se pudo conectar. Revisa skydive doctor o skydive login.")
        loop.quit()


def enable_voice():
    global voice_active, voice_error, voice_started
    if not connected or voice_active:
        return True
    voice_error = False
    speaker.start()
    voice_active = bool(speaker.proc and speaker.proc.poll() is None)
    area.queue_draw()
    if voice_active:
        voice_started = time.monotonic()
        if voice_denial(subtitle.get_text()):
            hide_caption()
        speaker.send("Voz activada.")
    else:
        notice("Voz no disponible. Revisa la instalación local de voz.")
    return True


def silence():
    global voice_active
    voice_active = False
    if speaker.proc:
        speaker.send(None)
        speaker.close()
    hide_caption()
    area.queue_draw()
    return True


def speak(text):
    if connected:
        if voice_active and speaker.proc and speaker.proc.poll() is None:
            if time.monotonic() - voice_started < 8 and voice_denial(text):
                return False
            speaker.send(text)
        elif os.getenv("SKYDIVE_CAPTIONS"):
            caption(text)
            GLib.timeout_add_seconds(8, expire_text, text)
    return False


def expire_text(text):
    if subtitle.get_text() == text:
        hide_caption()
    return False


def watch():
    replies = Replies()
    for line in child.stdout:
        if text := replies.feed(line):
            GLib.idle_add(speak, text)
        if line.startswith("GATE "):
            GLib.idle_add(event, line.strip()[5:])
        elif "[RTC] connected" in line or "session.created:" in line:
            GLib.idle_add(event, "live")
        elif line.startswith("[CONFIRM] Type /allow"):
            GLib.idle_add(event, "deny")
        elif "computer.ink" in line or line.startswith(("[SKYDIVE TEXT]", "[ACTION]")):
            GLib.idle_add(event, "ink")
    GLib.idle_add(event, "end")


def interrupt():
    hide_caption()
    speaker.send(None)
    if last_clear:
        GLib.source_remove(last_clear)
    clear()
    return True


area.set_draw_func(draw)
with tempfile.TemporaryDirectory(dir=os.environ["XDG_RUNTIME_DIR"]) as tmp:
    speaker = Speaker(tmp, lambda text: GLib.idle_add(caption, text))
    meter = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    meter.bind(tmp + "/level")
    meter.setblocking(False)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, interrupt)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, silence)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGHUP, enable_voice)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, loop.quit)
    win.present()
    for key, value in renderer_env.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    started = time.monotonic()
    if not preview:
        child = subprocess.Popen(
            sys.argv[1:],
            env=dict(os.environ, SKYDIVE_LEVEL=tmp + "/level"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        threading.Thread(target=watch, daemon=True).start()
    GLib.timeout_add(40, tick)
    try:
        loop.run()
    finally:
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        speaker.close()
        meter.close()
        win.destroy()
