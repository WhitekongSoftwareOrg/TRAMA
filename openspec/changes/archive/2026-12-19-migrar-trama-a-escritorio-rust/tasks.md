# Migración de Trama a Rust

## 1. Referencia y entorno de prueba

- [x] 1.1 Generar la matriz de paridad descrita en el diseño. Contrastar las 23 capacidades y 444 escenarios iniciales con el catálogo, añadir acciones del manual, pruebas y CLI, y detectar filas sin prueba con un caso omitido deliberadamente.
- [x] 1.2 Preparar perfiles temporales con HOME y XDG_DATA_HOME propios, servidor tmux aislado, dos repositorios Git locales y proveedores simulados. Documentar la reproducción y comprobar que dos ejecuciones de la referencia dejan iguales los resultados normalizados y no tocan datos reales.
- [x] 1.3 Registrar por separado las expectativas de los dos cambios activos. Contrastar el filtrado de archivados y los canales privados con sus deltas sin sustituir el catálogo vigente.

## 2. Núcleo y datos locales

- [x] 2.1 Crear el workspace Rust, fijar dependencias y documentar requisitos de compilación. Comprobar una compilación limpia con `cargo build --workspace --locked`.
- [x] 2.2 Portar la lectura y escritura de SQLite y preferencias. Abrir dos veces un perfil anterior y comparar claves, asociaciones, ajustes, rutas y permisos con el original.
- [x] 2.3 Proteger el inicio frente a esquemas desconocidos, errores de permisos e interrupciones. Inyectar fallos antes de confirmar escrituras y verificar recuperación sin tareas lanzadas ni datos reemplazados.
- [x] 2.4 Implementar el despachador compartido y el seguimiento de operaciones. Probar eventos duplicados, destinos cambiados, permisos revocados y respuestas tardías con dos instancias.

## 3. Escritorio y navegación

- [x] 3.1 Implementar la ventana GPUI con GPUI Kit y la selección de modo. Probar menú, comando por defecto, --desktop, --terminal y arranque sin sesión gráfica desde el directorio de prueba.
- [x] 3.2 Como compatibilidad opcional ya implementada, portar la presentación interactiva de terminal y sus atajos. Reproducir el arranque en pseudoterminal de test_reviews.py y comprobar restauración de la terminal al salir.
- [x] 3.3 Integrar en GPUI Kit Inicio, proyectos, clonación, pestañas, paneles y explorador. Probar selección, URL pegada, destino ocupado, cambio de worktree y recuperación de foco al estrechar la ventana.
- [x] 3.4 Portar a GPUI Kit y comprobar en escritorio los ajustes, temas, fuentes, idiomas y fondos. Comprobar vista previa, cancelación, persistencia, rotación y representación de texto sin protocolos gráficos. Actualizar y recorrer el manual de accesos en ambos idiomas.

## 4. OpenSpec y Git en escritorio

- [x] 4.1 Portar a GPUI Kit y comprobar en escritorio el catálogo, filtros, búsqueda, paginación e historial sin árbol Git. Comparar listas y selección con datos activos y archivados, incluida lectura desde otra rama sin checkout.
- [x] 4.2 Portar a GPUI Kit y comprobar en escritorio el editor, guardado, borrado y cierre. Simular modificación externa, cancelación y archivo de una propuesta para comprobar protección del documento y actualización de Vigentes.
- [x] 4.3 Portar revisión inicial, creación y modificación de propuestas y adjuntos. Verificar normalización, límites de entrada y separación entre planificación y desarrollo en un repositorio temporal.
- [x] 4.4 Portar identidad, SSH, actualización de base y aislamiento por rama. Probar dos cambios simultáneos y comprobar que el índice y las modificaciones ajenas permanecen intactos.
- [x] 4.5 Portar diferencias, publicación y solicitudes de integración. Simular conflictos, solicitud existente y rechazo del envío, y verificar ausencia de publicación forzada o duplicada.

## 5. Sesiones, agentes y servicios

