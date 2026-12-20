# Omarchy Skydive

Controla el escritorio con la voz desde Hyprland. **Super + Alt + V** abre una sesión de Skydive mediante [Freefall](https://github.com/colonelpanic8/freefall). Un pequeño indicador aparece abajo, reacciona al volumen del micrófono y deja pasar los clics. El mismo atajo cierra la sesión.

[English instructions](docs/english.md) · [Pruebas y límites](docs/validacion.md) · [Seguridad](SECURITY.md) · [Contribuir](CONTRIBUTING.md)

**Integración comunitaria experimental para Linux x86_64.** Necesitas acceso a Skydive en tu cuenta de ChatGPT. El cliente usa un protocolo no documentado. Este proyecto es independiente de OpenAI, Omarchy y Freefall.

> [!WARNING]
> Durante la sesión se transmiten el monitor seleccionado y el audio del micrófono a OpenAI. El agente puede hacer clic y escribir en aplicaciones con sesiones iniciadas. Cierra ventanas privadas, supervisa las acciones y usa **Super + Alt + Esc** para detenerlo. El micrófono silenciado no detiene la pantalla.

**[Modo opcional de escucha local](docs/voz-local.md)**. Con `./setup-voice` y `skydive auto`, el indicador azul señala la espera local. El atajo conecta directamente, vuelve a espera tras 60 segundos de inactividad y en azul reactiva la conexión. En verde el atajo detiene el servicio. **Super + Alt + Esc** lo apaga en cualquier estado.

**[Respuestas habladas en español](docs/voz-local.md#respuestas-habladas)**. Instala Kokoro con `./setup-tts --cuda` para NVIDIA compatible o `./setup-tts` para CPU. Las respuestas se leen por orden, con un solo subtítulo. En modo automático o con frase de activación, di «para, por favor» para interrumpir. Si usas auriculares, activa `skydive headphones`. **Super + Alt + C** corta la voz en curso.

**[Blender en directo](docs/blender.md)**. El adaptador mejora los atajos con modificadores y ofrece memoria temporal en modo de voz local. Skydive consiguió modelar un puente desde la interfaz de Blender en un ensayo aislado. El resultado sigue siendo una maqueta. Para una sesión sin anotaciones usa `skydive demo`.

## Instalación

Probado en Omarchy 4.5 con Hyprland 0.56 y configuración Lua. Se necesitan una sesión gráfica activa, systemd de usuario, PipeWire con compatibilidad PulseAudio y el lanzador de Omarchy. Instala los paquetes que te falten desde Omarchy.

```bash
omarchy pkg add git curl python python-gobject python-cairo gtk4 gtk4-layer-shell grim wtype libpulse wireplumber libnotify procps-ng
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
| Super + Alt + Esc | Detiene el servicio y solicita parar Opensky si está en uso |
| `skydive status` | Muestra el estado del servicio |
| `skydive stop` | Detiene la sesión desde terminal |

Los comandos cortos requieren `~/.local/bin` en el PATH. En el modo original la escucha es continua durante la sesión activa, sin palabra de activación. El límite local es de 24 horas y el servidor puede cortar antes. Si se pierde la conexión, vuelve a iniciar manualmente. El indicador se anima con el volumen, incluso con ruido ambiental.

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
