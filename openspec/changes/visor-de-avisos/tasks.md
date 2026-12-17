# Tasks

## 1. Registro y pendientes

- [ ] 1.1 Registrar en `panel/activity.py` una entrada por emisión con identidad, fecha, tipo y origen. Comprobar en `tests/test_activity.py` con reloj simulado que dos turnos a la misma hora producen dos filas y los sondeos repetidos de una pregunta o archivado producen solo una por evento.
- [ ] 1.2 Separar las entradas del visor de los pendientes de F11. Probar con dos sesiones simuladas que la pregunta tiene prioridad, reaparece al salir sin responder y consultar un resultado conserva su fila.
- [ ] 1.3 Recuperar los metadatos de un archivado sin terminal viva desde el almacén temporal. Verificar que se identifica el cambio correcto sin incluir contenido de la conversación y que una nueva instancia inicia el visor vacío.

## 2. Campana y consulta

- [ ] 2.1 Sustituir el botón de la barra de pestañas por la campana en el pie en `panel/app.py` y `panel/style.tcss`. Adaptar las pruebas del botón anterior y comprobar en Inicio, proyecto y sesión libre a 70×24 y 140×36 que se ve la campana sin pendientes y que muestra el total y la señal azul al recibir una pregunta.
- [ ] 2.2 Crear el visor con lista desplazable, fecha, tipo y origen. Comprobar con el piloto de Textual la apertura por clic y teclado, el estado vacío, el orden inverso de emisión, el desplazamiento y la restauración del foco y los pendientes al cancelar con Esc.
- [ ] 2.3 Añadir el filtro por palabras y la selección por identidad. Probar «LUMBRE sesion» con los proyectos temporales Lumbre y Faro y cambios llamados «sesión», una consulta sin coincidencias, el borrado del filtro y la llegada de un aviso mientras se recorre la lista.
- [ ] 2.4 Traducir controles, ayudas y estados en `panel/language.py` y describir la campana en `README.md` y `docs/manual.md`. Verificar ambas lenguas y que las instrucciones distinguen la búsqueda de avisos de F3 y el salto directo de F11.

## 3. Navegación desde las filas

- [ ] 3.1 Resolver la sesión, proyecto y cambio de la fila por identidad al hacer clic o pulsar Intro. Probar con dos proyectos de títulos coincidentes que se reutiliza la pestaña correcta, F2 abre su documento y la pregunta del otro proyecto sigue pendiente.
- [ ] 3.2 Cubrir sesiones libres, asociaciones tardías, cambios archivados y destinos perdidos. Verificar con tmux simulado que se recupera la conversación o el documento disponible y que, si faltan ambos, aparece una advertencia traducida sin cambiar de contexto ni iniciar procesos.

## 4. Notificaciones activables

- [ ] 4.1 Vincular cada mensaje emergente de agente a su aviso. Probar el clic sobre dos avisos simultáneos de creación y desarrollo, la lectura directa del cambio correcto y el regreso con Retomar. Verificar que el clic no envía teclas a tmux.
- [ ] 4.2 Conservar la presentación y la caducidad de seis segundos del aviso interno. Comprobar con tiempo simulado que al caducar se mantiene el foco y queda una entrada consultable, sin alterar los mensajes ajenos a los agentes.
- [ ] 4.3 Admitir acciones de escritorio cuando estén disponibles. Simular activaciones fuera de orden, ausencia de soporte y cierre de Trama. Verificar el destino, la entrega de avisos sucesivos sin bloqueo y la ausencia de sonidos duplicados o datos del chat.
- [ ] 4.4 Actualizar `docs/manual.md` con los destinos del clic y las condiciones del escritorio. Revisar que explique cómo recuperar un mensaje caducado durante la misma ejecución.

## 5. Comprobación integrada

- [ ] 5.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_activity.py' -v` con almacén y proyectos en directorios temporales, agentes y escritorio simulados. Confirmar que pasan los casos de actividad y navegación sin usar sesiones personales.
- [ ] 5.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y `openspec validate visor-de-avisos --strict`. Comprobar que no hay fallos de regresión ni errores de validación.
