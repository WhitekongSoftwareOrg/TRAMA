# Tareas

## 1. Filtro del catálogo

- [x] 1.1 Añadir Pendientes en `panel/app.py` y filtrar por el estado de fila. Probar en `tests/test_trama.py` con un proyecto temporal que solo aparecen las dos entradas pendientes, una sin plan y otra con 0/3, entre entradas de todos los estados. Verificar el orden y el contenido original de Todas, Cambios y Vigentes.
- [x] 1.2 Traducir el botón y el mensaje vacío en `panel/language.py` y adaptar los controles en `panel/style.tcss`. Probar con clic y teclado a 22, 28 y 79 columnas en ambos idiomas sin solapamientos ni pérdida del filtro.
- [x] 1.3 Documentar la pestaña en el README y comprobar que el ejemplo distingue un cambio pendiente de otro en curso con 0/3 tareas.

## 2. Actualización y navegación

- [x] 2.1 Actualizar lista y mapa al cambiar la actividad. Simular en la prueba dos cambios pendientes, iniciar el desarrollo del primero sin marcar tareas y verificar que la única celda abre el segundo sin detener la sesión del primero.
- [x] 2.2 Marcar en el proyecto temporal una tarea del segundo cambio y refrescar. Verificar que continúa activa la pestaña, aparece el aviso localizado y desaparecen las filas, cabeceras, separadores y celdas. Desmarcar la tarea y comprobar que reaparece la entrada.
- [x] 2.3 Ejecutar `python -m unittest discover -s tests -p 'test_trama.py'` con las dependencias del proyecto y verificar que pasan las pruebas nuevas y las de regresión del catálogo.
