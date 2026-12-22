# Pruebas y límites

## Edición en main después de la beta 1

El 21 de diciembre de 2026 se ejecutaron 116 pruebas automatizadas con `python -B -m unittest discover -s tests` en un entorno con las dependencias opcionales de voz. Se comprobó también el adaptador instalado en sesiones Wayland aisladas con Sway y datos ficticios. Los navegadores usaron perfiles temporales y accesibilidad habilitada.

| Entorno | Comprobaciones satisfactorias |
| --- | --- |
| Microsoft Edge | 13 en un formulario de prueba y 5 en la página de práctica |
| Chromium | 13 en el formulario y 5 en la página de práctica |
| GTK 3 TextView | 2, sustitución parcial y escritura de párrafos |

Se comprobaron la selección, los acentos, los saltos de párrafo, el texto multilingüe, la conservación de una lista, las coincidencias ambiguas y el rechazo de una contraseña y de un cambio al asunto tras fijar el cuerpo. La [página de práctica](practica.html) permite comprobar el foco, dos sustituciones y el desplazamiento. En las pruebas, la lectura del DOM con depuración local sirvió para contrastar el resultado del adaptador. El cliente distribuido usa AT-SPI.

En Edge se compararon dos maneras de modificar una frase en una lista HTML de cuatro elementos. Al reescribir el cuerpo completo con el adaptador anterior quedaron cero elementos `li` y se registraron 72 eventos `input`. Al reemplazar la frase con el adaptador nuevo quedaron los cuatro elementos y se registraron 14 eventos. La comparación mide estas dos operaciones en esa página. No permite estimar latencia, consumo o fiabilidad general.

Las pruebas enviaron operaciones directamente al adaptador. No se conectó el agente remoto ni se usaron cuentas de correo. El formulario con título de correo simula un editor y no reproduce todas las particularidades de un servicio real. La interpretación de las órdenes de voz y la compatibilidad de cada editor siguen dependiendo del entorno.

## v0.2.0 Beta 1

Se ejecutaron 80 pruebas en el entorno con NumPy. Cubren la instalación, los modos de escucha, la cola de reproducción, los atajos, la memoria y la verificación de texto. Sin NumPy, la comprobación del filtro de eco se omite.

### Prueba de instalación local

Se usó un directorio personal temporal vacío con un archivo de atajos de prueba. Se reutilizaron binarios locales de Freefall 0.13.3 tras comprobar sus huellas contra el registro de instalación. Se empaquetaron de nuevo y se ajustó la huella únicamente en memoria para ese ensayo. Las llamadas a Hyprland y systemd se simularon. La instalación, actualización y desinstalación restauraron el contenido original de los atajos. Esta prueba no valida la descarga, la integración gráfica en otra máquina ni las credenciales de una cuenta nueva.

### Reconocimiento durante la lectura

Se generaron voces F2 y F3 en español con Supertonic y CUDA. Se inyectó audio mono de 16 kHz en bloques de 40 ms al filtro y a los dos reconocedores locales. Cada grupo incluyó 24 órdenes de interrupción o apagado y 24 frases de control. Se reutilizaron las mismas frases con dos intensidades y ruido gaussiano. El ruido se expresa como desviación estándar relativa al pico de la voz.

| Muestra | Órdenes correctas | Interrupciones en frases de control |
|---|---:|---:|
| Antes del ajuste, picos 480 y 5000, ruido 2,5 % | 12/24 | 0/24 |
| Beta, mismos audios | 24/24 | 0/24 |
| Beta, picos 550 y 3800, ruido 4,5 % | 23/24 | 0/24 |

Una muestra de «para de hablar con voz» se transcribió con una negación inicial y no apagó la voz. La prueba usa audio sintético e incluye frases utilizadas durante el ajuste. Los porcentajes no predicen el rendimiento con un micrófono real. El reconocimiento de español con Vosk usa la biblioteca local de CPU.

### Tareas de varios pasos

Una prueba con tres correos ficticios simuló la salida del agente, el paso por dos reconexiones y la repetición de etiquetas de progreso. El cliente conservó el alcance y la última cifra declarada, evitó contar dos veces el mismo aviso y descartó el avance al cambiar el alcance. Se comprobó el resumen enviado al agente. Queda pendiente validar el desempeño del propio agente en un buzón de prueba con una cuenta autorizada.

### Demostración

[Vídeo vertical con voces sintéticas](demo.mp4). El audio de las órdenes se procesó de forma aislada con el reconocedor. La visualización sigue sus tiempos de detección. La mezcla de audio y el corte de la respuesta se prepararon para el vídeo. No se grabó un escritorio personal ni se abrió una conexión a Skydive.

## Ensayos anteriores desde v0.1.0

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

## Prueba aislada de edición en Chromium

Se usaron Chromium en Wayland, Sway sin pantalla física, un perfil temporal y una página local con un editor de texto enriquecido y controles inertes. El adaptador escribió y verificó texto Unicode con varios párrafos, añadió texto, sustituyó una selección, conservó espacios consecutivos y recuperó el foco del mismo cuerpo. Se comprobó el bloqueo de entradas de activación y la pausa ante un editor que rechazó cambios. El ensayo no usó un buzón real, una cuenta ni un servicio de envío. No permite garantizar el comportamiento de todas las variantes de la interfaz web.
