# Blender en directo

Usa una escena de prueba y mantén a la vista el monitor compartido. El repositorio no instala Blender, no contiene un modelo del puente y no carga scripts en tus escenas. Comprueba que Blender aparezca en el lanzador. Si ya lo tienes abierto, sitúa su ventana en el monitor enfocado.

## Ensayo

1. Pulsa **Super + Alt + V**. Para grabar sin anotaciones, usa `skydive demo` en lugar del atajo con el servicio detenido. La demo conserva el indicador de voz y oculta las respuestas dibujadas. Puede que no veas solicitudes de aclaración. Las notificaciones del sistema siguen disponibles.
2. Espera la onda verde. Pide «Modo proyecto, crea un puente colgante en Blender». Indica las referencias y la composición deseada. Pide que compruebe los resultados por etapas.
3. Por defecto debe trabajar desde la interfaz gráfica. Si decides permitir código, autorízalo explícitamente en la sesión actual y supervisa el editor. La instrucción limita el uso de Python a la escena. No existe un aislamiento de Python en la aplicación normal. Un script tiene los permisos de tu usuario. Haz las pruebas en un entorno aislado y evita proyectos sensibles.
4. Para pausar la conexión en modo de voz local, di «oye asistente desconecta». Al volver al punto azul, pulsa **Super + Alt + V** para reconectar. Pide «continúa con la tarea» y verifica que conserve el objetivo. Confirma de nuevo cualquier permiso. **Super + Alt + Esc** detiene el servicio y borra la memoria temporal.

## Qué recuerda

La memoria necesita [voz local](voz-local.md) con Vosk instalado. Di «modo proyecto». El borde violeta confirma que está activo. Puedes decir el objetivo por separado, por ejemplo «objetivo, crea un puente colgante en San Francisco». También reconoce algunas peticiones de creación que mencionan Blender. El reconocimiento de voz puede fallar. Para una tarea compleja conviene separar el objetivo de las autorizaciones.

En una tarea activa puedes actualizar el resumen con frases que empiecen por «objetivo», «referencia», «ya tenemos» o «falta». Cada campo conserva la última descripción reconocida. «Olvida la tarea» lo elimina. Las referencias son descripciones verbales. No almacena imágenes, audio, archivos del proyecto ni una transcripción completa. Tampoco deduce automáticamente cada objeto creado. El cliente envía este resumen a Skydive al reconectar. También puede recordárselo si detecta que pide de nuevo el contexto o si dices «recuerda el proyecto» o «continúa» en verde. Los avisos automáticos tienen un intervalo de 45 segundos. Las peticiones explícitas pueden repetirse antes. Se evitan los recordatorios durante arrastres. El resumen no renueva permisos para ejecutar código. Dura como máximo 30 minutos sin actividad de la tarea y se pierde al detener el servicio.

La pausa normal llega tras 60 segundos sin actividad. El inicio de un proyecto, sus notas y la actividad de escritorio reconocida dan hasta cinco minutos de margen. Un arrastre sin liberación tiene también un límite de cinco minutos sin actividad. Los trabajos silenciosos más largos pueden requerir `skydive live`. El tiempo conectado consume cuota.

## Verificación de escritura

Con Blender instalado, abre una instancia nueva mediante `skydive blender`. También puedes añadir `-P /ruta/absoluta/a/blender_watch.py` al final del comando del lanzador de Blender. El archivo está en `~/.local/share/omarchy-skydive/`. Si modificaste el lanzador, quita esos argumentos antes de desinstalar el cliente.

El observador compara la huella SHA-256 del texto recién insertado con la del bloque enviado. Necesita un único editor de texto visible, sin selección. No ejecuta el texto ni guarda la escena. Se aplica al envío literal de Freefall de al menos ocho caracteres, en bloques de hasta 192, con un plazo total de 2,4 segundos. Para scripts usa líneas cortas y un documento nuevo. Sin el observador, la comprobación exacta queda desactivada. Tampoco verifica el pegado manual ni el código generado fuera del editor.

