# Diseño de la integración con Google Antigravity CLI

## Context

`panel/preferences.py` usa el mismo catálogo para etiquetar clientes, resolver su ejecutable y ordenar las alternativas. `panel/agents.py` inicia procesos interactivos en tmux y conserva en SQLite el cliente y el contexto de la sesión. `panel/history.py` y `panel/recent.py` leen metadatos de cada cliente y combinan las entradas con las terminales vivas. `panel/jobs.py` mantiene un catálogo aparte para ejecución desatendida.

## Goals / Non-Goals

- Reutilizar sesiones, preferencias y autorización local de Trama sin introducir otro transporte ni modificar la configuración de Antigravity o del proyecto.
- Recuperar hilos exactos sin convertir una coincidencia de título, proyecto o fecha en autorización de control.
- No sustituir tmux por ACP, implementar autenticación de Google ni cambiar los ejecutores de Jobs.

## Decisions

1. **Cliente opcional en el catálogo existente.** Usar `agy` como identificador persistente y ejecutable, con la etiqueta «Google Antigravity», después de OpenCode. Compartir la detección con formularios, comprobaciones previas al arranque y recuperación; usar una etiqueta y estilo válidos también en el historial y los avisos. Así no se necesitan selectores ni preferencias nuevos. No instalar `agy` ni tratar `gemini` como alias.
2. **TUI nativa con argumentos separados.** Lanzar `agy` desde el directorio real de la sesión con el arranque existente en tmux. Para un mensaje inicial usar `--prompt-interactive` con el mensaje completo como un solo argumento; no usar `--prompt` o `-p`, que son no interactivos. Mantener la preparación de adjuntos fuera del repositorio y las referencias en el texto. No sustituir las reglas por fase de Trama por `--mode plan`, que no equivale al permiso de editar artefactos OpenSpec. Mantener el acceso a la guía localizada mediante `TRAMA_AGENT_GUIDE` y `TRAMA_CLI` cuando corresponda al alcance actual del flujo; no crear un vínculo nuevo para un flujo que no lo concede.
3. **Permisos solo por invocación.** En inicio y reanudación, sin la opción de F9 no se añade ninguna autorización. Para la opción activada, verificar con ayuda local y tiempo acotado si la operación admite el mecanismo nativo documentado `--dangerously-skip-permissions`. Si no se acredita, usar el aviso localizado existente y arrancar con permisos habituales. No sustituirlo por `--mode auto`, que tiene otra semántica, ni modificar reglas, configuración, autenticación o aislamiento del cliente. Mantener visibles los rechazos del proceso original sin reintentar.
4. **Historial local y recuperación exacta.** Reutilizar el identificador `cliente:id`, las vistas de Inicio y F3 y la asociación de Trama con el directorio real. Leer en modo de solo lectura y con límites los metadatos compatibles de conversaciones de `agy`, sin indexar transcripciones ni leer credenciales. La salida documentada de `agy conversations list` contiene ID, título y fecha, pero no acredita un directorio: usar metadatos locales que sí lo acrediten o una asociación exacta ya registrada por Trama. Para asociar una terminal nueva a su hilo, aprovechar metadatos vinculados al propio proceso (la interfaz de [línea de estado de `agy`](https://antigravity.google/docs/cli/statusline/) documenta `conversation_id` y `cwd` para una integración por sesión). Cualquier instrumentación será transitoria, sin sobrescribir preferencias persistentes ni inutilizar personalizaciones; si no se puede acreditar el vínculo, no deducirlo de la hora, el título ni del último hilo del directorio. Reutilizar una terminal viva; para un hilo guardado, pasar `--conversation <id>` al cliente original, nunca `--continue`, que puede seleccionar otro hilo o iniciar uno nuevo. La renovación del canal local sigue requiriendo prueba de origen y fase.

Referencias del proveedor: [flags de arranque](https://antigravity.google/docs/cli/reference/), [reanudación](https://antigravity.google/docs/cli/commands/resume/) y [metadatos de conversaciones](https://antigravity.google/docs/cli/conversations/).

## Risks / Trade-offs

- La versión instalada puede cambiar formatos o carecer de funciones → verificar en Linux las capacidades y los metadatos de la versión compatible, probar con datos sintéticos y aislar fallos al lector o a la operación de Antigravity; no asociar datos ambiguos.
- La autenticación, las decisiones de confianza y la disponibilidad de la conversación dependen de Google Antigravity → mostrar su diagnóstico sin confirmar avisos y documentar cómo preparar el cliente. La integración de Trama no abre conexiones remotas propias ni presupone que el proveedor funcione sin red.
- El CLI tiene atajos y modos de pantalla propios → comprobar escritura, pegado, confirmación y redimensionado en el panel existente sin cambiar los atajos globales de Trama.

## Migration Plan

Conservar las claves de los clientes anteriores, la prioridad de alternativas y las preferencias válidas. Reutilizar los campos existentes de cliente e identificador sin migrar conversaciones ni escribir en el historial del proveedor. Al retirar `agy` o volver a una versión anterior, una preferencia desconocida seguirá la alternativa habitual para sesiones nuevas; no se convertirá un hilo de Antigravity en una sesión de otro cliente.
