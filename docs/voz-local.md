# Voz local experimental en español

Después de instalar esta versión, ejecuta `./setup-voice` y `skydive auto`. La descarga opcional comprueba SHA-256 de Vosk 0.3.45 y del modelo español pequeño 0.42. Usa la biblioteca de CPU para Linux x86_64. El modelo y el modo elegido quedan en `~/.local/share/skydive-es`, por separado de la instalación principal. Para retirarlos, vuelve a `skydive live`, detén el servicio y elimina esa carpeta si ya no la necesitas.

**En modo auto, Super + Alt + V conecta de inmediato el monitor enfocado y el micrófono a Skydive.** Espera la onda verde antes de hablar. El mismo atajo en verde detiene todo. Tras 60 segundos sin actividad detectada aparece un punto azul fijo. Pulsa el atajo en azul para reanudar o di «oye asistente» y espera la onda verde. Al reconectar se inicia una sesión nueva y puede perderse el contexto anterior.

Los cambios de modo se aplican al próximo inicio con **Super + Alt + V**. **Super + Alt + Esc** detiene todo. El micrófono permanece activo mientras esté abierto el servicio.

| Comando | Al iniciar |
|---|---|
| `skydive auto` | Conecta al iniciar. En espera detecta algunas órdenes directas como «puedes abrir YouTube», «busca…» y «dibuja…». |
| `skydive phrase` | Arranca en espera. Usa «oye asistente» o pulsa el atajo otra vez. Recomendado en espacios compartidos. |
| `skydive live` | Conexión continua original, útil para esperas largas. |
| `skydive time` | Última medición del modo local en esta sesión de Linux. Tiempo del servicio y segundos conectados estimados, sin transcripciones. |

**Punto azul** indica reconocimiento local. Las órdenes exactas para abrir YouTube o Google invocan el navegador predeterminado con URLs fijas. El navegador puede usar tu perfil activo y contactar con la web. Cualquier persona o altavoz cercano podría activar el sistema. El reconocimiento también puede confundir palabras.

**Ámbar** indica inicio o conexión. Al detectar otra petición compatible, el cliente inicia Freefall, entrega el texto reconocido por su entrada estándar y comparte pantalla enfocada y micrófono. Para una orden compleja puedes decir «oye asistente», esperar la **onda verde** y hablar con naturalidad. Durante la conexión se transmite el audio continuamente, incluso en modo con frase.

Tras 60 segundos sin voz reconocida, órdenes de escritorio, tinta o respuestas detectadas, el cliente solicita desconexión y vuelve al punto azul. Espera si hay un arrastre pendiente. Una espera silenciosa prolongada podría superar el umbral. El [modo proyecto](blender.md) y los arrastres pendientes pueden prolongar este margen hasta cinco minutos. Di «oye asistente desconecta» para volver a la espera. Si falla la detección, Super + Alt + Esc apaga todo. El planificador se fuerza apagado y se conservan 10 FPS. No se ha medido ahorro por variar los FPS.

## Pruebas locales del 20 de diciembre de 2026

Con voz eSpeak NG en español a 145 palabras por minuto, PCM mono de 16 kHz y bloques de 40 ms, se detectaron 6 de 8 órdenes y 0 de 10 frases neutrales. Se omitieron «abre Google» y «dibuja una casa». Las 6 detecciones llegaron entre 855 y 1062 ms después del último audio por encima de 300 unidades PCM. Se ajustó el reconocimiento de YouTube usando esta muestra. No representa una evaluación independiente ni una prueba con voz humana.

En la prueba integrada de 22 s se reprodujeron una frase neutral, una petición para abrir YouTube y otra iniciada con «oye asistente». Se interceptó la apertura del navegador y se comprobó la URL. Freefall usó el sandbox real sin micrófono. Conexión en 0,56 s, actividad y retorno automático al modo local. Tiempo conectado estimado de 6,9 s con un umbral de prueba de 5 s. El contador local empieza al detectar la conexión y no equivale a la facturación. No se probó un día completo.

