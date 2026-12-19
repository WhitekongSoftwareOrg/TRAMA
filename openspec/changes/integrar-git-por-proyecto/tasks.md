# Tasks

## 1. Preparar Kagi como aplicación compañera

- [ ] 1.1 Fijar la revisión de Kagi, sus dependencias, licencia MIT y parches de integración. Documentar la actualización de la copia y comprobar una compilación reproducible de ambos ejecutables Linux desde el clon.
- [ ] 1.2 Aislar perfil, caché e instancia. Probar con HOME temporal, Kagi personal abierto y dos ventanas de Trama que no comparten pestañas ni preferencias. Verificar que la apertura no inicia actualizaciones, consultas remotas ni restauración de repositorios personales.
- [ ] 1.3 Implementar el canal local versionado. Probar negociación, mensajes repetidos, generaciones obsoletas, proyectos desconocidos, fallo de arranque y desconexión. Verificar que no se transmiten credenciales, conversaciones ni comandos libres.

## 2. Alternar entre las ventanas

- [ ] 2.1 Añadir Git junto al selector de base y Volver a Trama en Kagi. Probar doble activación, arranque lento, proyecto sin especificación, ausencia en Inicio y sesión global, base larga y acciones vecinas en modo compacto con ratón y teclado.
- [ ] 2.2 Sincronizar la lista y la selección por raíz. Probar dos proyectos, rutas equivalentes y con espacios, una carpeta ajena, repositorio vacío, worktree enlazado y altas y bajas en caliente sin duplicados ni cambios de foco no solicitados.
- [ ] 2.3 Probar ida y vuelta entre proyectos en X11 y Wayland, cierre con trabajo pendiente, caída y reapertura. Comprobar selección, desplazamiento, borradores, agentes, shells, F5 y F8. Verificar idioma y tema y documentar el recorrido y la alternativa en inglés en `docs/manual.md`.

## 3. Consultar y gestionar repositorios

- [ ] 3.1 Preparar repositorios temporales con identidad y remoto locales, merge, rama divergente, referencia solo remota, etiqueta aislada, HEAD separado, clon superficial y varias páginas. Comparar el historial de Kagi con `git rev-list --branches --remotes --tags HEAD` y los padres con `git log --parents --oneline`.
- [ ] 3.2 Verificar en Kagi referencias, ratón, teclado, cambio de tamaño, recargas repetidas, comparación con ambos padres y parche antiguo con Unicode. Con cambios preparados y sin preparar, comprobar que consultar conserva referencias, índice, archivos, base y worktrees sin red.
- [ ] 3.3 Coordinar reservas de ramas y worktrees entre ventanas, sesiones persistentes y operaciones de ambas aplicaciones. Probar agentes activos y recuperados, operaciones simultáneas, ocupación posterior a la vista previa y liberación tras terminar. Verificar que se puede operar en recursos libres.
- [ ] 3.4 Aplicar la protección a todas las vías de escritura y cerrar las que la eludan. Probar cambio y eliminación de rama, merge, reescritura, retirada de worktree, atajos y cola. Simular pérdida de enlace y comprobar solo lectura, reconciliación y ausencia de repeticiones.
- [ ] 3.5 Ensayar creación, cambio, fusión y publicación explícita contra un remoto temporal. Comprobar destino y confirmación, cancelación ante cambios, ausencia de subida forzada, actualización tras perder avisos y conservación de la base explícita o seguimiento de HEAD. Documentar protecciones y recuperación.

## 4. Distribución e integración

- [ ] 4.1 Empaquetar Kagi, recursos y licencias con Trama. Probar el lanzador sin clon, compilador ni red y con un kagi señuelo en PATH. Verificar los avisos y el reintento sin Git, con cliente ausente y con protocolo incompatible. Documentar la reparación.
- [ ] 4.2 Ensayar preparación fallida, actualización y `--rollback-rust` en un HOME aislado con versiones anteriores con y sin Kagi. Verificar integridad del conjunto y conservación de proyectos, preferencias, worktrees y perfil personal.
- [ ] 4.3 Ejecutar `cargo test --workspace --locked`, las pruebas de la adaptación de Kagi y los escenarios de los tres deltas en español e inglés. Registrar resultados y comprobar regresiones en base, publicación, Actividad, Conexiones y actualización.