- [x] 5.1 Conectar el panel integrado de GPUI a tmux. Verificar entrada Unicode, portapapeles, redimensionado, cambio de panel y recuperación de la misma shell tras salir.
- [x] 5.2 Portar detección, configuración, permisos y ejecución de cada agente. Comparar argumentos, entorno y reanudación con ejecutables ficticios por proveedor y comprobar el alcance de cada fase.
- [x] 5.3 Portar sesiones libres, incidencias e historial. Recuperar conversaciones independientes y probar asociaciones perdidas sin reasignar una sesión al proyecto equivocado.
- [x] 5.4 Integrar progreso, mapa de actividad, avisos y navegación a su destino. Simular preguntas, fin de turno y archivado en segundo plano y verificar orden y selección.
- [x] 5.5 Portar puertos y contenedores. Probar ausencia del proveedor, cancelación y cambio de identidad del recurso para comprobar que solo se detiene el destino confirmado.

## 6. Automatización y conexiones

- [x] 6.1 Portar --version y agent, incluidas las guías locales, acciones y revisiones. Comparar respuestas JSON, códigos de salida y errores de autorización con test_agent_control.py sin abrir una ventana.
- [x] 6.2 Portar jobs, mcp, tareas periódicas y acciones diferidas. Usar reloj simulado, reinicios y dos instancias para verificar vencimientos, cancelación y ejecución única según test_jobs.py y los contratos de control.
- [x] 6.3 Portar servidor y vista web local. Reproducir test_web_local.py con navegador autorizado y sin autorizar, puerto bloqueado, origen ajeno y recarga sin repetir entradas.
- [x] 6.4 Portar Conexiones y el protocolo Tailscale presente. Reproducir test_connections.py con códigos caducados y simultáneos, desconexión y cierre, sin exponer datos del proyecto ni alterar el acceso local.
- [x] 6.5 Unificar F10 y cierre de ventana. Probar con dos instancias que solo se revocan los canales propios y que tmux permanece recuperable. Contrastar la documentación de CLI, web y conexiones con estos recorridos.

## 7. Instalación y aceptación

- [x] 7.1 Adaptar el arranque desde clon y el instalador de usuario. Verificar dependencias bloqueadas, error sin Cargo, recursos, iconos, entrada con desktop-file-validate y rechazo de rutas ajenas.
- [x] 7.2 Documentar instalación y reversión. Ensayar actualización, dos aperturas y retorno al paquete previo con un perfil ficticio y comparar datos, sesiones, tareas y cambios Git.
- [x] 7.3 Cerrar por aceptación funcional de la persona responsable tras probar Trama 1.0.19 el 19 de diciembre de 2026. Pasaron 85 pruebas de Rust, 7 de Python, 4 recorridos de escritorio y la validación estricta. Se acepta el archivo sin exigir la matriz completa para este cierre. El seguimiento de la paridad bilingüe continúa en `migration/README.md`.
- [x] 7.4 Retirar la dependencia de la aplicación anterior del paquete final. Repetir el recorrido de escritorio, shell integrada, web y automatización en una cuenta Linux limpia sin Python, Textual, uv, foot ni compilador, verificando los procesos iniciados.

## 8. Ajustes de escritorio tras la revisión

- [x] 8.1 Agrupar las acciones globales a la derecha y colocar Diferencias junto a Actualizar Git. Verificar el acceso con varias pestañas.
- [x] 8.2 Reunir filtros, búsqueda, historial y alta en Actividad. Mantener el mapa fijo al pie y comprobar la selección y el desplazamiento.
- [x] 8.3 Mostrar acciones contextuales y Sigue la trama a la derecha del lector. Comprobar el cambio de selección y las tareas.
- [x] 8.4 Usar el árbol y el editor de GPUI Kit con guardado protegido. Verificar las dos raíces y la conservación del borrador.
- [x] 8.5 Integrar imagen y vídeo en el escritorio y comprobar la apertura externa de reserva.

## 9. Espacio de trabajo por especificación

- [x] 9.1 Extender Actividad a toda altura, mover Nueva, selector, estado y actualización de base, mantener la búsqueda visible y retirar el árbol Git solo de GPUI.
- [x] 9.2 Aislar la actualización explícita de la rama y comprobar la base y las protecciones Git.
- [x] 9.3 Mostrar los documentos en el editor y conservar pestañas, borradores y explorador por especificación con salida segura.
- [x] 9.4 Separar pestañas principales e internas y abrir agentes y terminales en el contexto de la especificación.
- [x] 9.5 Decorar diferencias en el editor y verificar la navegación y los dos alcances.

