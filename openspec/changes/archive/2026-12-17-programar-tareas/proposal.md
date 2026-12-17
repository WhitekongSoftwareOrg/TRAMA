# Programar y consultar tareas en Trama

## Why

Quien necesita encargar una revisión para más tarde o repetirla cada cierto tiempo tiene que recordar cuándo abrir el agente. Trama necesita conservar el encargo y mostrar cuándo se ejecutará y qué ocurrió en el último intento.

## What Changes

- Dar acceso permanente a una pestaña «Tareas programadas» con listado, búsqueda, estado y la acción «Programar tarea».
- Abrir con esa acción una conversación con el agente configurado. El primer mensaje le indicará que espere el encargo y concrete con la persona qué hacer y cuándo.
- Permitir a los agentes registrar la misma programación mediante una skill, una herramienta MCP local o la CLI de Trama.
- Ejecutar cada encargo una vez en la fecha acordada o periódicamente a intervalos fijos. Conservar su estado localmente, incluso si se cierra la conversación.

## Capabilities

### New Capabilities

- `tareas-programadas` — Alta asistida y por herramientas, ejecución única o periódica y consulta de los Jobs locales.

### Modified Capabilities

- `espacio-de-trabajo` — Ampliar «Cambiar de pestaña» para abrir y recuperar la pestaña global de tareas desde cualquier contexto.

## Impact

Afecta a la navegación de Textual, los mensajes en español e inglés, el lanzamiento de agentes, SQLite y tmux. Introduce un planificador local, puntos de entrada sin interfaz gráfica, una skill distribuible, pruebas y documentación de uso.

Los Jobs son independientes de las casillas de OpenSpec y de las conversaciones de desarrollo. Se mantienen los permisos vigentes y el alcance de Conexiones. La gestión solicitada comprende programar, listar, buscar y consultar el estado. La edición, la pausa y la eliminación quedan fuera de esta propuesta.
