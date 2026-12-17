# Tasks

## 1. Preferencia independiente

- [x] 1.1 Añadir `free_tool` a las preferencias locales en `panel/preferences.py`. Probar en `tests/test_workspace.py` con un directorio temporal que los ajustes antiguos se cargan sin elección libre y que guardar y recargar Pi conserva Codex en F9 y los permisos existentes.
- [x] 1.2 Resolver la preselección con el catálogo y la detección de agentes actuales. Simular instalaciones completas, parciales y vacías y comprobar en pruebas el orden de prioridad entre elección libre, F9 y primer agente disponible, sin escribir preferencias al consultar las opciones.

## 2. Diálogo de apertura

- [x] 2.1 Ampliar el diálogo de `panel/widgets.py`, sus estilos y traducciones para elegir agente y devolverlo junto con la ruta. Verificar en `tests/test_sessions.py` a 80 × 24, en español e inglés, que con teclado y ratón se pueden elegir ambas carpetas y solo los agentes instalados.
- [x] 2.2 Usar el diálogo desde el botón y Ctrl+N en `panel/app.py`. Probar desde Inicio, otra sesión libre y un proyecto con worktree que se ofrece la ruta correcta, que solo el proyecto permite cambiarla y que cambiar el agente o cancelar con Esc no crea procesos, pestañas ni registros.
- [x] 2.3 Tratar la ausencia de herramientas y la desaparición de la carpeta o del ejecutable. Simular los tres casos y comprobar el aviso traducido, la vista de origen intacta y la ausencia de arranques alternativos o cambios de preferencia.

## 3. Arranque y persistencia

- [x] 3.1 Pasar el agente confirmado al arranque y al registro de la sesión libre. Verificar con tmux simulado y SQLite temporal que se crea una sola pestaña con el agente correcto, la ruta confirmada, la clave de especificación vacía y los permisos vigentes.
- [x] 3.2 Guardar la elección tras abrir la nueva pestaña, también si se acepta el valor preseleccionado. Simular un fallo de arranque y otro de escritura para comprobar que el primero conserva la preferencia anterior y que el segundo avisa sin cerrar la sesión.
- [x] 3.3 Probar con dos proyectos temporales y agentes simulados que elegir Pi, reiniciar y abrir desde el segundo proyecto preselecciona Pi mientras las especificaciones usan Codex. Cambiar F9 a Claude Code y verificar que Pi sigue preseleccionado.
- [x] 3.4 Adaptar las pruebas de permisos y recuperación en `tests/test_sessions.py` y `tests/test_history.py`. Verificar que tras elegir OpenCode, restaurar una pestaña de Pi o reanudarla con F3 conserva Pi en esa conversación y OpenCode en el selector.
- [x] 3.5 Actualizar «Agentes en paralelo» en `README.md` y «Terminal y sesiones libres» en `docs/manual.md`. Comprobar que ambos describen la confirmación desde cada origen, la cancelación y el ejemplo de Codex en F9 con Pi para sesiones libres.

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y `TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -p 'test_sessions.py' -v` con los datos temporales, agentes simulados y sockets aislados de las pruebas. Comprobar que ambas ejecuciones terminan sin fallos y que la segunda ejecuta los casos de tmux.
- [x] 4.2 Ejecutar `openspec validate elegir-agente-sesiones-libres --strict` y comprobar que el delta de `sesiones` es válido.
