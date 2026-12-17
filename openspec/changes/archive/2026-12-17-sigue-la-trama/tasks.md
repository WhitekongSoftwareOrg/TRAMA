# Tasks

## 1. Datos del cambio y de la rama

- [x] 1.1 Capturar en `panel/repository.py` el nombre de la referencia inicial y conservarlo en el almacén local de `panel/agents.py`. Probar en `tests/test_git.py` una base local, una remota, seguimiento de HEAD y un registro antiguo tras reiniciar y cambiar el selector.
- [x] 1.2 Derivar el hito de desarrollo y los puntos de tarea a partir de la selección, la ejecución asociada y `Spec.tasks`. Cubrir en `tests/test_trama.py` planificación, desarrollo sin casillas marcadas, avance parcial, revisión, archivo, ejemplos de código y planes vacíos o inaccesibles.
- [x] 1.3 Compartir los datos de publicación con la etiqueta Git. Probar con un repositorio temporal y un remoto local en `tests/test_git.py` la ausencia de remoto o rama publicada, la coincidencia de commits, los cambios sin enviar, la divergencia y el fallo de acceso.

## 2. Solicitud e integración

- [x] 2.1 Incorporar en `panel/pulls.py` una consulta de solo lectura y conservar en SQLite la asociación verificada al repositorio, rama y destino. Simular GitHub y GitLab en `tests/test_reviews.py` y comprobar solicitudes abiertas, cerradas, fusionadas, ambiguas y sin API, sin crear solicitudes durante la consulta.
- [x] 2.2 Comunicar al panel los resultados del diálogo existente y distinguir subida, enlace web y solicitud confirmada. Comprobar con dobles de prueba que cancelar conserva la base prevista y que una solicitud creada o reutilizada hacia `main` conserva `develop` como origen al reabrir el cambio.
- [x] 2.3 Calcular la integración de la versión actual. Verificar con Git temporal y respuestas simuladas que la punta inicial compartida, el archivado y una PR cerrada no bastan, que la inclusión de commits o una fusión confirmada por squash sí cuentan y que un cambio posterior invalida la marca.
- [x] 2.4 Actualizar las consultas en segundo plano desde `panel/git_ui.py`. Simular retrasos y errores para comprobar que la lectura sigue disponible, que los redibujados no multiplican consultas y que una respuesta anterior no modifica otro cambio.

## 3. Panel y navegación

- [x] 3.1 Añadir el gráfico entre la leyenda y el resumen en `panel/app.py`, con estilos y traducciones en `panel/style.tcss` y `panel/language.py`. Verificar con Textual en ambos idiomas el orden, la selección por mapa y lista, el ocultamiento sin cambio y el acceso con F4 a 70 × 24.
- [x] 3.2 Hacer direccionables las filas inferiores y enlazar los títulos por clic e Intro. Probar en `tests/test_trama.py` dos títulos idénticos, uno largo, una inserción y un cambio de ancho. Comprobar la fila visible, el foco, las casillas y la continuidad del documento y la sesión.
- [x] 3.3 Conectar el punto de PR a la revisión compartida y al enlace de la solicitud confirmada. Ampliar `tests/test_reviews.py` para comprobar los dos accesos, la cancelación sin envío, la confirmación única, la reutilización y las restricciones sin rama o en solo lectura.
- [x] 3.4 Documentar en `docs/manual.md` el recorrido de F4, el salto a una tarea y la diferencia entre archivo, publicación e integración. Verificar las etiquetas con el ejemplo `reservar-butacas` del diseño.

## 4. Comprobación integrada

- [x] 4.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y repetir con `TRAMA_TEST_TMUX=1` usando sesiones y repositorios temporales y proveedores simulados. Comprobar que ambas ejecuciones terminan sin fallos y que el recorrido de la propuesta de ejemplo se actualiza sin envíos a servicios reales.
- [x] 4.2 Ejecutar `openspec validate sigue-la-trama --strict` y comprobar que el único delta añade requisitos a `progreso` sin sustituir sus escenarios anteriores.
