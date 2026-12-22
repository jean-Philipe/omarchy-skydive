# Primera sesión en Omarchy

[Volver al inicio](../README.md) · [Demostración en MP4](demo.mp4) · [Pruebas](validacion.md)

Si instalaste desde `main`, también puedes [probar la edición por voz](edicion.md) con una página local. Esta mejora es posterior a la beta 1.

El vídeo de 30 segundos usa voces sintéticas y una visualización de las órdenes locales. La lectura de ejemplo se corta en el momento calculado a partir del reconocimiento de «detente» en una pista aislada. Las respuestas y los tiempos de la conversación están editados. La prueba no conecta una cuenta ni abre correo. Para ver el control de dos aplicaciones con el servicio real, consulta las [capturas del ensayo anterior](validacion.md#voz-y-control-de-dos-aplicaciones).

## Compatibilidad

| Componente | Qué necesitas |
|---|---|
| Escritorio | Omarchy con Hyprland, Wayland, lanzador de Omarchy y systemd de usuario. Entorno probado con Omarchy 4.5 e Hyprland 0.56 |
| Arquitectura | Linux x86_64. El binario fijado de Freefall no incluye ARM |
| Configuración | Archivo normal de Hyprland en `~/.config/hypr/bindings.lua`. El instalador rechaza enlaces simbólicos y rutas de usuario con espacios |
| Audio | Micrófono y PipeWire compatible con PulseAudio. Auriculares recomendados para hablar mientras suena la respuesta |
| Gráficos | La instalación básica no exige NVIDIA. Síntesis opcional en CPU o CUDA 12 y cuDNN 9. El instalador de voz necesita `uv` |
| Cuenta | Acceso propio a Skydive. La conexión requiere internet y puede consumir cuota incluso durante los silencios |

## Preguntas frecuentes

**¿Puedo probarlo sin compartir mi escritorio?**

Empieza con `./manage check`. Después de instalar, `skydive test` usa una pantalla sintética sin micrófono. Esta segunda prueba contacta con el servicio y consume cuota. Para comprobaciones sin cuenta usa los [tests locales](../CONTRIBUTING.md).

**¿Qué significa «atajos ocupados»?**

En una instalación nueva deben estar libres Super + Alt + V, C y Esc. El instalador evita sobrescribirlos. En una instalación existente pueden pertenecer al propio cliente. Detén la sesión con `skydive stop` y usa `./manage update` desde el código de la versión elegida.

**¿Por qué veo el punto azul?**

Estás en espera con reconocimiento local. Pulsa Super + Alt + V para conectar y espera la onda verde antes de hablar. En verde se comparte el monitor enfocado y el micrófono. Super + Alt + Esc detiene todo.

**¿Cómo evito que hable en la oficina?**

Cada conexión empieza en texto. La salida hablada necesita una instalación opcional. Si ya activaste la voz, usa `skydive voice-off`. Para garantizar silencio ante otras voces cercanas, silencia la salida del equipo. Silenciar el altavoz mantiene la captura de pantalla y micrófono mientras sigas conectado.

**¿Qué pasa si «detente» falla?**

Pulsa Super + Alt + C para vaciar la cola. Con altavoces espera a que termine la lectura antes de dictar la orden siguiente. Si necesitas detener también las acciones de escritorio usa Super + Alt + Esc.

**¿Cómo compruebo que recuerda el trabajo?**

Con Vosk instalado, abre tres conversaciones ficticias de prueba. Pide «revisa los tres correos de hoy y dime si falta responder». Si el agente indica que lleva dos, pide «continúa». Comprueba que verifique el último hilo y explique qué cubrió. Las cifras declaradas son aproximadas. Para cambiar de tarea di «olvida la tarea».

**¿Qué queda al desinstalar?**

`./manage uninstall` retira los archivos gestionados y su bloque de atajos. Las cuentas y las carpetas opcionales de reconocimiento y síntesis se conservan. Revisa la [guía de voz](voz-local.md) para retirarlas por separado.
