# Tareas de borrado de especificaciones

## 1. Destino y borrado local

- [x] 1.1 Resolver el destino por tipo y copia en `panel/specs.py`. Probar en directorios temporales que se excluyen archivados, borradores sin carpeta, entradas de HEAD, enlaces y rutas protegidas.
- [x] 1.2 Capturar y comprobar la identidad y el contenido antes de eliminar. Añadir pruebas que cambien un delta, añadan un archivo oculto, sustituyan una ruta o retiren permisos tras el aviso y comprueben que se detiene el borrado.
- [x] 1.3 Implementar ambas operaciones y probar con dos copias temporales que desaparece el cambio completo o solo el archivo vigente, preservando homónimos, capacidades hijas, archivos auxiliares y la otra copia.

## 2. Confirmación y catálogo

- [x] 2.1 Añadir el botón y el diálogo localizado en Textual. Verificar en `tests/test_trama.py` con teclado y ratón en español e inglés que se identifica la entrada abierta aunque el cursor esté en otra, y que cancelar o pulsar Esc deja intactos los datos.
- [x] 2.2 Coordinar el borrado entre pestañas. Simular una edición pendiente, actividad del agente, un cierre y una doble confirmación para verificar los bloqueos y que se ejecuta como máximo una eliminación.
- [x] 2.3 Refrescar lista, lector y mapa tras éxito o fallo. Probar en un catálogo temporal la última coincidencia, la fila 101, la persistencia al reabrir y un error de E/S sin falso aviso de éxito.
- [x] 2.4 Documentar «Borrar» en el README y comprobar con un proyecto temporal que la guía distingue los dos destinos, el efecto sobre archivos sin seguimiento y la cancelación.

## 3. Verificación integrada

- [x] 3.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_trama.py' -v` y comprobar que pasan los casos de borrado y las regresiones de edición, navegación y cierre.
