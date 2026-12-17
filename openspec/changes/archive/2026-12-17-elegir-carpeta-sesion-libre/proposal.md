# Elegir la carpeta de una sesión libre

## Why

Hoy, «＋ Sesión libre» y Ctrl+N siempre inician el agente en la instalación de Trama. Quien quiere conversar sobre los archivos del proyecto abierto tiene que cambiar de carpeta después de iniciar la sesión.

## What Changes

- **BREAKING** Con un proyecto activo, el botón superior y Ctrl+N pedirán elegir entre «Proyecto actual» y «Carpeta de Trama» antes de iniciar el agente. Cada opción mostrará su ruta.
- La primera opción usará la raíz del proyecto de la pestaña activa, incluso al consultar una especificación con copia de trabajo propia. La segunda usará la raíz de la instalación que Trama ya utiliza.
- Esc permitirá cancelar sin abrir una pestaña ni iniciar un proceso. Desde Inicio u otra sesión libre se mantendrá la apertura directa en la carpeta de Trama.
- Cada apertura creará una conversación independiente, sin asociarla a una especificación ni cambiar la selección de la pestaña de origen.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `sesiones` — Modificar «Aislar las conversaciones libres» para elegir el directorio inicial en cada apertura desde un proyecto y conservar la independencia de las terminales.

## Impact

El cambio afectará a la acción de apertura en `panel/app.py`, al selector de Textual, a las traducciones de `panel/language.py`, a las pruebas de `tests/test_sessions.py` y a la guía de uso de `README.md`. Se reutilizarán el modo libre de tmux, las pestañas y el registro local de sesiones. Se mantienen los flujos de F5, historial y desarrollo, sin nuevas dependencias ni migraciones.
