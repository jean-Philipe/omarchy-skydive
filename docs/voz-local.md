# Voz local experimental en español

Después de instalar esta versión, ejecuta `./setup-voice` y `skydive auto`. La descarga opcional comprueba SHA-256 de Vosk 0.3.45 y del modelo español pequeño 0.42. Usa la biblioteca de CPU para Linux x86_64. El modelo y el modo elegido quedan en `~/.local/share/skydive-es`, por separado de la instalación principal. Para retirarlos, vuelve a `skydive live`, detén el servicio y elimina esa carpeta si ya no la necesitas.

Los cambios se aplican al próximo inicio con **Super + Alt + V**. **Super + Alt + Esc** detiene todo. El micrófono permanece activo mientras esté abierto el servicio.

| Comando | Al iniciar |
|---|---|
| `skydive auto` | Detecta algunas órdenes directas como «puedes abrir YouTube», «busca…» y «dibuja…». |
| `skydive phrase` | Exige «oye asistente» al inicio de la primera petición. Recomendado en espacios compartidos. |
| `skydive live` | Conexión continua original, útil para esperas largas. |
| `skydive time` | Última medición del modo local en esta sesión de Linux. Tiempo del servicio y segundos conectados estimados, sin transcripciones. |

**Punto azul** indica reconocimiento local. Las órdenes exactas para abrir YouTube o Google invocan el navegador predeterminado con URLs fijas. El navegador puede usar tu perfil activo y contactar con la web. Cualquier persona o altavoz cercano podría activar el sistema. El reconocimiento también puede confundir palabras.

**Ámbar** indica inicio o conexión. Al detectar otra petición compatible, el cliente inicia Freefall, entrega el texto reconocido por su entrada estándar y comparte pantalla enfocada y micrófono. Para una orden compleja puedes decir «oye asistente», esperar la **onda verde** y hablar con naturalidad. Durante la conexión se transmite el audio continuamente, incluso en modo con frase.

Tras 90 segundos sin voz reconocida, órdenes de escritorio, tinta o respuestas detectadas, el cliente solicita desconexión y vuelve al punto azul. Espera si hay un arrastre pendiente. Una espera silenciosa prolongada podría superar el umbral. Un evento de liberación perdido podría alargar la conexión. Para cerrar de inmediato usa el atajo de parada. El planificador se fuerza apagado y se conservan 10 FPS. No se ha medido ahorro por variar los FPS.

## Pruebas locales del 20 de diciembre de 2026

Con voz eSpeak NG en español a 145 palabras por minuto, PCM mono de 16 kHz y bloques de 40 ms, se detectaron 6 de 8 órdenes y 0 de 10 frases neutrales. Se omitieron «abre Google» y «dibuja una casa». Las 6 detecciones llegaron entre 855 y 1062 ms después del último audio por encima de 300 unidades PCM. Se ajustó el reconocimiento de YouTube usando esta muestra. No representa una evaluación independiente ni una prueba con voz humana.

En la prueba integrada de 22 s se reprodujeron una frase neutral, una petición para abrir YouTube y otra iniciada con «oye asistente». Se interceptó la apertura del navegador y se comprobó la URL. Freefall usó el sandbox real sin micrófono. Conexión en 0,56 s, actividad y retorno automático al modo local. Tiempo conectado estimado de 6,9 s con un umbral de prueba de 5 s. El contador local empieza al detectar la conexión y no equivale a la facturación. No se probó un día completo.

OpenAI indica que [la escucha de fondo consume cuota](https://help.openai.com/en/articles/20001745) y describe el [uso de créditos](https://help.openai.com/en/articles/12642688). El comportamiento exacto del cliente comunitario y el saldo personal no se deducen de estas mediciones.
