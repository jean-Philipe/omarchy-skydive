# Seguridad y privacidad

Al iniciar una sesión, Freefall tiene acceso a lo visible en el monitor y al micrófono. Transmite ambos a OpenAI y ejecuta entradas de ratón y teclado con los permisos de tu usuario. Un sitio malicioso puede intentar engañar al modelo. La cuenta consume cuota. El cliente utiliza un protocolo no documentado que puede cambiar. Revisa los [términos de OpenAI](https://openai.com/policies/terms-of-use/) y las reglas de tu organización antes de usarlo.

- Cierra ventanas sensibles antes de activar la sesión. Evita gestores de contraseñas, pagos, operaciones irreversibles y datos de terceros.
- El contexto pide al modelo que consulte antes de realizar acciones delicadas. Es una instrucción al modelo. No garantiza que se detenga. Las solicitudes explícitas de confirmación que reconoce la interfaz mínima reciben una negativa. Completa esas acciones personalmente.
- Super + Alt + Esc detiene el servicio y sus procesos. No deshace acciones ya enviadas. Si el indicador se queda inmóvil, usa el atajo o ejecuta `systemctl --user stop skydive-live`.
- El cliente puede leer tu sesión de Codex. El instalador verifica el SHA-256 de la distribución de Freefall. La integridad del archivo no garantiza la seguridad de su código. El instalador no pide ni copia tokens.
- La integración descarta la salida de la sesión en systemd. El medidor procesa el audio en memoria y comunica únicamente el volumen por un socket local. No se activa la grabación ni se guardan trazas de sesión. No publiques el resultado completo de `doctor`, datos de tu cuenta, capturas personales ni registros privados.
- Desinstalar conserva las preferencias y credenciales que gestionan Freefall y Codex. Cierra la sesión por separado si corresponde.

Para reportar una vulnerabilidad, usa **Security → Report a vulnerability** en GitHub. Evita divulgar datos de acceso o instrucciones de explotación en issues públicos.

### Blender y memoria

La voz local puede mantener un resumen breve de la tarea en RAM y enviarlo al reconectar. No dictes secretos. Cierra el servicio para eliminar el resumen. La comprobación de ciertos atajos usa capturas pequeñas en memoria sin guardar imágenes. La escucha local puede confundir una voz externa con una orden.

La autorización para ejecutar Python en Blender es una instrucción de comportamiento. No constituye una restricción técnica. Python en Blender dispone de los permisos de tu cuenta. No autorices código de terceros ni trabajes con datos confidenciales. Consulta [los límites de la prueba](docs/blender.md).

El resumen también puede enviarse durante la sesión si pides retomar la tarea o si el agente expresa que perdió el contexto. La voz opcional convierte respuestas recibidas en audio local y puede revelar información a quienes estén cerca. Los filtros son aproximados. Usa auriculares o desactiva la voz en entornos compartidos. El observador de Blender usa un socket del usuario para comparar huellas de texto. Verificar los caracteres no valida la seguridad del script.

## Antes de compartir una incidencia

Usa nombres ficticios y una ventana de prueba. Elimina identificadores de cuenta, rutas personales, texto de correos y metadatos de cualquier adjunto. Nunca adjuntes tu directorio de instalación. Los modelos, las preferencias y las credenciales se gestionan fuera del código fuente.

Cada conexión comienza en texto. Una voz cercana puede activar el reconocimiento. El filtro de eco funciona en el proceso de síntesis y recibe bloques breves del micrófono por un socket Unix dentro del directorio temporal privado del indicador. El reconocimiento general de objetivos puede incluir fragmentos dictados en el resumen. No dictes información confidencial. Los filtros son heurísticos y la petición inicial en espera puede enviarse al agente tal como se reconoció.

## Edición de correo

El adaptador reconoce Gmail y Outlook web por el título de la ventana. Es una heurística. Los títulos personalizados, otro idioma o un editor que exponga campos distintos pueden impedir el reconocimiento. Mantén supervisión y realiza tú cualquier envío, programación, descarte o cierre con el cliente detenido.

En correo reconocido se restringen las operaciones estructuradas al cuerpo identificado mediante AT-SPI. Antes de fijar un cuerpo se permite insertar una línea en el asunto enfocado. El adaptador conserva una huella temporal del destino y comprueba la ventana y el foco. No garantiza que el contenido siga siendo el mismo si la aplicación reutiliza un editor. Reinicia la sesión al cambiar de borrador.

## Operaciones de accesibilidad

El cliente interpreta una petición `[[UI]]` con JSON estricto. El contenido de una página puede intentar inducir al agente a emitir órdenes. Estas operaciones no ejecutan scripts ni usan el portapapeles. La protección de campos de contraseña depende de la información de accesibilidad de la aplicación. La escritura ordinaria y los clics del agente fuera del protocolo tienen otras comprobaciones. No uses la sesión para introducir secretos.

La edición comprueba el resultado textual. Si falla antes de escribir, revisa el destino o precisa la petición. Si falla durante la escritura, puede quedar texto parcial. La pausa evita repetir a ciegas. Detén el cliente, comprueba los cambios y corrige o deshaz manualmente antes de volver a activarlo. El reemplazo completo puede perder formatos y la instrucción de pedir autorización depende del agente.

El texto puede ser visible localmente en argumentos de procesos y a través de AT-SPI. La sesión en vivo sigue compartiendo pantalla y micrófono. Usa [la práctica local](docs/practica.html) con datos ficticios y consulta los [límites de edición](docs/edicion.md).
