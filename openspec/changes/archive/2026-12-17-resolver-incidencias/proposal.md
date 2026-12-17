# Resolver incidencias con el agente del proyecto

## Why

Cuando llega un informe de fallo con registros o capturas, la persona tiene que preparar a mano el contexto de la revisión en una sesión libre. Trama ya permite pedir al agente que analice conflictos de una PR, pero una incidencia puede afectar a todo el proyecto y carecer de PR o especificación asociada.

## What Changes

- Añadir «Resolver incidencia» junto a «＋ Sesión libre» en la barra superior del proyecto.
- Ofrecer el editor de descripciones, documentos e imágenes de «Nueva especificación» con textos y envío propios de una incidencia.
- Abrir al confirmar una conversación independiente con el agente configurado en F9. Pedirle que contraste el informe con las especificaciones vigentes, los cambios activos relacionados, el funcionamiento del sistema y el código del proyecto.
- Pedir un diagnóstico y una propuesta de solución verificable. Como en la revisión de conflictos, el agente deberá esperar instrucciones antes de modificar archivos o publicar.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `sesiones` — Añadir la apertura, preparación y entrega de una incidencia en una sesión interactiva del proyecto. Se mantienen los contratos de adjuntos, agentes, sesiones libres y revisión de conflictos.

## Impact

Afecta a la barra superior y al formulario de Textual, los textos en español e inglés, la preparación de adjuntos, el mensaje inicial, la apertura de sesiones en tmux y sus pruebas. Reutiliza el registro local en SQLite. El flujo no requiere un gestor externo de incidencias, una rama nueva ni cambios automáticos en OpenSpec o Git.
