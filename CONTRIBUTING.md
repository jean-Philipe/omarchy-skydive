# Contribuir

Los issues y las pull requests están abiertos. Crea un fork, trabaja en una rama y abre una PR hacia `main`. Solo el propietario escribe en el repositorio. No incluyas credenciales, trazas de sesión ni imágenes de escritorios reales.

Indica versiones de Omarchy, Hyprland y Freefall, qué ocurrió y cómo reproducirlo con datos sintéticos. Para problemas de seguridad, consulta [SECURITY.md](SECURITY.md).

Antes de enviar cambios, ejecuta los controles locales desde la raíz.

```bash
python -m unittest discover -s tests -v
shellcheck files/launch files/skydive files/fuzzel
python -m py_compile manage files/indicator.py files/pacat
systemd-analyze --user verify files/skydive-live.service
```

Las pruebas unitarias no abren sesiones. Una prueba con Skydive requiere una cuenta propia con acceso, conexión y cuota. Nunca ejecutes código de una PR desconocida en una sesión personal autenticada.

Para incluir la prueba de reducción de eco, ejecuta la suite con un intérprete que tenga NumPy. Si ya tienes instalado el entorno de voz local, puedes usar `~/.local/share/skydive-tts/venv/bin/python -m unittest discover -s tests -v`. En una máquina nueva, valida instalación y desinstalación con un usuario de prueba antes de comprobar el acceso a una cuenta. Revisa los [límites de la beta](docs/validacion.md).

## Cambios de edición

Describe la capacidad que falta y añade una prueba reproducible con datos inventados. Cuando sea posible, usa las operaciones comunes de [edición](docs/edicion.md). Comprueba el foco, el contenido y la estructura que debe conservarse. Incluye un caso ambiguo donde no se deba escribir. Puedes usar [la página de práctica](docs/practica.html) en un perfil aislado. No compartas capturas, perfiles ni registros de cuentas reales.
