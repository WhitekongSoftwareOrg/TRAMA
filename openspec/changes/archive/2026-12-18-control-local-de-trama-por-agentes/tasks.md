# Tareas para el control local de Trama

## 1. Contrato y acceso por consola

- [x] 1.1 Elaborar en las pruebas un inventario de efectos de usuario por vista con sus accesos de teclado, ratón, menús y diálogos. Contrastar con los controles de Textual y verificar que una acción de prueba sin correspondencia se detecta.
- [x] 1.2 Definir el registro de acciones, sus esquemas y los estados de respuesta. En `tests/test_agent_control.py`, probar un destino válido, dos homónimos, versiones incompatibles, campos inesperados y errores traducidos sin efectos parciales.
- [x] 1.3 Separar `trama agent` en el lanzador y en `panel/__main__.py`. Probar desde un proceso independiente la ayuda, la ausencia de instancia, un único JSON y los códigos de salida. Comprobar que solo los arranques habituales preparan la pantalla.
- [x] 1.4 Documentar en el manual las invocaciones, la entrada estándar y los estados. Validar los ejemplos de contexto, catálogo, ejecución y consulta contra los esquemas de la CLI.

## 2. Autorización y ciclo de vida

- [x] 2.1 Vincular el canal Unix privado al montaje y cierre de la aplicación. Probar dos instancias con directorios temporales, propietario o permisos incorrectos, proceso ajeno, cierre con F10 y ausencia de puertos nuevos.
- [x] 2.2 Asociar sesión, fase, proyecto y copia en `panel/agents.py`. Probar arranques y reanudaciones con dobles de Codex, Claude Code, Pi y OpenCode, y comprobar que la revisión de R y la shell de F5 no heredan acceso.
- [x] 2.3 Añadir controles locales de consulta, revocación y renovación de vínculos. Con tmux aislado verificar que una terminal superviviente conserva su proceso, que el enlace anterior falla y que una asociación desconocida requiere intervención local.
- [x] 2.4 Aplicar la autorización antes de consultar, ejecutar o aprobar. Probar restricciones de planificación y desarrollo con permisos totales, solicitudes indirectas desde otras acciones y denegación tras cambiar de ámbito.
- [x] 2.5 Incorporar la revisión humana con origen, efecto y destino localizados. Comprobar rechazo de autoaprobación, cancelación, cambio posterior de parámetros, decisión de un solo uso y consulta del resultado.
- [x] 2.6 Extender `tests/test_connections.py` para rechazar órdenes y consultas por el canal remoto. Buscar secretos ficticios en argumentos, respuestas, registros, historial y SQLite y verificar su ausencia. Documentar la separación de canales y los límites de los permisos locales.

## 3. Documentos, secciones y preferencias

- [x] 3.1 Exponer el contexto y enumerar destinos desde el estado de Textual. Probar proyectos homónimos, sesión libre sin proyecto y cambio de foco entre solicitud y efecto, conservando el destino original.
- [x] 3.2 Integrar la apertura directa con `panel/specs.py` y el lector de `panel/app.py`. En `tests/test_trama.py` verificar títulos coincidentes, filtros, requisitos anidados, HEAD, conversación activa y archivo desaparecido o enlazado fuera de la raíz.
- [x] 3.3 Incorporar consulta, apertura y cierre de paneles, vistas y diálogos en `panel/workspace.py` y la aplicación. En `tests/test_workspace.py` repetir las órdenes a 60 y 140 columnas y comprobar foco, posición, pestaña, procesos y formularios pendientes.
- [x] 3.4 Reutilizar el catálogo y el guardado de F9 para el tema. Probar reinicio con acento personalizado, identificador inválido, vista previa activa y fallo de escritura con preferencias temporales. Comparar todos los demás campos antes y después.
- [x] 3.5 Añadir al manual ejemplos con un diseño de Lumbre, Archivos y un tema enumerado. Ejecutarlos en español e inglés con identificadores obtenidos de la instancia de prueba y comparar el estado consultado con el visible.

## 4. Cobertura de todas las acciones

