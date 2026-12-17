# Proposal

## Why

Hoy F9 guarda un solo agente para todas las sesiones nuevas. Quien quiere planificar con Claude Code y desarrollar con Codex tiene que cambiar el ajuste entre fases y también cambia el agente de su próxima sesión libre.

## What Changes

- Ofrecer en F9 cuatro elecciones independientes para sesiones libres, creación y modificación de especificaciones, desarrollo y asistencia con conflictos de Git. Cada una permitirá elegir entre todos los arneses compatibles instalados.
- Conservar la elección anterior como valor inicial de los cuatro usos y guardar los cambios localmente para todos los proyectos.
- Mostrar y abrir el agente correspondiente a cada acción nueva. Mantener el cliente original al volver a una conversación.
- Aplicar la elección de conflictos a «Abrir con…» tras una comprobación con conflictos. Git seguirá realizando la comparación sin iniciar un agente.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `agentes` — Ampliar la selección de agente en F9 y aplicar la preferencia del uso correspondiente a cada nueva conversación.

## Impact

Afecta a los ajustes locales de Trama, los controles y mensajes en español e inglés, la preparación de OpenSpec, el arranque y registro de sesiones, las pruebas y la documentación de F9. Se mantienen los permisos comunes, la elección de carpeta, las garantías de publicación Git y el historial. No requiere dependencias nuevas ni cambios en los repositorios de los usuarios.
