-- Skydive Live · se comparte el monitor enfocado y el micrófono al iniciar
o.bind("SUPER + ALT + V", "Skydive · iniciar o cerrar voz y pantalla", "@HOME@/.local/bin/skydive")
o.bind("SUPER + ALT + ESCAPE", "Detener Skydive", "@HOME@/.local/bin/skydive stop", { locked = true })
o.bind("SUPER + ALT + C", "Limpiar dibujos de Skydive", "@HOME@/.local/bin/skydive clear")
