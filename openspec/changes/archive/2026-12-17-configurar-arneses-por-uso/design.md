# Design

## Context

`Preferences.load` lee `settings.json` y contrasta `tool` con las CLI del PATH. F9 usa ese mismo campo para todas las sesiones. `Trama.tool_name` alimenta los botones de propuesta y conflictos. El arranque, la preparación de OpenSpec y el registro en SQLite consultan la elección por separado. Cada sesión ya guarda su propio cliente.

## Goals / Non-Goals

**Goals**

Mantener una correspondencia única entre acción, nombre mostrado, ejecutable y agente registrado. Permitir que la planificación y el desarrollo de una misma rama usen herramientas distintas.

**Non-Goals**

Quedan fuera los perfiles por proyecto, los cambios de modelo o permisos por uso, la revisión inicial con Codex (R), la shell (F5) y la automatización de la resolución de conflictos.

## Decisions

### Guardar cuatro valores independientes

Conservar `tool` para sesiones libres y añadir tres campos de texto a `Preferences`. Mantener los identificadores de `TOOLS` permite reutilizar la detección y el guardado atómico actuales. Se descarta una herencia permanente del agente general porque cambiar el de sesiones libres podría alterar las otras tres preferencias.

| Acción | Modo | Campo propuesto |
| --- | --- | --- |
| ＋ Sesión libre o Ctrl+N | `free` | `tool` |
| Crear o modificar con N o M | `create`, `edit` | `planning_tool` |
| Desarrollar con D | `develop` | `development_tool` |
| Abrir el agente tras detectar conflictos | `resolve` | `conflict_tool` |

N y M comparten las restricciones de planificación. Separarlas añadiría un quinto ajuste para la misma fase. El selector actual de F9 pasa a identificar las sesiones libres. Los cuatro controles utilizarán la misma lista de CLI instaladas, con etiquetas traducidas y el aviso común de permisos. Solo Guardar aplicará el conjunto.

### Resolver la herramienta al iniciar una conversación

Usar una función común por modo para las etiquetas de `NewSpec` y `ConflictDialog` y los arranques de `open_independent` y `launch`. Consultar repetidamente las preferencias durante la preparación asíncrona podría mezclar dos clientes. Fijar una sola herramienta al iniciar la acción y usarla para comprobar disponibilidad, indicar progreso, preparar OpenSpec cuando proceda, arrancar tmux y registrar la sesión.

Mantener la prioridad del desarrollo vivo al pulsar D. En las comprobaciones de reutilización que ya distinguen la herramienta, comparar con la correspondiente al modo. Retomar y F3 conservan el cliente de la conversación. La simulación en Git sigue separada de `resolve`, que requiere una petición explícita y una comparación aún válida.

## Risks / Trade-offs

- Una CLI puede desaparecer después de mostrar su nombre → comprobarla al iniciar y comunicar el fallo sin lanzar otra herramienta ni registrar una sesión inexistente.
- Cuatro selectores pueden ocultar ajustes en terminales pequeñas → mantener el desplazamiento y comprobar que el teclado alcanza todos los controles y el aviso de permisos.
- Un cambio de arnés entre N y D puede dejar instrucciones incompletas → preparar los archivos que falten para el cliente de cada fase conservando los existentes.

## Migration Plan

Al leer ajustes antiguos, inicializar cada campo ausente con la elección anterior válida. Sin elección válida, aplicar el orden actual de `TOOLS`, con Codex primero. Si un campo propio es inválido o su CLI ya no está disponible al cargar, aplicar ese orden solo a ese campo. Sin herramientas, desactivar los selectores y mantener accesible el resto de F9. Materializar valores independientes en memoria antes de editar y persistirlos en el siguiente guardado normal.

Una versión anterior podrá leer `tool` como agente común. Si vuelve a guardar los ajustes, se perderán las tres preferencias adicionales. No se migran las sesiones de SQLite.