El cliente convierte pulsaciones sostenidas de letras sin modificadores en pulsaciones breves en Blender. Una lectura incorrecta, una secuencia de 12 letras iguales o un cambio de foco durante la escritura pueden activar el borde rojo. Revisa el texto y reinicia Skydive para recuperar los clics y pulsaciones automáticos en Blender. El bloqueo no deshace lo escrito ni garantiza que el código sea correcto.

## Teclado y comprobación

El adaptador conserva el ejecutable original de Freefall v0.13.3 como `freefall-wayland.bin`. En Blender emite por separado la pulsación y la liberación de Ctrl, Mayús y Alt. Consulta la clase de la ventana enfocada. Si no la reconoce, deja pasar la secuencia normal. No cambia los atajos del escritorio.

Para Ctrl + Espacio y Ctrl + Z en Blender, el adaptador compara dos muestras de baja resolución del monitor compartido mediante Grim. Si coinciden, en el modo con voz local puede avisar al modelo para que compruebe el foco. El aviso tiene una espera mínima de 12 segundos. No se repite el atajo automáticamente. Un cambio de píxeles no demuestra que la operación haya sido correcta. Para otras acciones la comprobación depende de las instrucciones y de la interpretación del modelo.

## Resultados y límites de la prueba

Prueba del 20 de diciembre de 2026 con Blender 4.5.18, NVIDIA RTX 1000 Ada, Vulkan y Sway en una sesión Wayland aislada. Se enviaron instrucciones por texto a Skydive mediante Freefall sin micrófono. Blender estaba abierto. La prueba no representa una grabación con voz humana ni garantiza el mismo comportamiento en Hyprland. La prueba de Hyprland anidado no arrancó por incompatibilidad de versiones del protocolo xdg-shell.

- Con el ayudante original, Ctrl + Espacio no maximizó el visor en dos intentos. Con el adaptador final, cuatro pulsaciones alternaron entre una y cuatro áreas, con modificadores separados y combinados.
- Al escalar un cubo en Z, Blender informó dimensiones de 2 × 2 × 4. Ctrl + Z restauró 2 × 2 × 2. Ctrl + Mayús + Z recuperó 2 × 2 × 4.
- Skydive escribió su propio código en un editor vacío de Blender y creó torres, calzada, cables, péndolas y agua. En otra conexión se introdujo un resumen de prueba con las mismas funciones que reciben el texto reconocido. El agente continuó sobre la escena existente y añadió detalles. Se necesitó una petición adicional para mostrar la cámara y corregir el encuadre.
- Una lectura del autoguardado de prueba con ejecución de scripts desactivada encontró 524 mallas, 124 curvas, 2 cámaras y 2 luces. Los nombres de objetos identificaron dos cables principales, 122 tirantes y 12 carrocerías. Son datos de un ensayo y no una plantilla.
- **El resultado es una maqueta 3D.** Quedaron pendientes el realismo del agua, la iluminación y los acabados. No hay garantía de hiperrealismo, continuidad perfecta ni recuperación tras cerrar Blender sin guardar.

Para ejecutar las pruebas sin red, usa `python -m unittest discover -s tests`. Para contrastar manualmente el teclado, parte de una escena nueva, apunta al visor, alterna Ctrl + Espacio dos veces y ejecuta S, Z, 2, Enter. Revisa las dimensiones en el panel N antes de deshacer y rehacer. Repite el ensayo en una aplicación distinta para comprobar que se mantienen sus atajos.

En otro ensayo aislado, cinco ciclos de escritura en Blender 4.5.18 sumaron 9.455 caracteres. El contenido leído coincidió al final de cada envío, incluidos símbolos, mayúsculas y tildes. Una cadena de 80 letras «u» se rechazó sin insertar caracteres. La prueba mide la escritura y no evalúa la calidad del modelado.
