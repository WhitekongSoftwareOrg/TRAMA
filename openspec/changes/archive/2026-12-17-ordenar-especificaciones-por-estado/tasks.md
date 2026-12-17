# Tasks

## 1. Comprobaciones de Git

- [x] 1.1 Separar en `panel/repository.py` el cálculo de integración en una referencia del indicador de `main`. Probar en `tests/test_reviews.py` con un repositorio temporal donde `main` y `develop` difieran, incluida una fusión con cambio de hash y ediciones posteriores.
- [x] 1.2 Identificar el trabajo pendiente de subir al destino GitHub. Simular en `tests/test_git.py` ramas sin publicar, adelantadas, modificadas, sincronizadas y solo atrasadas. Verificar que la falta de datos o de destino GitHub no concede prioridad.
- [x] 1.3 Incorporar los resultados a la actualización en segundo plano de `panel/git_ui.py`. Probar en `tests/test_base.py` las bases local, remota y por seguimiento de `HEAD`, y comprobar que una respuesta tardía de otra base se descarta.

## 2. Orden y navegación en Todas

- [x] 2.1 Aplicar en `panel/app.py` las tres prioridades solo en «Todas». Reproducir el catálogo mixto del delta en `tests/test_trama.py` y comprobar el orden B, D, G, A, C, E, F, sin duplicados y con los filtros «Cambios» y «Vigentes» intactos.
- [x] 2.2 Mantener la selección por identidad al cambiar de posición. Simular una subida confirmada con la lista enfocada y verificar en `tests/test_trama.py` la fila resaltada, el documento y la navegación por la celda correspondiente del mapa.
- [x] 2.3 Documentar en `README.md` el orden de «Todas». Revisar que el ejemplo distinga una rama ya publicada fuera de la base de otra aún pendiente de integración y subida.

## 3. Verificación conjunta

- [x] 3.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` desde la raíz con las dependencias instaladas. Comprobar que pasan los casos nuevos y los existentes de catálogo, lectura sin checkout, progreso e integración en `main`, usando repositorios temporales y respuestas de GitHub simuladas.
