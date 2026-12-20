# Qué se comprobó en la versión 0.1.0

Pruebas del 20 de diciembre de 2026 en Omarchy 4.5, Hyprland 0.56, Linux x86_64 y Freefall 0.13.3. Los tiempos corresponden a ejecuciones individuales e incluyen la latencia de red. No son una comparación de rendimiento con una aplicación oficial.

## Voz y control de dos aplicaciones

Se abrió un servidor X11 virtual Xvfb de 1280 × 720 con dos procesos independientes. El primero mostraba un formulario HTML local en WebKitGTK. El segundo era una ventana GTK con una entrada de texto. El cliente utilizó el servicio real, un micrófono simulado con PCM mono de 48 kHz y la ruta de control X11 de Freefall. Xvfb se ejecutó sin GLX. El contenido y el audio fueron sintéticos.

La instrucción fue «Busca la palabra planeta en el catálogo. Después escribe sol en la ventana de notas de la derecha. Al final dibuja un círculo alrededor de la nota».

| Tiempo desde el inicio del cliente | Resultado observado |
|---|---|
| 0,70 s | Sesión creada |
| 3,73 a 4,43 s | Selección, escritura y búsqueda de «planeta» |
| 6,88 a 7,20 s | Cambio de ventana y escritura de «sol» |
| 12,16 s | Círculo alrededor de la nota |

Cada aplicación confirmó sus cambios de texto y el formulario confirmó la búsqueda. Se comprobó visualmente el resultado. En un ensayo anterior el modelo volvió a dibujar tras el borrado. Se ajustaron las instrucciones y se repitió con una fuente de audio que entrega silencio al terminar la frase.

| Con la anotación | Tras la limpieza automática |
|---|---|
| ![Círculo sobre sol](prueba.png) | ![La nota permanece y el círculo desaparece](limpia.png) |

## Integración de escritorio

- En Hyprland se probaron el registro de los atajos, la superficie de 68 × 36 sin foco, el servicio, la orden de limpieza y el apagado. Al detenerlo desapareció la superficie. Se verificaron por separado el acceso al monitor y la disponibilidad de los dispositivos virtuales de Freefall.
- Se instaló desde un archivo verificado, se desinstaló y se reinstaló descargando la versión fijada. Hyprland no informó errores. Las pruebas unitarias comprueban conflictos, conservación de cambios, reversión, rechazo de archivos corruptos y equivalencia del audio.
- El último `skydive test` completó dos clics en 1,20 s con pantalla simulada y sin micrófono. En una prueba anterior de voz ocurrió un clic extra antes del objetivo. La instrucción actual pide esperar a identificar el destino. Esto no elimina el riesgo de errores.

## Límites y reproducción

Para repetir la prueba básica usa `skydive test`. Para evaluar otra tarea utiliza un entorno de prueba sin datos personales, prepara dos ventanas como las descritas y comprueba por separado el texto escrito, el cambio de foco y la desaparición de las anotaciones. No uses una cuenta con permisos de producción en pruebas.

No se ha establecido paridad con la velocidad, todas las funciones ni las protecciones de los clientes oficiales. La prueba completa de dos aplicaciones usó X11 virtual. Queda por validar esa misma secuencia de extremo a extremo con micrófono físico y ventanas Wayland nativas. No se probaron sesiones de 24 horas, todos los navegadores, pantallas múltiples ni acciones con consecuencias externas.

## Texto por defecto, interrupción y continuidad

En un escritorio Wayland aislado con Sway, PipeWire virtual, Vosk y Supertonic F2 se usó un emisor de etiquetas simulado en lugar de la cuenta remota. El indicador, el reconocedor, la síntesis y la salida de audio eran reales. La prueba inyectó voz sintética por el micrófono virtual y devolvió la salida al micrófono con retardo.

1. Al iniciar y recibir la primera etiqueta, la salida permaneció en cero y el sintetizador seguía cerrado.
2. «Háblame por voz» inició el proceso con acceso a la GPU. Se midió audio durante una respuesta larga. «Detente» devolvió la salida a cero y la respuesta siguiente volvió a sonar.
3. «Para de hablar con voz» terminó el proceso. Los controles por señal también permitieron volver a cargarlo y descargarlo. El indicador por sí solo mantuvo cero descriptores de dispositivos gráficos en esta prueba.
4. Se inyectó una orden de revisión de correo, una respuesta ficticia sobre el primer hilo y «continúa». La entrada del agente recibió el objetivo, una señal de avance y los límites de la revisión. No se accedió a una bandeja real ni se evaluó la cobertura de un agente remoto.

En una pasada separada con PCM mono a 16 kHz se detectaron 22 de 24 variantes sintéticas de «detente» entre 680 y 1320 ms desde el inicio de la muestra. No hubo interrupciones en 72 muestras de control. En 12 muestras para desactivar la voz se detectaron 10. Son ejemplos de desarrollo sin validación estadística. La prueba no mide el reconocimiento de una persona real en su habitación. Usa **Super + Alt + C** si una orden de parada falla.
