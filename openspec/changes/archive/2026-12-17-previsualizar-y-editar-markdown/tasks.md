# Tareas de previsualización y edición de Markdown

## 1. Lectura y selección del archivo

- [x] 1.1 Mantener la previsualización como vista inicial en `panel/app.py` y `panel/widgets.py`. Probar en `tests/test_trama.py` con una propuesta temporal que contenga `# Reservas`, una lista con `**Fecha**` y código con sangría. Comprobar el formato al abrir, al navegar con las flechas y al volver con F2.
- [x] 1.2 Definir en `panel/specs.py` qué documentos admiten edición directa. Probar con un cambio activo, una capacidad vigente anidada, un archivo protegido, un cambio archivado, una entrada sin documento y un clon sin copia local. Solo los dos primeros ejemplos deben permitir editar.
- [x] 1.3 Leer la fuente completa para edición y registrar su versión y ubicación. Verificar con archivos temporales que se distingue un archivo vacío de un error de lectura y se obtiene una última línea situada después de 500 000 caracteres.

## 2. Guardado en la copia de trabajo

- [x] 2.1 Implementar el guardado explícito mediante reemplazo atómico. Probar con dos copias temporales de la misma propuesta que corregir la primera línea conserva el resto del documento largo, los finales de línea, los permisos y la otra copia.
- [x] 2.2 Comprobar de nuevo la ruta, la copia, los permisos y la versión antes de guardar. Simular modificación externa, eliminación, desvío de la ruta fuera de la copia y fallo de escritura. Verificar que se devuelve un error sin sobrescribir ni recrear el destino y sin dejar temporales.

## 3. Editor integrado

- [x] 3.1 Añadir «Editar» junto a «Copiar» y un editor multilínea con la ruta visible, «Guardar» y «Cancelar». Ajustar `panel/style.tcss` y `panel/language.py`. Comprobar con el piloto de Textual en español e inglés, a 120 × 34 y 80 × 24, que los controles son accesibles por ratón y teclado.
- [x] 3.2 Aislar el foco del editor de los atajos globales y de las terminales. Probar en `tests/test_clipboard.py` que «Copiar» conserva los marcadores desde la vista previa y que escribir «m», pulsar Intro y pegar varias líneas solo modifica el borrador. Comprobar que M desde el lector mantiene la acción asistida.
- [x] 3.3 Conectar el guardado y la cancelación al lector. Verificar que guardar `# Butacas` actualiza el título, que descartar una segunda corrección conserva «Butacas» y que ambas acciones vuelven al mismo documento incluso si cambia su posición en la lista.
- [x] 3.4 Proteger los cambios pendientes al navegar, cerrar o salir. Simular un refresco, una escritura externa y un fallo de guardado y verificar que se conserva el texto para copiarlo, se explica el error en el idioma activo y se puede descartar para leer la versión en disco.
- [x] 3.5 Actualizar `docs/manual.md` y el recorrido de primera especificación del README. Comprobar que explican la diferencia entre «Editar» y «Modificar», el destino de las correcciones en Vigentes y los casos de solo lectura.

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` con proyectos de prueba aislados. Verificar que pasan las pruebas del editor, la navegación, el portapapeles, la lectura desde Git y el progreso de tareas, sin modificar los documentos reales del proyecto.