OpenAI indica que [la escucha de fondo consume cuota](https://help.openai.com/en/articles/20001745) y describe el [uso de créditos](https://help.openai.com/en/articles/12642688). El comportamiento exacto del cliente comunitario y el saldo personal no se deducen de estas mediciones.


### Comprobación del inicio directo

En la revisión posterior del modo auto, con audio sintético en silencio y Freefall real en sandbox sin micrófono, hubo dos conexiones de 0,58 y 0,60 segundos desde la solicitud. En la segunda se utilizó el canal local de reactivación del atajo. Con un temporizador de ensayo de 4 segundos el contador registró 8 segundos conectado sobre 18. Una prueba de reloj simulado verificó el umbral normal de 60 segundos y su reinicio ante acciones. El tiempo conectado depende de las conversaciones, acciones y ruido detectados. No mide los créditos reales.

## Respuestas habladas

Esta opción es independiente de la escucha con Vosk. Necesita `uv`, curl y pacat. Con el cliente actualizado y detenido, ejecuta una sola de estas variantes.

- `./setup-tts --cuda` usa ONNX Runtime para CUDA 12 y cuDNN 9. Intenta reutilizar las bibliotecas compatibles de Whisper. Puede recurrir a CPU si CUDA falla.
- `./setup-tts` usa CPU.

El instalador usa un entorno privado Python 3.12, descarga [Kokoro y sus voces](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) y verifica ambas huellas SHA-256. Los archivos del modelo ocupan unos 338 MiB más las dependencias. Si se interrumpe, revisa la carpeta `~/.local/share/skydive-tts` antes de volver a intentarlo. El instalador no sobrescribe una carpeta existente. Para desinstalar la voz detén Skydive y retira esa carpeta por separado.

| Control | Efecto |
|---|---|
| `skydive speakers` | Predeterminado. Mientras suena la respuesta, envía silencio al agente. En auto y phrase sigue escuchando órdenes de parada localmente. |
| `skydive headphones` | Mantiene el micrófono abierto y permite hablar con el agente mientras suena una respuesta. Usa auriculares para evitar que Skydive se escuche a sí mismo. |
| `skydive luna`, `skydive alba` y `skydive dora` | Luna usa la voz española de Kokoro con pronunciación latinoamericana (`es-419`) sin alterar el tono original. Alba conserva la mezcla de estilos estadounidenses. Dora conserva la pronunciación de España. |
| `skydive voice-off` y `skydive voice-on` | Desactivan o activan la síntesis. Reinicia la sesión tras cambiar de configuración. |
| **Super + Alt + C** | Interrumpe la voz, vacía la cola y limpia anotaciones. El control del escritorio sigue activo. |

El modelo se precarga al conectar y se libera tras unos 15 segundos en espera local. La voz seleccionada lee en español las respuestas breves y completas que el cliente identifica en el flujo de Freefall. El audio se genera en memoria. Los filtros omiten mensajes truncados, repeticiones recientes, estados, código y posibles secretos. Pueden descartar respuestas válidas o pasar por alto información privada.

### Otras voces locales

Si ya instalaste Kokoro, puedes añadir [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) con `./setup-supertonic`. Revisa su [licencia](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE) antes de descargarlo. Usa unos 411 MiB adicionales bajo `~/.local/share/skydive-tts/supertonic3`. El instalador verifica los archivos del modelo y reutiliza el entorno privado y el proveedor de ONNX Runtime. La síntesis se ejecuta sin descargar recursos durante la conversación.

Con la sesión detenida, elige `skydive f2` o `skydive f3`. Supertonic usa español general y audio a 44,1 kHz. Si prefieres la pronunciación latinoamericana de Kokoro, vuelve con `skydive luna`. Los cambios de motor se aplican al iniciar la siguiente sesión. Solo se carga un modelo a la vez.

### Cómo interrumpir

En `auto` y `phrase`, di **«para, por favor»** durante la reproducción. También puedes decir «para» y hacer una pausa. Espera a que se calle antes de la siguiente petición si usas altavoces. Vosk intenta reconocer estas órdenes en el propio equipo. Una conversación cercana, el volumen y el eco pueden afectar el reconocimiento. En una prueba con eco, «detente» se transcribió mal. En todos los modos, **Super + Alt + C** silencia la voz y vacía las respuestas pendientes. Usa **Super + Alt + Esc** para detener también el control del escritorio. El modo `live` no carga Vosk y requiere el atajo.

### Lectura y subtítulos

Con la voz habilitada, las etiquetas gráficas nativas se desactivan y el indicador presenta un único subtítulo cuando empieza la reproducción. También se ocultan los dibujos de la capa nativa. Para recuperar las anotaciones originales usa `skydive voice-off` y reinicia la sesión. En `skydive demo` se oculta también el subtítulo.

La cola conserva hasta 64 respuestas pendientes en orden de llegada. Recibir otra respuesta no corta la anterior. Si se llena, descarta la entrada nueva. No hay caducidad por tiempo de espera. Los ruidos por sí solos no cancelan la reproducción. Un fallo del dispositivo puede interrumpirla. Si la salida queda bloqueada durante 700 ms, el cliente abandona esa reproducción. Tras un segundo sin avance se libera la entrada del micrófono.

En un escritorio Wayland aislado se inyectaron cinco mensajes separados por 70 ms. La transcripción de la salida virtual confirmó las cinco frases completas y en orden. También se comprobó con Skydive en modo sandbox y micrófono virtual que respondió al saludo y a dos preguntas en una misma conexión. Las capturas mostraron un solo subtítulo. Estas pruebas no miden la acústica de una habitación real.

En una RTX 1000 Ada, con una respuesta real de Skydive en entorno simulado y salida virtual PipeWire, transcurrieron 175 ms entre recibir «Podemos continuar con los cables» y detectar audio con el modelo precargado. Al conectar con el modelo aún cargando, la misma prueba tardó 2.224 ms. Son mediciones puntuales que excluyen la espera hasta que Skydive responde y la latencia del dispositivo físico. Con voz sintética y sin ruido, Vosk reconoció las nueve frases ensayadas de activación, objetivo, referencia, avance, recuperación y cierre del proyecto.
