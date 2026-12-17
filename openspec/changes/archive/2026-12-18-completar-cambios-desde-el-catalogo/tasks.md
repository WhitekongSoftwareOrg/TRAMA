# Tareas de cierre manual

## 1. Disponibilidad del botón

- [x] 1.1 Reutilizar el recuento de `panel/specs.py` y probar con planes temporales completos, parciales, ausentes, vacíos, ilegibles y con casillas de ejemplo en código.
- [x] 1.2 Añadir el botón localizado al detalle en `panel/app.py` y comprobar en `tests/test_trama.py` la secuencia 2/3 → 3/3 → 2/3 en ambos idiomas y su ocultación en borradores, archivos, vigentes y vistas de solo lectura.

## 2. Cierre con OpenSpec

- [x] 2.1 Fijar la raíz y el cambio al pulsar, bloquear activaciones repetidas y releer el plan. Simular una tarea reabierta, un cambio de selección y un doble clic para verificar que solo se cierre el cambio autorizado una vez si sigue completo.
- [x] 2.2 Validar en modo estricto y ensayar la combinación en un proyecto temporal. Probar que un delta conflictivo, la ausencia de deltas o una edición concurrente detengan el proceso antes de escribir y que se limpie el ensayo.
- [x] 2.3 Ejecutar el archivado con sincronización en segundo plano y refrescar el catálogo. Simular una CLI ausente y un fallo de archivado para verificar el diagnóstico y la ausencia de mensajes de éxito.
- [x] 2.4 Documentar en el README el cierre de un cambio importado y comprobar que el ejemplo distingue «En revisión», «Hecha» y «Vigentes».

## 3. Comprobación integrada

- [x] 3.1 En un proyecto temporal sin rama propia ni agente, importar un cambio 3/3 que añada una capacidad y modifique otra. Completarlo desde el detalle y comprobar antes y después de reabrir que aparece «Hecha», ambas capacidades están vigentes y se conservan los escenarios ajenos y un segundo cambio activo.
- [x] 3.2 Ejecutar `uv run python -m unittest discover -s tests -p 'test_trama.py'` y comprobar que pasan las pruebas del catálogo sin modificar el OpenSpec del proyecto real.
