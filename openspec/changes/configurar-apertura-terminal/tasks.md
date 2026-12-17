# Tasks

## 1. Preferencia de apertura

- [ ] 1.1 Añadir el modo de apertura a `Preferences` en `panel/preferences.py`. Probar en `tests/test_workspace.py` con un directorio temporal que una configuración nueva, anterior o con un valor desconocido usa la vista central y conserva los demás valores válidos.
- [ ] 1.2 Incorporar el selector en F9 y sus traducciones en `panel/language.py`. Comprobar con Textual en ambos idiomas que Guardar persiste la elección al reiniciar y que Cancelar y Esc dejan intacta la anterior.
- [ ] 1.3 Documentar la preferencia en `docs/manual.md` y contrastar los nombres, el valor inicial y el alcance para todos los proyectos con el formulario.

## 2. Presentación y control de la shell

- [ ] 2.1 Separar en `panel/app.py` la búsqueda o creación de la shell de su presentación. Cubrir en `tests/test_sessions.py` la apertura central con F5 y el botón Terminal, la raíz inicial con un worktree seleccionado y la reutilización del proceso.
- [ ] 2.2 Integrar una segunda consola y el control Ocultar en la columna central mediante `panel/app.py`, `panel/style.tcss` y las traducciones. Verificar que se despliega hacia arriba desde el borde inferior, recibe el foco y mantiene visible el documento o agente a 128 × 32 y 80 × 24.
- [ ] 2.3 Gestionar el refresco, el foco y la salida de la shell. Probar que F5 desde arriba enfoca el panel, que F5 desde la shell u Ocultar recuperan la posición de lectura y que solo tras terminar con `exit` se inicia otra shell.
- [ ] 2.4 Adaptar el envío de entradas y `panel/clipboard.py` a la consola de destino. Probar en `tests/test_clipboard.py` con dos sesiones simuladas la escritura, Ctrl+C con y sin selección, Ctrl+V y el descarte de un pegado pendiente al cambiar de proyecto.
- [ ] 2.5 Actualizar la referencia de F5 en `README.md` y el recorrido de apertura, ocultación y salida en `docs/manual.md`. Reproducir ambos modos con teclado y ratón siguiendo el texto.

## 3. Recuperación e integración

- [ ] 3.1 Integrar F3 y el cambio de pestaña en `panel/recent.py` y `panel/workspace.py`. Probar con dos proyectos temporales que cada shell vuelve a su proyecto, que la inferior conserva la conversación superior y que Ctrl+N sigue creando una sesión libre independiente. Documentar la recuperación desde F3 en el manual.
- [ ] 3.2 Ampliar `tests/test_sessions.py` con tmux aislado, HOME temporal y un agente simulado. Registrar `pwd` y `echo $$`, entrar en una subcarpeta y generar salida con el panel oculto. Comprobar al reabrir la salida y el mismo proceso y directorio. Guardar el otro modo con la shell visible y verificar que cambia de vista en la siguiente apertura sin duplicarse.
- [ ] 3.3 Ejecutar desde la raíz `.venv/bin/python -m unittest discover -s tests -v` y `TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -v`. Confirmar que pasan las pruebas, que la segunda ejecución incluye las de tmux y que se eliminan únicamente las sesiones temporales de prueba.
