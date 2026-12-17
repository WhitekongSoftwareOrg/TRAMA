# Tareas de resolución de incidencias

## 1. Informe y mensaje inicial

- [x] 1.1 Parametrizar el editor de `panel/widgets.py` y los textos de `panel/language.py`. Probar en `tests/test_inputs.py` con portapapeles simulado la edición multilínea, el pegado de texto e imágenes, Ctrl+O, la retirada de archivos, el bloqueo de entradas vacías y el envío con solo una captura. Comprobar que «Nueva especificación» conserva su comportamiento.
- [x] 1.2 Adaptar `panel/attachments.py` para identificar las referencias de una incidencia. Con directorios temporales separados para el proyecto y los datos de Trama, comprobar que un PNG válido y un registro con espacios en el nombre se copian fuera del proyecto, que 12000 bytes permanecen en el mensaje y que 12001 se recuperan íntegros desde el archivo de descripción.
- [x] 1.3 Añadir el mensaje de diagnóstico en `panel/specs.py`. Comprobar en ambos idiomas que pide revisar requisitos, escenarios, cambios relacionados, funcionamiento del sistema, configuración, código y pruebas, explicar las evidencias y lagunas, proponer una solución comprobable y esperar instrucciones. Verificar que trata los adjuntos como datos y admite la ausencia de OpenSpec.

## 2. Sesión del agente y aislamiento

- [x] 2.1 Incorporar el modo de incidencia en `panel/agents.py`. Capturar el arranque simulado de Codex, Claude Code, Pi y OpenCode en `tests/test_sessions.py` y comprobar directorio, permisos de F9, un único mensaje con las referencias y el argumento nativo de imagen solo para Codex.
- [x] 2.2 Conectar el envío en `panel/app.py` con la apertura de una sesión independiente. Simular una doble confirmación y comprobar un solo arranque, sin preparar ramas ni propuestas. Probar con Claude Code en F9 y Pi para sesiones libres y verificar que ambas preferencias se conservan.
- [x] 2.3 Integrar el registro, la identificación y la recuperación de la pestaña en `panel/agents.py`, `panel/workspace.py`, `panel/app.py` y `panel/recent.py`. Con SQLite temporal y tmux simulado, abrir dos informes distintos, alternar entre ellos, cerrar uno y recuperar el otro desde F3. Verificar que ninguno se vincula a una especificación creada en paralelo.
- [x] 2.4 Conservar el borrador ante errores. Simular una raíz inaccesible, un ejecutable ausente, un adjunto eliminado y un fallo de tmux. Verificar aviso localizado, texto y lista recuperables, ausencia de envíos parciales o sesiones fantasma y un único arranque correcto tras subsanar el fallo y reintentar.

## 3. Acceso desde el proyecto

- [x] 3.1 Añadir el botón junto a «＋ Sesión libre» en `panel/app.py` y ajustar `panel/style.tcss` y las traducciones. Probar con Textual la apertura por ratón y teclado sin PR ni cambio seleccionado, el foco inicial, la ruta y el agente visibles, y el retorno con Esc y Cancelar sin crear sesión. Verificar que en Inicio y en una pestaña libre «Resolver incidencia» queda inactivo y Ctrl+N conserva su función.
- [x] 3.2 Adaptar la barra y ampliar las comprobaciones de `tests/test_base.py` y `tests/test_connections.py`. Recorrer 160, 135, 118, 110, 96, 80, 64, 48 y 160 columnas en español e inglés con una rama larga y actualización pendiente. Comprobar que se pueden activar ambos botones y Conexiones sin solapamientos y que vuelven las etiquetas completas.
- [x] 3.3 Documentar en el README el botón, la raíz del proyecto, el agente de F9, los adjuntos y el alcance del diagnóstico. Contrastar las instrucciones con los controles de la interfaz y verificar que distinguen el envío de una incidencia de Ctrl+N, N y la revisión de conflictos de PR.

## 4. Comprobación integrada

- [x] 4.1 Añadir en `tests/test_incidencias.py` un recorrido con un repositorio temporal, un requisito de ejemplo, un cambio activo, una copia de trabajo distinta y un agente simulado. Enviar «Al guardar se cierra la ventana» con dos registros y una captura, retirar un registro y comprobar el contenido recibido, el directorio, la selección original y que `git status --porcelain` y la lista de worktrees permanecen iguales. Repetir sin catálogo y confirmar que no se genera OpenSpec.
- [x] 4.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_incidencias.py' -v` y `.venv/bin/python -m unittest discover -s tests -v`. Comprobar que pasan los recorridos con botón, Ctrl+S y Ctrl+Intro y que siguen pasando las pruebas de creación de propuestas, sesiones libres, adjuntos, Conexiones y conflictos de PR. Validar el delta con `openspec validate resolver-incidencias --strict`.
