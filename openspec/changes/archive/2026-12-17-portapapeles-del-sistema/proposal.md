# Compartir texto con el escritorio

## Why

Los campos de Textual y las terminales de tmux usaban mecanismos de pegado distintos. El texto copiado en una aplicación externa podía quedarse fuera de la sesión.

## What Changes

- Integrar el portapapeles de Wayland y X11 en campos de texto y terminales.
- Permitir seleccionar texto en la especificación y la terminal, copiar un documento completo y pegar desde los controles de sesión.
- Mantener la interrupción de terminal si no hay selección.

## Impact

El envío de texto sigue dirigido a la sesión activa. Se conservan el formulario de clonación y las opciones de adjuntos.
