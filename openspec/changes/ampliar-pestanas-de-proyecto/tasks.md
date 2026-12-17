# Tasks

## 1. Forma y distribución de la barra

- [ ] 1.1 Ajustar `#tab-line` y `#tabstrip` en `panel/style.tcss` y revisar su distribución en `panel/app.py`. Comprobar con `run_test` a 80 × 24 que las tres filas dejan visibles el selector, el pie y, al abrir un proyecto, el documento.
- [ ] 1.2 Dibujar los contornos en `TabStrip.draw` y reservar espacio para indicador, nombre y cierre. Añadir a `tests/test_workspace.py` una prueba con dos proyectos temporales y el mismo indicador que compruebe que la base abierta y el acento pasan a la pestaña seleccionada.
- [ ] 1.3 Recalcular las posiciones en celdas al cambiar de ancho o aparecer un aviso. Probar con seis proyectos temporales de nombres largos, uno con caracteres de doble ancho, y un aviso simulado. Pasar de 148 × 38 a 80 × 24 y volver, comprobando que siguen visibles la pestaña activa, su indicador, la × y los controles vecinos sin solaparse.

## 2. Selección y cierre

- [ ] 2.1 Usar en `TabStrip.on_click` las posiciones del dibujo y la fila pulsada. Probar con el piloto de Textual los bordes, el nombre, el indicador, el relleno, los laterales contiguos y el espacio libre. Verificar el proyecto seleccionado y que se mantienen el orden y el número de pestañas.
- [ ] 2.2 Limitar el cierre izquierdo a las tres celdas del control ` × ` en la fila central y mantener el cierre con el botón central. Probar cada celda de cierre y las situadas encima y debajo antes y después de redimensionar. Comprobar que solo se cierra la pestaña prevista y que las otras dos filas permiten seleccionarla.
- [ ] 2.3 Actualizar «Pestañas y paneles» en `docs/manual.md` y contrastar las instrucciones de selección y cierre con la prueba de las tres filas.

## 3. Pestañas de los paneles

- [ ] 3.1 Definir en `panel/style.tcss` el estilo común para las opciones de vista. Verificar con el piloto de Textual que el foco y el puntero se distinguen de la selección, que solo la activa tiene la base abierta y que Copiar, Pegar y Recargar conservan su aspecto de acciones.
- [ ] 3.2 Adaptar el catálogo en `panel/app.py`. En `tests/test_trama.py`, usar un cambio activo, uno archivado y una especificación vigente en una carpeta temporal. Comprobar la lista y el mapa al pulsar Todas, Cambios y Vigentes y sus variantes compactas a 22 columnas.
- [ ] 3.3 Sustituir el conmutador de Archivos en `panel/app.py` y `panel/workspace.py` por Rama y Proyecto. Adaptar la prueba de `#tree-root` en `tests/test_workspace.py` para comprobar ambas raíces, la pulsación repetida en Proyecto y Rama deshabilitada sin copia. Simular la apertura externa y verificar que cambiar de raíz no la invoca.
- [ ] 3.4 Aplicar el estilo a Desarrollo y Todos y sincronizar la selección con `panel/services.py`. En `tests/test_sessions.py`, simular los puertos 22, 3000 y 5173 y un contenedor. Verificar que solo Todos muestra el 22 y que el contenedor sigue visible en ambas vistas.
- [ ] 3.5 Adaptar Rama completa y Sin commit en `panel/diffs.py`. En `tests/test_workspace.py`, usar un repositorio temporal con un archivo confirmado y otro pendiente para comprobar ambas listas y la selección tras recargar. Verificar también el alcance y la opción deshabilitada sin rama.
- [ ] 3.6 Ajustar las etiquetas compactas en ambos idiomas en `panel/language.py` y la distribución de los paneles. Probar los anchos mínimos de Archivos (17), Servicios (22) y catálogo (22) y comprobar que las opciones se distinguen, muestran su nombre completo al pasar el puntero y dejan accesibles las acciones vecinas.
- [ ] 3.7 Documentar los cuatro grupos internos en `docs/manual.md`. Contrastar sus etiquetas, estados deshabilitados y acciones con las pruebas de cada panel.

## 4. Comprobación integrada

- [ ] 4.1 Con datos temporales de `LocalProject`, alternar entre dos proyectos con rueda, flechas y Ctrl+Re Pág o Ctrl+Av Pág. Verificar que se recuperan el documento y el filtro anteriores, que ＋ y Ctrl+T permiten elegir un proyecto abierto sin duplicarlo y que Ctrl+W cierra la pestaña activa.
- [ ] 4.2 En español e inglés, pasar de 148 × 38 a 80 × 24 y volver. En cada grupo interno, comparar la activación por teclado con clics en las tres filas, laterales y relleno. Confirmar que la selección coincide con el contenido sin activar acciones vecinas ni cerrar proyectos.
- [ ] 4.3 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y repetir con `TRAMA_TEST_TMUX=1` para incluir sesiones temporales y agentes simulados. Confirmar que pasan las pruebas de los cinco grupos, avisos y sesiones libres sin usar proyectos ni sesiones personales.
