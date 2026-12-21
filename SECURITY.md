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

El adaptador Wayland reconoce Gmail por el título de la ventana activa. Necesita que la aplicación exponga su árbol de accesibilidad mediante AT-SPI y que el editor tenga una etiqueta reconocida en español o inglés. Usa una ventana independiente, con un único borrador. El contenido del campo se compara en memoria antes y después de cada inserción. Una huella temporal del identificador del cuerpo permite detectar cambios de editor. No se usa el portapapeles.

Durante una composición reconocida se bloquean los clics automáticos, las teclas de activación y los atajos ajenos a la selección y navegación permitidas. Una vez asociado el cuerpo, la sesión restringe también las entradas hacia otras ventanas. Detén el cliente para cambiar de tarea. Si el campo es ambiguo o cambia el foco durante la escritura, puede quedar texto parcial. El cliente pausa nuevas inserciones y evita repetir la operación. Revisa personalmente los cambios antes de seguir.

La detección depende del título, la estructura accesible, el idioma y la ruta de entrada de Freefall. Una ventana emergente sin identificar, otro proveedor, una vista incrustada o una ruta de entrada distinta pueden quedar fuera de esta protección. Los campos con formato complejo pueden fallar al comparar el texto. La comprobación valida el texto recibido del agente y no puede detectar una frase que ya llegó incompleta. La pantalla y el micrófono se siguen compartiendo en la sesión remota. Mantén la supervisión y realiza personalmente las acciones de envío.
