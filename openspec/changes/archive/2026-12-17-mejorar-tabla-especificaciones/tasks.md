# Tasks

## 1. Composición de la tabla

- [x] 1.1 Separar la composición de filas de `render_specs` en `panel/app.py`. Añadir a `tests/test_trama.py` un catálogo temporal con «plano-de-sala» vigente y archivada y verificar que hay una fila por clave, títulos destacados, un separador entre ellas y 5/5 solo en la archivada.
- [x] 1.2 Implementar las disposiciones compacta y amplia según el ancho útil de `#specs`. Probar en Textual los paneles de 22 y 28 columnas y el paso de 75 a 76 celdas útiles con títulos que difieran al final. Verificar los sufijos visibles, la alineación de las cabeceras, las barras de 3/5 y 5/5 y la celda vacía sin tareas.
- [x] 1.3 Completar las traducciones en `panel/language.py` y los estilos locales en `panel/style.tcss`. Verificar en español e inglés que los campos caben sin desplazamiento horizontal y que un filtro vacío solo muestra su mensaje en el espacio de la tabla.
- [x] 1.4 Reutilizar las etiquetas de Git. Ampliar `tests/test_reviews.py` con datos simulados de una PR #8 en conflicto seguida de una entrada sin rama y comprobar en ambas disposiciones que cada dato permanece dentro de su fila, incluso con la primera archivada.

## 2. Interacción y actualización

- [x] 2.1 Diferenciar entrada abierta, cursor y puntero con los estilos del tema y marcas de forma distinta. Probar con tres filas en `tests/test_trama.py` que al bajar y pasar el puntero por la tercera se mantiene el documento inicial y que Intro activa la segunda.
- [x] 2.2 Vincular cada fila completa a su entrada. Probar con `run_test` el clic sobre el título, la última línea de Git y el mapa. Verificar que activan la misma clave y que las flechas recorren exactamente las entradas de cada filtro.
- [x] 2.3 Adaptar `animate_work` y el refresco al cambio de anchura. En `tests/test_activity.py`, calcular los clics según la posición renderizada y simular varios fotogramas durante el redimensionado. Verificar que solo cambia el indicador de la fila en actividad y se conservan el filtro, el cursor y la entrada abierta.
- [x] 2.4 Actualizar `docs/manual.md` con la lectura de la tabla y sus marcas. Contrastar las instrucciones con la navegación por teclado y ratón en los dos anchos del panel lateral y en la vista amplia.

## 3. Comprobación integrada

- [x] 3.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` con los datos temporales de las pruebas. Confirmar que pasan los casos de catálogo mixto, lectura desde HEAD, actividad, Git y navegación entre paneles. Repetir con `TRAMA_TEST_TMUX=1` para comprobar la selección entre agentes simulados.
- [x] 3.2 Revisar el catálogo temporal con un tema claro y otro oscuro, en español e inglés. Comparar las filas con los bocetos de `design.md` al arrastrar el separador y abrir la lista con F2. Confirmar que se reconocen los límites sin foco, que el cursor sigue visible y que el aviso de conflicto se lee completo.
