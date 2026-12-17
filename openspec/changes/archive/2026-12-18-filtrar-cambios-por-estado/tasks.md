# Tareas para filtrar Cambios

## 1. Determinar las coincidencias

- [x] 1.1 Exponer los recuentos de Git y calcular el trabajo por subir. Probar en tests/test_git.py con ramas temporales recién creadas, modificadas, sin publicar, adelantadas, atrasadas e integradas.
- [x] 1.2 Distinguir las consultas completas de PR de los fallos y respuestas obsoletas. Verificar en tests/test_reviews.py con un proveedor simulado que solo entra en Por crear PR una rama sincronizada con trabajo pendiente de integración y ausencia comprobada de solicitud.
- [x] 1.3 Compartir la detección de Trabajando con el indicador de la fila. Comprobar en tests/test_activity.py que una sesión activa con ediciones coincide también con Pendientes de subir y que las tareas sin terminar por sí solas no indican actividad.

## 2. Integrar las subpestañas

- [x] 2.1 Añadir los cuatro controles, estilos y traducciones en el panel. Probar en tests/test_trama.py la selección con clic y teclado en ambos idiomas a 22 y 76 columnas, la entrada en Todos y la ausencia de controles en Todas y Vigentes.
- [x] 2.2 Filtrar la lista y el mapa por las mismas claves y conservar el documento abierto por separado. Verificar con tres propuestas temporales que al desaparecer la segunda se puede activar la tercera desde la segunda celda y que el cursor sigue en su fila si continúa visible.
- [x] 2.3 Actualizar los resultados al recibir actividad o datos de Git. Simular el fin del último turno y comprobar el mensaje vacío, la continuidad de lectura y la recuperación de la marca en Todos. Verificar que cambiar de filtro no invoca acciones de publicación.
- [x] 2.4 Documentar en README.md las cuatro opciones y comprobar que el ejemplo distingue una rama pendiente de subir, una sincronizada sin PR y otra con PR abierta.

## 3. Comprobación integrada

- [x] 3.1 Ejecutar desde la raíz `.venv/bin/python -m unittest discover -s tests -v` con los datos temporales y proveedores simulados de las pruebas. Confirmar que pasan los escenarios nuevos y las pruebas previas de catálogo, actividad y Git.
