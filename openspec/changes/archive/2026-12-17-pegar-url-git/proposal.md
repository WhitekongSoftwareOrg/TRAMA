# Pegar la URL de un repositorio

## Why

El campo de URL leía el portapapeles interno de Textual. Al copiar una dirección en el navegador, Ctrl+V podía dejar el campo vacío.

## What Changes

- Leer el texto del portapapeles del sistema al solicitar el pegado por teclado o mediante el botón junto a la URL.
- Mantener la edición de la carpeta de destino y la confirmación explícita de la clonación.

## Impact

El cambio afecta al formulario de clonación y a la lectura de texto en Wayland y X11. El editor de propuestas conserva su compatibilidad con imágenes y adjuntos.