## 10. Interacción con pestañas y paneles

- [x] 10.1 Diferenciar las pestañas internas, reordenarlas mediante arrastre y cerrarlas sin perder borradores ni duplicar procesos.
- [x] 10.2 Separar las sesiones libres por destino y comprobar cierre, recuperación y cambio de especificación.
- [x] 10.3 Abrir Modificar en una pestaña, usar el agente configurado para + Agente y sustituir Desarrollar por Retomar tras el primer inicio correcto.
- [x] 10.4 Mantener Archivos como panel lateral, abrir archivos en pestañas y comprobar el resaltado en Python.
- [x] 10.5 Redimensionar los paneles con el ratón y comprobar el menú de base superpuesto y el diálogo centrado de Nueva.

## 11. Inicio de agentes y gestión de pestañas

- [x] 11.1 Comprobar el primer arranque sin lanzador, la reutilización de la rama y el diagnóstico de errores de preparación.
- [x] 11.2 Compactar el selector de sesión libre y ampliar Nueva especificación justo encima de Buscar.
- [x] 11.3 Permitir arrastre, clic central y menú de cierre en las dos barras sin perder borradores.
- [x] 11.4 Abrir desde la pestaña la raíz del proyecto o la carpeta que contiene el archivo y verificar los destinos.

## 12. Cabecera y formularios de escritorio

- [x] 12.1 Colocar el logo y la cabecera sobre Actividad a todo el ancho, usar un icono para actualizar la base y comprobar la distribución.
- [x] 12.2 Aplicar el acento de Ajustes a las selecciones y comprobar el cursor sobre los botones.
- [x] 12.3 Compactar Conexiones sin perder sus acciones ni el acceso a la lista.
- [x] 12.4 Usar el editor de código en Markdown para propuestas e incidencias y verificar escritura, adjuntos y envío.

## 13. Controles de GPUI Kit

- [x] 13.1 Presentar Ajustes en un diálogo con Settings y verificar navegación, guardado y cancelación.
- [x] 13.2 Usar pestañas de proyecto y de carpeta para recursos y documentos conservando gestos y acento.
- [x] 13.3 Mostrar filtros y subfiltros de Actividad como controles segmentados y comprobar la selección.
- [x] 13.4 Distinguir Subir, PR y Desarrollar como botones y verificar sus estados.

## 14. Iconos y atajos de escritorio

- [x] 14.1 Integrar Heroicons locales con su licencia y aplicarlos a los controles de GPUI.
- [x] 14.2 Retirar las indicaciones de teclado de las vistas GPUI sin modificar sus acciones.
- [x] 14.3 Añadir Atajos / Shortcuts abajo a la derecha y comprobar el diálogo, el idioma y el retorno al trabajo.

## 15. Entrega de escritorio 1.0.0

- [x] 15.1 Preparar el ejecutable 1.0.0, arrancar en GPUI por defecto y documentar las limitaciones conocidas.
- [x] 15.2 Instalar y comprobar el ejecutable y el lanzador gráfico en la cuenta de usuario.

## 16. Continuidad del desarrollo

- [x] 16.1 Unificar el botón y D, conservar la sesión principal al volver al cambio y ofrecer un inicio nuevo solo después de un error de recuperación.
- [x] 16.2 Ejecutar `cargo test -p trama resume_primary_development` con perfil y agente simulados. Comprobar la sesión activa, el reinicio, el cambio de agente, la ausencia de instrucciones duplicadas y la conversación eliminada.

## 17. Servicios en el escritorio

- [x] 17.1 Mostrar Red y Docker con iconos de GPUI Kit, conservar la confirmación local y comprobar el ajuste y la persistencia del ancho del panel de Servicios.
- [x] 17.2 Probar la solicitud de parada desde una sesión libre, el rechazo local, el cambio de responsable y la confirmación de un solo uso en español e inglés.

## 18. Alcance de escritorio

- [x] 18.1 Generar la matriz bilingüe para GPUI y CLI sin recorridos obligatorios de Ratatui. Comprobar la conservación del inventario de referencia y la detección de filas sin evidencia.
