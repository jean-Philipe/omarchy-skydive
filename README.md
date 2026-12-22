# Omarchy Skydive

**Habla con tu escritorio. Recibe la respuesta por escrito.** Pulsa **Super + Alt + V**, espera la onda verde y pide «abre Wikipedia y busca el sistema solar». Puedes ver al agente mover el puntero, escribir y cambiar de ventana. **Super + Alt + Esc** detiene la sesión completa.

[Ver demo de voz · MP4, 30 s](docs/demo.mp4) · [Compatibilidad y preguntas frecuentes](docs/guia-beta.md) · [Notas de la beta](docs/v0.2.0-beta.1.md)

La demo visualiza órdenes de voz sintéticas en una prueba local editada. Las [capturas del escritorio](docs/validacion.md) corresponden a un ensayo anterior con el servicio real.

[English instructions](docs/english.md) · [Pruebas y límites](docs/validacion.md) · [Seguridad](SECURITY.md) · [Contribuir](CONTRIBUTING.md)

**Integración comunitaria experimental para Linux x86_64.** Necesitas acceso a Skydive en tu cuenta de ChatGPT. El cliente usa un protocolo no documentado. Este proyecto es independiente de OpenAI, Omarchy y Freefall.

> [!WARNING]
> Durante la sesión se transmiten el monitor seleccionado y el audio del micrófono a OpenAI. El agente puede hacer clic y escribir en aplicaciones con sesiones iniciadas. Cierra ventanas privadas, supervisa las acciones y usa **Super + Alt + Esc** para detenerlo. El micrófono silenciado no detiene la pantalla.

## Elige cómo usarlo