- [x] 4.1 Conectar al registro Inicio, proyectos, clonación, pestañas, ajustes restantes, fondos y salida. Comparar efectos con los controles manuales y probar consulta de una clonación simulada tanto correcta como fallida.
- [x] 4.2 Incorporar planificación, adjuntos, revisión inicial, desarrollo y progreso. Verificar los resultados frente a los recorridos manuales, incluida la reutilización de una ejecución activa y el acceso a una tarea sin alterar sus casillas.
- [x] 4.3 Integrar sesiones, historial, avisos, terminal y portapapeles. Simular dos sesiones y comprobar la prioridad de F11, el destino de entrada, la revisión de acciones sensibles y la diferencia entre ocultar y terminar.
- [x] 4.4 Integrar base, ramas, diferencias, actualización, subida, solicitudes de integración y conflictos. Usar repositorios temporales y proveedores simulados para comprobar revisión de archivos, cancelación, cambio posterior a la revisión y prevención de duplicados sin publicar nada.
- [x] 4.5 Incorporar el explorador, la apertura de archivos ordinarios, Servicios, Conexiones y los controles de distribución. Simular `xdg-open`, Docker y Tailscale y comprobar raíz elegida, revisión de efectos externos, filtros, redimensionado y protección de códigos.
- [x] 4.6 Ejecutar la comparación del catálogo con el inventario independiente para todas las vistas y ambos idiomas. Exigir cero efectos sin cubrir, comprobar equivalencia de accesos como P y el gráfico y documentar cómo incorporar y probar cada acción futura.

## 5. Programación local

- [x] 5.1 Ampliar `Store` de forma aditiva con tareas por propietario, ámbito, instante UTC y clave de idempotencia. Probar dos aperturas de una base anterior sin perder proyectos, asociaciones ni sesiones.
- [x] 5.2 Implementar creación, listado, consulta y cancelación. Con reloj simulado verificar conversión de desfase horario, rechazo de fechas inválidas, secretos y recursión, reintento idéntico, conflicto de clave y aislamiento entre sesiones.
- [x] 5.3 Despachar desde el bucle de Trama mediante una transición condicional y el registro común. Probar el instante anterior, el vencimiento, ciclos repetidos, dos instancias y cancelación simultánea. Verificar como máximo un efecto y ninguna modificación de `tasks.md` por el planificador.
- [x] 5.4 Revalidar destino, permisos y revisiones al vencer. Programar la apertura de Progreso y el inicio de un desarrollo simulado desde una sesión habilitada. Comprobar resultado, ausencia de doble arranque, destino retirado y espera de revisión para operaciones protegidas.
- [x] 5.5 Resolver cierre, revocación y caída durante la ejecución. Reabrir con datos de prueba y comprobar motivos de cancelación, resultado desconocido y ausencia de reenvío sin afectar a una segunda instancia viva.
- [x] 5.6 Documentar en la ayuda la programación puntual, la consulta del resultado y el efecto de cerrar Trama. Reproducir el ejemplo de las 17:00 con desfase +02:00 y comprobar su vencimiento a las 15:00 UTC.

## 6. Distribución y guía de uso

- [x] 6.1 Distribuir la skill con Trama y ofrecer su contenido en la ayuda de la CLI. Comprobar que sus ejemplos en ambos idiomas usan acciones existentes, diferencian admisión y éxito y explican cómo resolver un bloqueo sin ampliar permisos.
- [x] 6.2 Facilitar las rutas de comando y guía en los arranques y reanudaciones compatibles. Probar desde un directorio con espacios sin Trama en el PATH, con y sin carga nativa de skills, conservando mensajes de fase, adjuntos, sesión libre sin encargo y archivos personalizados.
- [x] 6.3 Actualizar `scripts/install.sh` y el README. Verificar en una cuenta temporal el uso desde clon e instalación, la actualización, la conservación de datos y el arranque interactivo y de escritorio.

## 7. Comprobaciones de integración

- [x] 7.1 Ejecutar `.venv/bin/python -m unittest discover -s tests -p 'test_agent_control.py' -v` con directorios HOME y XDG temporales, reloj controlado, dos proyectos Lumbre y agentes simulados. Verificar de extremo a extremo el descubrimiento, la apertura del diseño, el cierre de Archivos, el cambio de tema y una tarea puntual.
- [x] 7.2 Ejecutar `.venv/bin/python -m unittest discover -s tests -v` y repetir con `TRAMA_TEST_TMUX=1` usando servidores temporales y sin credenciales ni servicios remotos reales. Comprobar que ambas ejecuciones pasan y liberan sus recursos.
- [x] 7.3 Ejecutar `openspec validate control-local-de-trama-por-agentes --strict` tras la implementación y comprobar que los cinco archivos de requisitos siguen siendo válidos.
