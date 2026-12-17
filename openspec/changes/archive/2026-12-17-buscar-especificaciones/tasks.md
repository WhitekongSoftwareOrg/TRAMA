# Tasks

## 1. Búsqueda en el catálogo

- [x] 1.1 Añadir en `panel/specs.py` la búsqueda literal por nombre visible y texto disponible. Probar en `tests/test_trama.py` con un catálogo temporal que «  PAGO  » devuelve exactamente `pago-movil`, `validar-pago`, `cobros` y `pedidos` en el caso de prioridad del delta.
- [x] 1.2 Cubrir con datos aislados la especificación vigente, la propuesta, el diseño, las tareas y los requisitos anidados. Verificar que «reserva previa» encuentra las cinco entradas del escenario y que un borrador sin documentos se encuentra por nombre.
- [x] 1.3 Reutilizar las lecturas entre refrescos y comprobar que editar un documento temporal actualiza las coincidencias. Ampliar la prueba de lectura desde HEAD para verificar que un documento disponible se encuentra sin restaurar archivos y que un aviso de contenido ausente queda excluido.

## 2. Integración en la lista de especificaciones

- [x] 2.1 Incorporar el campo en `panel/app.py`, sus estilos en `panel/style.tcss` y sus textos en `panel/language.py`. Probar con el piloto de Textual que se puede escribir por teclado sin activar atajos y que el campo y el aviso sin resultados se traducen al cambiar de idioma.
- [x] 2.2 Aplicar la consulta tras el filtro de categoría y conservarla por pestaña en `panel/workspace.py`. Verificar con dos proyectos temporales que «entrega» devuelve tres entradas en Todas, dos en Cambios y una en Vigentes, sin afectar a la otra pestaña.
- [x] 2.3 Sincronizar la selección por clave con el lector y el mapa. Probar que una selección visible se conserva, que al ocultarla se abre el primer resultado y que la segunda celda selecciona la segunda fila tras reordenar.
- [x] 2.4 Distinguir una búsqueda sin coincidencias de un catálogo vacío. Comprobar que desaparecen la selección anterior, su documento y las celdas, que se puede seguir escribiendo y que borrar la consulta o dejar solo espacios recupera el orden inicial del filtro.
- [x] 2.5 Documentar el buscador junto a los filtros en `README.md` y reproducir su ejemplo con el catálogo temporal de 1.1 para confirmar la prioridad por nombre.

## 3. Verificación conjunta

- [x] 3.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` desde la raíz y comprobar que pasan las pruebas del buscador y las de navegación, pestañas y lectura sin copia de trabajo.
