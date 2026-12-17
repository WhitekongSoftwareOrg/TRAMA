# Design

## Context

`Preferences` guarda el agente en el archivo local `settings.json`. En `panel/agents.py`, `Tmux.start` fija `--sandbox workspace-write` para Codex. La reanudación repite ese valor en `Conversation.arguments` de `panel/history.py`. Los demás clientes conservan sus propios permisos. `panel/recent.py` recupera primero la terminal viva si existe. La revisión inicial usa un proceso aparte con `--sandbox read-only`.

## Goals / Non-Goals

**Objetivos**

- Resolver los permisos una sola vez por proceso, tanto al iniciarlo como al reanudarlo.
- Distinguir la preferencia del usuario, la capacidad del cliente y el resultado del lanzamiento.

**Fuera de alcance**

- Perfiles por proyecto o por agente, elevación de privilegios del sistema y cambios persistentes en las CLI.
- Automatizar diálogos de confianza, autenticación o aprobación, o alterar las instrucciones de cada fase.

## Decisions

### Una preferencia local común

Añadir un booleano `full_permissions` a `Preferences`, con valor inicial falso. Solo el booleano verdadero habilita la solicitud. El selector de F9 se guarda con el resto del formulario y carece de vista previa. Mostrar junto al control, en español e inglés, que afecta a todos los proyectos y que el agente podría ejecutar comandos y modificar archivos fuera del proyecto sin pedir permiso. Guardar una vez basta. Los perfiles separados obligarían a repetir la elección al cambiar de cliente.

### Una decisión de arranque por cliente y operación

Compartir entre inicio y reanudación una función que reciba el cliente real, la operación y la preferencia. Devolver argumentos y, si hace falta, variables exclusivas del proceso o un aviso de incompatibilidad. Mantener el lanzamiento directo de argumentos de `Tmux.spawn`. Evitar cadenas de shell, cambios en el entorno del servidor tmux y respuestas simuladas al cliente.

| Cliente | Comportamiento habitual que se conserva al desactivar | Con la opción activa |
| --- | --- | --- |
| Codex | `--no-daemon`, directorio y `--sandbox workspace-write` | Sustituir el aislamiento habitual por el modo nativo de acceso completo sin aprobaciones ordinarias. Conservar `--no-daemon`, directorio y, si procede, `resume`. |
| Claude Code | Permisos del cliente y, en su caso, `--resume` | Aplicar el modo nativo de omisión de permisos al proceso y conservar el identificador de reanudación. |
| OpenCode | Permisos del cliente y `--prompt` o `--session` según el flujo | Usar la política nativa de autorización para esa invocación cuando admita el alcance completo. |
| Pi | Permisos del cliente y ruta de sesión con `--session` al reanudar | Usar el equivalente nativo si existe. Si el arranque ya ofrece ese acceso de forma verificable, conservarlo sin añadir opciones. |

Para cada combinación, basar la compatibilidad en la interfaz documentada de la versión admitida y probar inicio y reanudación por separado. Encontrar el ejecutable en el PATH solo acredita que está instalado. Si falta un equivalente verificable, usar los permisos habituales y avisar qué cliente no admite la solicitud. Si la CLI rechaza una opción al arrancar, conservar el diagnóstico y evitar un segundo lanzamiento automático. Un parámetro universal o una instrucción en el mensaje inicial no garantizan los permisos solicitados.

### Aplicación solo al crear el proceso interactivo

Pasar la preferencia desde `panel/app.py` para `free`, `create`, `edit` y `develop`. En `panel/recent.py`, resolverla después de buscar terminales vivas y con el agente de la conversación guardada. Separar los argumentos de reanudación de la selección de permisos para evitar dos políticas simultáneas. Mantener intactos el directorio, los adjuntos, el mensaje y las asociaciones. Excluir `shell` y `baseline` antes de resolver los permisos. Guardar el modo con la conversación haría que una elección antigua prevaleciera sobre la actual al lanzar otro proceso.

## Risks / Trade-offs

- **Alcance fuera del proyecto** → Advertir en F9 que el directorio de trabajo y las instrucciones de planificación no limitan técnicamente el acceso completo. Una sesión libre empieza en la instalación de Trama.
- **Distintas versiones o políticas administradas** → Documentar las combinaciones verificadas y distinguir solicitar el modo de confirmar que la CLI lo concedió. Conservar las restricciones obligatorias.
- **Sesiones con permisos distintos tras un cambio** → Explicar que para aplicar la nueva elección a una terminal viva hay que cerrar su proceso y abrir otro.

## Migration Plan

Leer los ajustes anteriores como desactivados sin reescribirlos al iniciar. Guardar la clave con el mecanismo local existente. Para volver al comportamiento previo basta con desactivar y guardar en F9. Las sesiones vivas conservan su estado y SQLite no necesita migración.
