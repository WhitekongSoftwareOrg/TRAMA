# Tasks

## 1. Seguimiento por especificación

- [ ] 1.1 Añadir en `sessions/alerts.rs` el seguimiento en memoria de preguntas, resultados y archivados en segundo plano. Probar con eventos simulados que dos turnos producen una marca y dos registros, y que un refresco o un aviso de la sesión visible no añade marcas.
- [ ] 1.2 Resolver proyecto, copia y entrada con datos temporales de dos proyectos homónimos, dos copias y dos archivados de fechas distintas. Comprobar que solo se marca el destino exacto y que las sesiones libres y asociaciones ambiguas quedan fuera.
- [ ] 1.3 Registrar la revisión hasta el evento capturado al activar la entrada. Probar con dos eventos de igual hora visible separados por el inicio de una apertura que el segundo sigue sin revisar tras completarla.

## 2. Apertura y navegación

- [ ] 2.1 Conectar la activación de la fila y del mapa en GPUI y terminal con la confirmación de visita. Probar clic e Intro y comprobar que el cursor, la selección automática, los errores y la cancelación ante un borrador conservan la marca.
- [ ] 2.2 Distinguir la activación del emergente y del escritorio de la del visor y F11. Probar con un documento disponible, una conversación activa y un cambio archivado sin sesión que cada vía abre su destino vigente y apaga únicamente la marca correspondiente.
- [ ] 2.3 Probar una pregunta abierta desde el visor y abandonada sin responder. Verificar que la marca se apaga, la campana recupera la pregunta, F11 la prioriza y el historial conserva una sola emisión.

## 3. Presentación y comprobación conjunta

- [ ] 3.1 Incorporar el resaltado y el símbolo a las filas accesibles de Actividad en GPUI y terminal. Verificar en español e inglés, con ancho reducido, la distinción de selección, cursor, actividad y novedad sin depender del color, y la descripción accesible en GPUI.
- [ ] 3.2 Probar con 101 entradas temporales que buscar, paginar, ocultar y volver a mostrar una fila conserva su marca sin alterar orden, mapa ni navegación. Comprobar que una entrada inaccesible deja de iluminarse.
- [ ] 3.3 Documentar en el apartado de avisos del README cuándo aparece y se apaga la marca. Contrastar el ejemplo con la apertura directa y la entrada al agente desde la campana.
- [ ] 3.4 Ejecutar `cargo test -p trama` y `cargo test -p trama --no-default-features`. En un perfil temporal con A, B y C, editar A, simular una pregunta de B y un resultado de C, dejar caducar los avisos y cerrar la campana con Esc. Verificar que A conserva el borrador, que al entrar al agente de B solo queda C iluminada y que abrir C apaga la última marca. Repetir en ambos modos.
