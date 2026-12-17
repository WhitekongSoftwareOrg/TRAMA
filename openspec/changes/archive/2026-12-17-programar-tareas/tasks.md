# Tareas de implementación y verificación

## 1. Registro y calendario

- [x] 1.1 Añadir las tablas de tareas e intentos al almacén de Trama. En `tests/test_jobs.py`, abrir dos veces una base temporal con un proyecto y una sesión y comprobar que conserva los datos y el identificador de cada Job.
- [x] 1.2 Implementar el alta común para las dos modalidades y probar con un directorio temporal, agentes simulados y reloj fijo que las entradas válidas conservan el instante UTC y los errores de encargo, destino, agente, zona, fecha o intervalo dejan la lista intacta.
- [x] 1.3 Calcular vencimientos desde la fecha inicial y probar la serie de las 10:00, 10:15 y 10:30 UTC, un cambio de hora local y la recuperación a las 10:37 con próximo turno a las 10:45.

## 2. Ejecución local

- [x] 2.1 Reservar cada intento de forma atómica. Con dos conexiones al mismo almacén temporal comprobar que no se adelanta ni duplica una ejecución única y que un intento activo hasta las 10:18 omite el turno de las 10:15.
- [x] 2.2 Incorporar la ejecución desatendida de los agentes compatibles y registrar su resultado. Verificar con ejecutables simulados el directorio, el encargo literal, la ausencia de permisos interactivos adicionales y el diagnóstico si el cliente falla o desaparece el destino.
- [x] 2.3 Iniciar o recuperar el planificador en tmux al registrar tareas y al reabrir Trama. Probar con un servidor aislado que F10 conserva la ejecución, un fallo de arranque impide confirmar el alta y un reinicio recupera los vencimientos pendientes sin repetir intentos reservados.
- [x] 2.4 Documentar en `docs/manual.md` las condiciones de ejecución con el panel cerrado. Contrastar el ejemplo de interrupción con la prueba de las 10:37 y comprobar que distingue el último resultado del próximo vencimiento.

## 3. Vías de programación para agentes

- [x] 3.1 Incorporar `trama jobs create` antes del arranque gráfico y probar por entrada estándar ambas modalidades, la respuesta JSON, los códigos de salida y la ausencia de cambios ante errores.
- [x] 3.2 Exponer `schedule_job` mediante `trama mcp` por stdio. Probar con un cliente local la detección de la herramienta y los mismos casos de alta y rechazo que en la CLI, sin abrir conexiones de red ni mezclar mensajes de instalación con el protocolo.
- [x] 3.3 Distribuir la skill de programación en el clon y en la instalación de usuario. Documentar las tres vías en el README y reproducir los ejemplos en una carpeta temporal con un agente simulado, comprobando una sola fila por alta y la coincidencia del identificador devuelto.

## 4. Pestaña y conversación

- [x] 4.1 Integrar la pestaña global en Workspace con Alt+J y un acceso pulsable. Ampliar `tests/test_workspace.py` para comprobar desde Inicio, proyecto y sesión libre la reutilización de la pestaña, la selección previa, Ctrl+T y el acceso a Conexiones a 48 y 120 columnas.
- [x] 4.2 Mostrar el listado actualizado y la búsqueda por nombre o identificador en español e inglés. Verificar con Textual los estados vacío y sin coincidencias, el filtro «PRUE», su conservación entre pestañas y las transiciones de una tarea única y otra periódica tras un fallo.
- [x] 4.3 Conectar «Programar tarea» con el agente de F9 y el mensaje inicial localizado. Probar con Codex y Claude Code simulados la apertura directa, la espera, la salida con datos incompletos, el alta tras completar el encargo y el error de agente ausente sin alterar Ctrl+N.
- [x] 4.4 Añadir al manual un recorrido desde Inicio hasta la consulta de una tarea periódica. Verificar que se puede seguir por teclado y ratón en los dos idiomas y que cerrar la conversación conserva la tarea.

## 5. Comprobación integrada

- [x] 5.1 Ejecutar `TRAMA_TEST_TMUX=1 .venv/bin/python -m unittest discover -s tests -p 'test_jobs*.py' -v` con pruebas que aíslen el directorio de datos, el servidor tmux y los agentes. Comprobar que «Revisar pruebas» se ejecuta una vez y «Generar informe» cada 15 minutos según el reloj simulado, sin procesos de prueba al terminar.
- [x] 5.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y `openspec validate programar-tareas --strict`. Comprobar que no hay fallos de regresión ni de validación.
