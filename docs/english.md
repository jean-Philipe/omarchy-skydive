# Omarchy Skydive · Quick start

Unofficial voice control for Omarchy with Hyprland Lua, Linux x86_64 and user systemd. Requires a ChatGPT account with Skydive access. The [Freefall client](https://github.com/colonelpanic8/freefall) uses an undocumented protocol. Compatibility may change.

**During a live session, your microphone and focused display stream to OpenAI. The agent can act in signed-in apps.** Close private windows and supervise every action. Muting the mic does not stop screen sharing. Explicit confirmation prompts detected by this minimal interface are denied. This cannot guarantee that every sensitive action will ask first.

```bash
omarchy pkg add \
  git curl python python-gobject python-cairo \
  gtk4 gtk4-layer-shell at-spi2-core grim wtype \
  libpulse wireplumber libnotify procps-ng
git clone https://github.com/jean-Philipe/omarchy-skydive.git
cd omarchy-skydive
./manage check
./manage install
~/.local/bin/skydive doctor
```

Review the source first. Run as your regular user inside Omarchy. The installer verifies the pinned Freefall release, adds user files and registers three shortcuts. Use `skydive login` if your Codex sign-in is unavailable. Run `skydive test` to check a synthetic two-button task without sharing your desktop or microphone. It consumes account usage.

- **Super + Alt + V** starts or stops a live session. Wait for the amber indicator to turn green. Listening continues until stopped, disconnected or the 24-hour local limit is reached. The default instructions request Spanish replies.
- **Super + Alt + C** clears drawings. The indicator also requests cleanup after 12 seconds.
- **Super + Alt + Esc** stops the service. Use `systemctl --user stop skydive-live` as a fallback.

Run `./manage uninstall` from the checkout to remove managed files and shortcuts. This keeps account data. Issues and pull requests from forks are welcome. Do not post credentials, logs or private screenshots.

For an existing managed 0.13.3 client, stop the service and run `./manage update` after reviewing the changes. See [Blender tests and limitations](blender.md). The live test produced a stylized 3D model. Voice task notes are kept in memory in local listening modes and shared on reconnect. Blender Python runs with your account permissions. Supervise it closely.

## Optional Spanish voice controls

Every connection starts with text output. Stop the client before setup. Run `./setup-voice` for Spanish recognition and task notes, then `skydive auto` to reconnect on demand after idle time. Use `skydive phrase` for standby on startup. In blue standby, the microphone still listens locally. In green, the focused display and microphone are shared.

For spoken answers, install `./setup-tts --cuda` on compatible NVIDIA systems or `./setup-tts` for CPU. Say “háblame por voz” while connected or run `skydive voice-on`. Say “detente” to interrupt this answer or “solo texto” to unload the voice. Use `skydive voice-off` for immediate text mode. These controls do not stop desktop actions.

With recognition installed, “continúa” can recall a short task summary, including some automatically detected review requests. Summaries can be sent to the agent on reconnection and expire after 30 minutes of inactivity. Say “olvida la tarea” to clear the summary or stop the service.

## Beta 0.2.0

The [30-second video](demo.mp4) is an edited visualization of local recognition using synthetic Spanish voices. It does not show live account access. The first beta was checked with a temporary user profile and simulated desktop services. A second physical machine and real-room microphone testing are still pending.

The installer expects a regular file at `~/.config/hypr/bindings.lua`, a home path without spaces and three available shortcuts. Optional speech playback needs `uv`. CPU synthesis is available without NVIDIA hardware. The CUDA option targets CUDA 12 and cuDNN 9. If voice interruption fails, use **Super + Alt + C** to cancel playback or **Super + Alt + Esc** to shut down the client.

## Accessible editing on main

Open the local [practice page](practica.html) in Chromium or Edge. Ask Skydive to focus Notas, change “dos” to “cuatro”, then replace “Lago” with “Río cristalino” in Itinerario. Check that all four list items remain. Ask to show the Resumen heading. Live requests still share your screen and microphone.

The adapter supports scrolling to a named element, focusing a field, selecting text, inserting paragraphs, replacing exact matches and rewriting a whole field. Full replacements may lose formatting. Some editors expose insufficient information through AT-SPI. See [technical notes in Spanish](edicion.md).

## Protected editing in Gmail and Outlook web

Use Chromium or Edge with AT-SPI enabled. Open one draft and place the cursor in its body before dictating. When the Wayland adapter recognizes a compose surface, it restricts automated clicks and shortcuts. The first body edit binds the session to that editor. If verification fails, inspect the text before restarting. Stop the client with **Super + Alt + Esc** before switching tasks, closing, discarding, scheduling or sending manually. Detection depends on the window title and accessible editor labels. Other windows or input paths may be unprotected.
