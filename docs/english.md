# Omarchy Skydive · Quick start

Unofficial voice control for Omarchy with Hyprland Lua, Linux x86_64 and user systemd. Requires a ChatGPT account with Skydive access. The [Freefall client](https://github.com/colonelpanic8/freefall) uses an undocumented protocol. Compatibility may change.

**During a live session, your microphone and focused display stream to OpenAI. The agent can act in signed-in apps.** Close private windows and supervise every action. Muting the mic does not stop screen sharing. Explicit confirmation prompts detected by this minimal interface are denied. This cannot guarantee that every sensitive action will ask first.

```bash
omarchy pkg add git curl python python-gobject python-cairo gtk4 gtk4-layer-shell grim wtype libpulse wireplumber libnotify procps-ng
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