| Si quieres… | Prepara una vez | Durante la sesión |
|---|---|---|
| Trabajar en silencio | Instalación básica | Cada conexión empieza con respuestas en texto |
| Volver a la escucha local tras una pausa | `./setup-voice` y `skydive auto` | En azul, pulsa el atajo para reconectar. En verde, el atajo detiene el servicio |
| Exigir una frase en espera | `./setup-voice` y `skydive phrase` | Di «Hey Sky», «Hola Sky» u «oye asistente» y espera el verde |
| Oír respuestas cuando las pidas | Instala [reconocimiento y síntesis](docs/voz-local.md#respuestas-habladas) | En azul o verde di «Hey Sky, ¿puedes hablar?». En verde también sirve «háblame en voz alta». «Detente» corta la lectura. «Solo texto» apaga la voz |
| Retomar una tarea | Instala `./setup-voice` | Di «modo proyecto», concreta el objetivo y más adelante di «continúa». «Olvida la tarea» borra el resumen |

El modo de respuesta y el micrófono son independientes. **En la oficina**, deja la salida en texto. Con síntesis instalada, `skydive voice-off` vuelve al texto sin hablar. Si necesitas garantizar silencio ante conversaciones cercanas, mantén silenciada la salida de audio del equipo.

**[Blender en directo](docs/blender.md)**. El adaptador mejora los atajos con modificadores y ofrece memoria temporal en modo de voz local. Skydive consiguió modelar un puente desde la interfaz de Blender en un ensayo aislado. El resultado sigue siendo una maqueta. Para una sesión sin anotaciones usa `skydive demo`.

## Instalación

Probado en Omarchy 4.5 con Hyprland 0.56 y configuración Lua. Se necesitan una sesión gráfica activa, systemd de usuario, PipeWire con compatibilidad PulseAudio y el lanzador de Omarchy. Instala los paquetes que te falten desde Omarchy. Si descargaste el archivo de la beta, extráelo y ejecuta los dos comandos de `manage` dentro de esa carpeta. El comando `git clone` obtiene la rama predeterminada y puede corresponder a otra versión.

```bash
omarchy pkg add \
  git curl python python-gobject python-cairo \
  gtk4 gtk4-layer-shell at-spi2-core grim wtype \
  libpulse wireplumber libnotify procps-ng
git clone https://github.com/jean-Philipe/omarchy-skydive.git
cd omarchy-skydive
./manage check
./manage install
```

Ejecuta el instalador con tu usuario. Revisa los archivos antes de instalar. Descarga [Freefall v0.13.3](https://github.com/colonelpanic8/freefall/releases/tag/v0.13.3), verifica el SHA-256, añade un bloque a `~/.config/hypr/bindings.lua` y registra un servicio y una entrada de escritorio. Se detiene si detecta archivos o atajos en conflicto. No activa el micrófono al instalar ni al iniciar sesión.

### Primera conexión

1. Ejecuta `~/.local/bin/skydive doctor`. El diagnóstico consulta tu cuenta sin compartir la pantalla. Si no tienes una sesión compatible de Codex, ejecuta `~/.local/bin/skydive login` y vuelve a comprobar el acceso.
2. Prueba `~/.local/bin/skydive test`. Skydive debe pulsar dos botones en una pantalla sintética sin micrófono. La prueba consume cuota.
3. Abre una ventana de prueba y pulsa **Super + Alt + V**. Cuando el indicador ámbar cambie a una onda verde, habla. Por ejemplo, «abre Wikipedia y busca el sistema solar». Deja que termine antes de tocar el ratón.
4. Al terminar, pulsa **Super + Alt + Esc**. Comprueba que desaparezca el indicador.

| Control | Efecto |
|---|---|
| Super + Alt + V o «Skydive Live» en Apps | Inicia o cierra la sesión |
| Super + Alt + C | Corta la voz y limpia las anotaciones sin desconectar |
| Super + Alt + Esc | Detiene Skydive y borra el resumen temporal |
| `skydive status` | Muestra el estado del servicio |
| `skydive stop` | Detiene la sesión desde terminal |

Los comandos cortos requieren `~/.local/bin` en el PATH. En el modo original la escucha es continua durante la sesión activa, sin palabra de activación. El límite local es de 24 horas y el servidor puede cortar antes. Si se pierde la conexión, revisa el indicador antes de volver a iniciar. El indicador se anima con el volumen, incluso con ruido ambiental.

## Editar y navegar con la voz

En `main` puedes pedir cambios precisos en campos accesibles de distintas aplicaciones. Para practicar, abre la [página de ejemplo](docs/practica.html) desde tu copia del repositorio en Chromium o Edge.

```bash
xdg-open docs/practica.html
```

1. Pulsa **Super + Alt + V** y espera la onda verde.
2. Pide «En Notas cambia dos por cuatro».
3. Pide «En Itinerario cambia Lago por Río cristalino y conserva la lista».
4. Pide «Muéstrame el título Resumen». Comprueba que siguen los cuatro destinos.

El cliente puede localizar campos por su etiqueta, seleccionar una frase, cambiar una o varias coincidencias e insertar párrafos. Si el texto se repite, indica qué fragmento lo distingue o pide cambiar todas las apariciones. [Cómo funciona y qué se ha probado](docs/edicion.md).

### Gmail y Outlook web

Coloca el cursor en el cuerpo del borrador. Pide «Cambia solo esta frase» o «Separa el texto seleccionado en tres párrafos». Reemplazar el cuerpo completo puede eliminar formato, firmas o citas. Pídelo expresamente si es lo que quieres.

**Detén Skydive con Super + Alt + Esc antes de enviar, programar, descartar, cerrar o cambiar de borrador.** Haz esas acciones personalmente. Si se pausa la edición, revisa el texto antes de reintentar. [Protecciones y límites](SECURITY.md#edición-de-correo).

## Prueba «continúa» sin abrir tu correo

Con Vosk instalado, abre una lista de tres conversaciones ficticias en una ventana de prueba. Pide «revisa los tres correos de hoy y dime si me queda alguno por responder». El borde violeta indica que hay un resumen local. Si la revisión se detiene, di «continúa». Comprueba que vuelva a la lista y que indique qué hilos pudo verificar. El resumen puede conservar el propósito de la revisión y una señal de avance. La cobertura depende de lo que el agente vea y haga. [Consulta los límites de la memoria](docs/voz-local.md#retomar-una-tarea).

## Qué hace la adaptación

- **Freefall** gestiona la autenticación, WebRTC, la captura con Grim, las anotaciones y el control de teclado y puntero. El contexto en español describe los atajos de Omarchy. Un adaptador privado traduce la solicitud de abrir aplicaciones al panel Apps.
- **GTK4 y layer-shell** muestran una onda de voz sin tomar el foco. Un adaptador de `pacat` filtra el eco durante la reproducción por altavoces y entrega al indicador solo un byte de volumen por bloque. Si existe `~/.local/bin/gpu-nvidia`, el lanzador lo utiliza.
- **systemd de usuario** gestiona el grupo de procesos. La interfaz mínima solicita borrar los dibujos a los 12 segundos y rechaza las solicitudes explícitas de aprobación que reconoce. Para completar una acción sensible, detén la sesión y hazla personalmente.

![Prueba aislada de búsqueda y escritura en otra ventana](docs/prueba.png)

La imagen muestra una prueba con voz sintética, una página local en WebKit y otra aplicación GTK. Consulta [el procedimiento y el resultado después de la limpieza](docs/validacion.md).

## Desinstalar y actualizar

```bash
./manage uninstall
```

Se conserva el resto de los atajos y la configuración de las cuentas. Si se modificó un archivo gestionado, el instalador se detiene para evitar perder cambios. Para actualizar esta integración de Freefall 0.13.3, detén el servicio, revisa los cambios y ejecuta desde el repositorio.

```bash
git pull --ff-only
./manage update
```

El actualizador comprueba los archivos gestionados y conserva los binarios, los atajos, las cuentas y el modo de escucha. No descarga dependencias ni reinicia la sesión.

La instalación usa `~/.local/share/omarchy-skydive`, `~/.local/bin/skydive`, `~/.local/share/applications/skydive.desktop` y `~/.config/systemd/user/skydive-live.service`. También acepta `./manage install --archive /ruta/al/archivo.tar.gz` con la misma verificación de integridad.

## Créditos

Adaptación bajo [MIT](LICENSE). El motor de escritorio es [Freefall de Ivan Malison](https://github.com/colonelpanic8/freefall), distribuido por su autor bajo [MIT](docs/Freefall-LICENSE). Este repositorio descarga la distribución original al instalar. El acceso a Skydive depende del servicio y de la cuenta de cada persona.
