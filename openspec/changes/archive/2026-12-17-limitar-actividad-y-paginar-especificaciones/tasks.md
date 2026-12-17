# Tasks

## 1. Lista de especificaciones

- [x] 1.1 Preparar en `tests/test_trama.py` proyectos y bases de datos temporales con sesiones simuladas y nombres numerados de tres dígitos. Comprobar el orden esperado de cambios activos, archivados y vigentes en cada filtro antes de paginar.
- [x] 1.2 En `panel/app.py`, calcular la página desde la selección y generar hasta 100 filas de datos. Probar con 0, 1, 99, 100, 101, 200 y 201 entradas que al concatenar las páginas se recuperan exactamente las claves en su orden original.
- [x] 1.3 Incorporar las acciones de página a la lista y sus traducciones en `panel/language.py`. Verificar con teclado y ratón en español e inglés que la entrada 99 no anticipa la paginación, que tras la 100 solo aparece «Siguiente» si hay más entradas y que al retroceder desde la 101 se selecciona la 100.
- [x] 1.4 Ajustar la selección y los indicadores de actividad a las filas de cada página. Probar que una inserción que mueve la selección de la posición 100 a la 101 conserva la clave y el documento, que eliminar la última página deja una selección válida y que cambiar de filtro vuelve al primer resultado.

## 2. Mapa de actividad

- [x] 2.1 Delimitar el mapa en `panel/app.py` y `panel/style.tcss`. Probar con diez columnas y 40, 50 y 51 entradas que ocupa cuatro, cinco y cinco filas respectivamente y que solo el último caso permite desplazamiento interno.
- [x] 2.2 Adaptar el cálculo de las celdas de `panel/widgets.py` al ancho útil y al desplazamiento. Comprobar con teclado y rueda que se alcanza la última fila sin mover el progreso, que los refrescos mantienen la posición y que al ampliar el panel desaparece el desplazamiento cuando todo cabe.
- [x] 2.3 Sincronizar la selección por clave en ambos sentidos. Añadir una prueba que pulse la celda 137 tras desplazar el mapa, compruebe la especificación 37 de la segunda página y su progreso, y luego seleccione otra entrada desde la lista y compruebe su marca visible en el mapa.

## 3. Verificación conjunta

- [x] 3.1 Con el proyecto temporal de 201 entradas, comprobar en Textual a 120 × 34 y 70 × 24 que F2 y F4 dan acceso a ambas vistas y que al volver de otra pestaña se recuperan el filtro, la página, el documento y la selección.
- [x] 3.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` desde la raíz y comprobar que pasan los escenarios nuevos y las pruebas existentes de navegación, avisos y lectura sin copia de trabajo.
