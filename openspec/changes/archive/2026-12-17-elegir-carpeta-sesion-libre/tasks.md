# Tareas

## 1. Selección de la carpeta

- [x] 1.1 Crear el diálogo en `panel/widgets.py` y traducir sus etiquetas en `panel/language.py`. Probar en `tests/test_sessions.py` que se ven las dos rutas temporales en español e inglés y que ratón y teclado devuelven el destino elegido.
- [x] 1.2 Conectar el botón superior y Ctrl+N a la misma decisión en `panel/app.py`. Verificar con el piloto de Textual que el selector aparece en cada solicitud desde un proyecto y que Esc conserva la selección, el número de pestañas y los registros sin invocar el arranque.
- [x] 1.3 Mantener la apertura directa sin proyecto activo. Probar desde Inicio y desde una sesión libre que se usa la instalación temporal aunque otra pestaña tenga un proyecto abierto.
- [x] 1.4 Actualizar las indicaciones sobre Ctrl+N en `README.md`. Comprobar que la guía de pestañas y el ejemplo de sesión independiente explican los dos destinos, Esc y el comportamiento sin proyecto.

## 2. Arranque y recuperación

- [x] 2.1 Pasar la carpeta seleccionada al arranque y al registro local en modo libre. Con dos proyectos temporales, una instalación de prueba y un worktree distinto, verificar que cada elección usa la ruta mostrada, el agente configurado y la clave vacía, sin alterar los proyectos registrados.
- [x] 2.2 Gestionar la pérdida de acceso al destino. Retirar una carpeta temporal entre la apertura del selector y la confirmación y comprobar que se muestra un error sin abrir otra pestaña ni intentar el destino alternativo.
- [x] 2.3 Adaptar `test_independent_sessions` en `tests/test_sessions.py` para abrir sesiones en ambos destinos con el ejecutable simulado y el servidor tmux aislado. Contrastar `pwd` con las rutas registradas, comprobar la ausencia de instrucciones OpenSpec y verificar que F5 recupera su shell y que ambas sesiones libres conservan sus identificadores tras F10 y la reapertura.

## 3. Verificación integrada

- [x] 3.1 Ejecutar desde la raíz `TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -p 'test_sessions.py' -v` con tmux disponible. Confirmar que todas las pruebas pasan y que se ejecuta `test_independent_sessions` sin omitirla.
