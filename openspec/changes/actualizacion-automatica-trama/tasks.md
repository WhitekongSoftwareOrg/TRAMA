# Tareas de actualización de Trama

## 1. Primera publicación en GitHub

- [x] 1.1 Preparar `trama-0.1.0.tar.gz` y su SHA-256 a partir de la versión de `pyproject.toml`. Comprobar el inventario del paquete y ejecutar `scripts/install.sh` desde la extracción en una cuenta Linux de prueba sin clon, verificando el arranque desde el comando y el escritorio.
- [ ] 1.2 Documentar el empaquetado y la instalación en el README. Crear y publicar la release estable `v0.1.0` en `WhitekongSoftwareOrg/TRAMA` con el paquete y su suma. Verificar que se puede descargar sin credenciales y que su suma y versión coinciden con las probadas.

## 2. Consulta y selección de versiones

- [x] 2.1 Incorporar el lector de releases oficiales y la comparación numérica. Probar en `tests/test_updates.py` con respuestas simuladas paginadas y desordenadas los saltos de `0.1.0` a `0.2.0` y `1.0.0`, la exclusión de `0.1.1` y la selección de `0.10.2` frente a `0.2.0`. Descartar en las pruebas borradores, preliminares, versiones inválidas y paquetes incompletos.
- [x] 2.2 Vincular la consulta a la primera vista interactiva de la instalación gestionada en `panel/app.py`. Con reloj simulado, verificar cero consultas a los 4,9 segundos, una a los 5 y ninguna más al cambiar de pestaña. Comprobar que un clon y un worktree de ejemplo no inician la consulta.
- [x] 2.3 Simular respuesta lenta, desconexión, límite de peticiones, respuesta ilegible, vencimiento del plazo y salida anticipada. Verificar con Textual que se puede escribir y salir sin esperar, que no hay avisos bloqueantes ni resultados tardíos y que la petición no contiene datos locales.

## 3. Instalación y recuperación

- [x] 3.1 Adaptar `scripts/install.sh` y el lanzador `trama` para preparar versiones separadas y conservar una entrada estable. Probar en un HOME temporal una instalación nueva y otra sobre la estructura de `0.1.0`, comprobando el marcador, el comando, la entrada de escritorio y la conservación de archivos ajenos.
- [x] 3.2 Implementar la descarga bajo petición, la comprobación de suma y versión, la extracción restringida y la preparación de dependencias bloqueadas. Simular interrupción, suma errónea, versión distinta, ruta externa, enlace y fallo de dependencias. Verificar que se mantiene la copia activa y se puede reintentar.
- [x] 3.3 Serializar la activación por instalación y cambiar la referencia de forma atómica. Probar dos instancias que intentan instalar la misma entrega y una oferta obsoleta. Comprobar que solo se activa una versión y que ninguna instancia retrocede.
- [x] 3.4 Coordinar la salida de Textual y el relanzamiento desde `panel/__main__.py` con la restauración de `panel/workspace.py`. Simular un arranque correcto, otro fallido y otro sin confirmación. Verificar una sola instancia final, la recuperación de la versión previa con aviso en los dos fallos y la ausencia de bucles.

## 4. Acción en la barra superior

- [x] 4.1 Añadir el botón y sus estados en `panel/app.py`, `panel/style.tcss` y `panel/language.py`. Probar en español e inglés que aparece solo con una oferta, conserva el foco de escritura y permanece accesible desde Inicio, proyecto y sesión libre.
- [x] 4.2 Ampliar las pruebas de la barra de `tests/test_base.py` con una rama larga y anchos de 160, 110, 80 y 48 columnas. Verificar que se recupera el texto al ampliar, que Conexiones y Ajustes siguen accesibles y que cada acción de actualización opera solo sobre su destino.
- [x] 4.3 Enlazar teclado y ratón con la instalación. Probar que ignorar la oferta o salir no descarga el paquete, que la doble activación inicia una sola descarga y que un fallo muestra el error localizado y habilita el reintento.
- [x] 4.4 Actualizar el README con la primera instalación manual del actualizador, la espera, la exclusión de parches, el botón y la recuperación manual. Comprobar las instrucciones desde una copia anterior en una cuenta de prueba.

## 5. Verificación integrada

- [x] 5.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_updates.py' -v` y `.venv/bin/python -m unittest discover -s tests -v`. Confirmar que las pruebas del actualizador usan releases simuladas, HOME y datos XDG temporales, sin publicar ni modificar la instalación real.
- [x] 5.2 Ensayar el salto entre dos paquetes de prueba con actualizador, `0.2.0` y `0.3.0`, desde el comando y el escritorio. Usar un repositorio y un worktree desechables, una sesión en un servidor tmux aislado y Conexiones simuladas. Verificar el reinicio único, la misma sesión viva, las pestañas y los datos conservados, la invalidación de invitaciones, los archivos Git intactos y la ausencia de una nueva oferta de `0.3.0`.
