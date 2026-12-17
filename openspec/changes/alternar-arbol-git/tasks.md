# Tareas del árbol Git

## 1. Historial e integración

- [ ] 1.1 Obtener en panel/repository.py el grafo local resumido. Probar en tests/test_git.py dos ramas temporales con origen común y una fusión sin avance directo, comprobando la bifurcación y una sola unión.
- [ ] 1.2 Asociar las referencias al catálogo completo. Verificar con datos aislados una rama sin especificación, dos ramas en la misma punta y dos entradas homónimas con un solo vínculo.
- [ ] 1.3 Reutilizar la comparación con la base. Probar ascendencia, revisión publicada fuera de la base, squash confirmado, cambios posteriores y objetos ausentes con revisiones simuladas sin red.
- [ ] 1.4 Ejecutar la lectura en segundo plano y descartar resultados caducados. Simular respuestas invertidas de main y develop y verificar que prevalece la última base elegida.

## 2. Vista del catálogo

- [ ] 2.1 Incorporar el botón y la vista desplazable en el panel izquierdo. Comprobar con Textual en tests/test_trama.py que clic e Intro alternan las vistas, que los controles ocultos quedan inactivos y que se puede volver durante la carga.
- [ ] 2.2 Conservar el contexto por pestaña en panel/workspace.py. Probar dos proyectos temporales y una búsqueda con 102 coincidencias, verificando el retorno a la segunda página con cursor, mapa y documento originales. Repetir tras eliminar las dos últimas coincidencias y verificar el ajuste de página.
- [ ] 2.3 Localizar controles, estados y avisos y adaptar el dibujo a paneles estrechos. Probar nombres largos a 22 columnas en ambos idiomas y el retorno desde una carpeta sin Git, un repositorio vacío y un error de lectura.

## 3. Verificación conjunta

- [ ] 3.1 Abrir, recorrer y cerrar el árbol en un repositorio temporal con ediciones pendientes. Comparar antes y después HEAD, referencias, contenido del índice, archivos y lista de copias de trabajo para confirmar que no cambian.
- [ ] 3.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y comprobar que pasan las pruebas del árbol y las existentes de catálogo, navegación e integración en main.
