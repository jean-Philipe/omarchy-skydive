# Editar y navegar en la ventana activa

Estas funciones corresponden a `main` después de la beta 1. Para probarlas, abre [practica.html](practica.html) en tu navegador desde la copia local. Puedes editar la página manualmente sin conexión. Para pedir cambios por voz se necesita una sesión de Skydive. El [README](../README.md#editar-y-navegar-con-la-voz) incluye la prueba paso a paso.

## Cómo pedir un cambio

| Petición | Qué comprobar |
| --- | --- |
| «Muéstrame el título Resumen» | Se desplaza hasta el elemento sin pulsarlo. |
| «Pon el cursor en Notas» | El campo recibe el foco aunque estuviera más abajo. |
| «Selecciona la frase Uno dos tres.» | Solo queda seleccionada esa frase. |
| «Escribe dos párrafos en la selección» | El texto nuevo sustituye la selección. |
| «Cambia Lago por Río cristalino» | El resto de la lista mantiene su estructura. |
| «Reemplaza todo el contenido de Notas por una frase corta» | Solo queda la nueva frase en el campo. |

Para texto repetido, da una frase más larga que identifique la coincidencia o indica expresamente que quieres cambiarlas todas. Si la aplicación convierte el texto en una lista automática, evita volver a dictar la numeración. Comprueba el resultado. La verificación del texto por sí sola no valida el formato.

## Qué hace el cliente

El mismo agente recibe la petición y elige una operación. El adaptador Wayland interpreta un mensaje de texto estructurado que llega por el canal de escritura de Freefall. Consulta AT-SPI, la interfaz de accesibilidad de Linux, para localizar el destino y leer el texto. La escritura usa el teclado virtual de Wayland. No requiere una extensión de navegador, un puerto de depuración ni otro modelo.

Estos son ejemplos internos para desarrollo. Para usar la herramienta basta hablar normalmente.

```text
[[UI]]{"op":"show","label":"Resumen"}
[[UI]]{"op":"focus","label":"Notas"}
[[UI]]{"op":"select","find":"Uno dos tres."}
[[UI]]{"op":"insert","text":"Primer párrafo.\n\nSegundo párrafo."}
[[UI]]{"op":"replace","find":"Lago","text":"Río cristalino"}
[[UI]]{"op":"field","text":"Texto completo."}
```

- `show` busca un título, enlace o botón único por nombre accesible en la página. En correo protegido está deshabilitado.
- `focus` exige una etiqueta única. Tras enfocar o seleccionar, el adaptador comprueba el destino de la siguiente edición estructurada.
- `replace` usa coincidencias literales. Con `"all":true` cambia hasta 32 coincidencias de derecha a izquierda. El texto nuevo no se vuelve a buscar. Para eliminar un fragmento se admite texto vacío si hay un carácter alfanumérico contiguo en el mismo tramo.
- Usa `field` únicamente para sustituir todo el campo. Puede perderse formato. Se admiten hasta 4.000 caracteres por parámetro de texto y hasta 4.000 caracteres de sustitución acumulada. El mapa de teclado tiene 94 posiciones para caracteres distintos además de espacios y saltos.

## Si la edición se detiene

Si el campo carece de etiqueta, coloca el cursor y pide el cambio directamente. Si una frase cruza varios elementos de formato, prueba con un fragmento más corto del mismo tramo. Los lienzos, los editores que ocultan el texto y las aplicaciones sin accesibilidad pueden quedar fuera de alcance. No se garantiza que el agente elija la operación correcta en cada turno.

Si ya se escribió una parte, detén la sesión con **Super + Alt + Esc** y revisa el contenido antes de continuar. No repitas toda la orden sobre texto parcial. Consulta las [precauciones para correo](../SECURITY.md#edición-de-correo) y las [pruebas](validacion.md).
