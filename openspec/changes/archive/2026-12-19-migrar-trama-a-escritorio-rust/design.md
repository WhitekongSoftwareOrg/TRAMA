# Diseño de la migración

## Context

El script `trama` prepara OpenSpec y Python. `panel/__main__.py` distingue agent, jobs, mcp, versión y panel. El lanzador exige foot y delega la apertura en las preferencias. Textual coordina presentación, acciones y tareas en `panel/app.py`. La interfaz web comparte la instancia. SQLite, archivos locales, repositorios y tmux sobreviven a la ventana.

## Goals / Non-Goals

**Objetivos.** Distribuir un ejecutable Rust con estado y políticas comunes, conservar la independencia entre instancias y poder contrastar cada flujo con la versión anterior.

**Fuera de alcance.** Ampliar las plataformas más allá de Linux, sustituir herramientas externas, crear clientes Android, habilitar control remoto adicional o cambiar permisos, formatos públicos y reglas de negocio, con la única ampliación autorizada de catálogo descrita a continuación.

Una sesión libre vinculada puede solicitar una parada con `services.request_stop` y el campo `service` para la escucha exacta o el identificador completo de Docker. La instancia resuelve el destino en segundo plano, exige revisión local de un solo uso y vuelve a verificar la identidad antes de actuar. Se mantiene `services.stop` como decisión local y se excluye la programación de solicitudes de parada.

## Decisions

1. **Núcleo Rust compartido.** Separar en un workspace Cargo el dominio, persistencia, adaptadores y presentaciones. Un despachador por instancia valida origen, fase, permisos, destino e identidad de cada operación antes de producir efectos. Las tareas de E/S devuelven eventos identificados a la interfaz. Evitar ejecutar Python como proceso auxiliar elimina la dependencia de Textual en todos los puntos de entrada.
2. **Ventana GPUI con GPUI Kit y terminal integrada.** Usar GPUI Kit para los controles, el foco, las pestañas, los paneles y la edición en Linux. Reutilizar el estado del proyecto, el catálogo y las sesiones de tmux. Verificar primero entrada Unicode, pegado, redimensionado y recuperación de la shell en una ventana GPUI. El adaptador de terminal debe conservar el identificador de sesión al ocultar o mover el panel. Ratatui puede seguir disponible por compatibilidad. La aceptación no exige una segunda presentación interactiva. Conservar temporalmente GTK4 y VTE como referencia hasta comprobar el reemplazo. Retirarlos del paquete final y documentar las dependencias gráficas de Linux por separado.
3. **Vistas coordinadas.** Derivar del estado común una representación para la web local y enviar eventos al mismo despachador. Portar a Rust el servidor y la lógica del cliente propio, usando WebAssembly para la vista web y recursos empaquetados para trabajar sin Internet. Mantener autorización por instancia, validación de origen y escucha local separadas de Tailscale. El canal remoto conserva exclusivamente el protocolo de conexión. Al cerrar, invalidar accesos y liberar solo recursos propios, sin terminar tmux.
4. **Compatibilidad en disco.** Abrir `trama.db` y `settings.json` bajo `$XDG_DATA_HOME/trama` con reserva en `~/.local/share/trama`. Mantener esquema, identificadores, permisos y rutas existentes evita dos copias divergentes. Validar antes de iniciar planificadores. Coordinar las reclamaciones de tareas con transacciones y preservar las claves de idempotencia. Una conversión imprescindible requerirá bloqueo exclusivo, copia SQLite coherente y respaldo privado de archivos afectados, escritura temporal y recuperación tras interrupción. Nunca restablecer valores por un fallo de lectura.
5. **Distribución.** Compilar con Cargo y bloqueo de versiones. Conservar npm para preparar la CLI externa de OpenSpec. Resolver primero los subcomandos y conservar el directorio de invocación. Instalar ejecutable y recursos verificados en una ruta temporal antes del reemplazo, respetando las comprobaciones de propiedad de `scripts/install.sh`.

6. **Paneles de escritorio.** La cabecera ocupa el ancho completo con el logo integrado y las pestañas principales. Actividad empieza debajo y conserva el mapa al pie. Mantener búsqueda inmediata, mapa fijo y base con consulta periódica. Retirar el árbol Git solo de GPUI. Las especificaciones conservan sus propios documentos, explorador, sesiones tmux y pestañas de código. Mantener los borradores al navegar, verificar la versión al guardar y pedir confirmación antes de descartarlos. Usar el editor de GPUI Kit también en modo protegido para los parches, con decoraciones por línea. Conservar F4, los visores multimedia y la apertura externa de reserva.
7. **Git por destino.** Comprobar la identidad de la copia de trabajo y la rama registrada antes de avanzar desde el remoto. No mezclar ni actualizar la base desde los controles de la especificación. Separar las consultas de la base de las operaciones explícitas en la rama.

8. **Interacción dentro de la ventana.** Identificar las pestañas por recurso y separar orden y selección. Conservar las sesiones libres de proyecto al cambiar de especificación. Distinguir su destino de la carpeta de instalación incluso al restaurar la sesión. Al cerrar la vista de un agente de especificación, mantener la ejecución recuperable. Después del primer arranque, Retomar reutiliza la terminal activa o recupera la conversación principal mediante el identificador nativo del historial, el agente y la carpeta de la rama del proyecto. Si falla, iniciar de nuevo exige una acción explícita. El agente adicional usa el ajuste de desarrollo de F9.
9. **Paneles y formularios.** Arrastrar los separadores sin ocultar el editor. Mostrar el árbol junto al documento y resaltar el código según el lenguaje. Superponer el selector de base sin desplazar el catálogo. Mostrar Nueva en un diálogo centrado con fondo atenuado y Modificar en una pestaña de la selección.

10. **Gestos en ambas barras.** Usar identidades estables para mover pestañas y actuar sobre la pulsada. Limitar el cierre múltiple a la barra correspondiente y proteger borradores. Mantener los selectores de vistas y el acceso a la especificación. Abrir la raíz del proyecto o el directorio padre del archivo mediante el gestor del sistema.
11. **Inicio.** Presentar la elección de sesión en un diálogo compacto sobre la vista de origen. Situar Nueva especificación entre los filtros y la búsqueda. Localizar la CLI de OpenSpec incluida al ejecutar directamente el binario y preparar las herramientas antes de solicitar una copia a Git. Mostrar los errores junto a la barra de la especificación.

12. **Presentación y edición en GPUI.** Derivar el resaltado de selección del acento de F9 sin alterar los estados del mapa ni de Git. Usar la mano en botones habilitados y un icono con descripción para actualizar la base. Superponer Conexiones en una tarjeta compacta con lista desplazable. Usar el editor Markdown de GPUI Kit al redactar propuestas e incidencias, conservando el pegado de adjuntos y el envío.

13. **Controles nativos de GPUI Kit.** Usar Settings sobre un borrador de preferencias en un diálogo centrado. Agrupar apariencia, terminal y agentes, mantener F9, navegación, guardado y cancelación. Usar Tab para proyectos, Folder para recursos y documentos, y Segmented para filtros. Conservar la identidad y los gestos en la envoltura de las pestañas y destacar Desarrollar junto a las acciones Git.

14. **Iconos y referencia de teclado.** Incluir los SVG de Heroicons Outline y la licencia en el proyecto, servirlos desde el ejecutable y conservar el logo de Trama. Mantener nombres accesibles en controles de solo icono. Agrupar los atajos según el foco en un diálogo desplazable y localizado, con retorno al foco anterior y sin alterar los comandos existentes.

15. **Publicación 1.0.0.** Instalar directamente el ejecutable Rust optimizado y un lanzador sin terminal, con SVG y recursos auxiliares locales. Conservar la instalación previa para reversión y los datos en sus ubicaciones separadas. La entrega 1.0.0 se autoriza con la cobertura parcial documentada. Las tareas 6.1 y 7.3 siguen impidiendo cerrar la migración.

## Risks / Trade-offs

- Para detectar regresiones, comparar GPUI con la referencia por escenario y acción con datos idénticos, incluidos errores, atajos y efectos prohibidos. Verificar la shell integrada y la web local desde la instancia gráfica.
- Eventos simultáneos de web, agentes y ventana → validar otra vez el destino al confirmar, deduplicar operaciones y descartar respuestas obsoletas.
- Cambios activos → probar por separado `ocultar-archivados-en-cambios` y `conexiones-remotas-tailscale` sobre el comportamiento presente. Mantener sus deltas independientes y actualizar la referencia si se integran. Ante expectativas incompatibles, registrar ambas y resolver antes de sustituir la aplicación.
- Dependencias gráficas y proveedores reales → probar el paquete en Linux limpio y los flujos externos con dobles deterministas y cuentas de prueba autorizadas. Registrar cualquier comprobación pendiente.

## Migration Plan

1. Fijar una referencia reproducible de la versión previa con perfiles ficticios. El inventario inicial contiene 23 capacidades y 444 escenarios vigentes. Relacionar cada escenario con interfaz, prueba, resultado y evidencia. Añadir acciones de la CLI, manual y pruebas sin escenario. Aplicar los deltas de este cambio al resultado esperado. Generar filas en español e inglés para escritorio y para la CLI según corresponda. Omitir la duplicación de recorridos en Ratatui. Para los casos exclusivos del árbol Git, verificar que GPUI conserva la lista sin ofrecer el árbol.
2. Portar por recorridos completos sobre perfiles desechables independientes. Mantener la distribución anterior como referencia durante las comparaciones.
3. Ensayar instalación, actualización, segundo arranque y reversión. Exigir cobertura de todas las filas, cero pérdidas de funcionalidad y cero diferencias sin resolver antes de declarar paridad. El 19 de diciembre de 2026 se aceptó cerrar la migración por validación funcional de la versión 1.0.19 sin declarar paridad exhaustiva.
4. En caso de fallo detener la nueva instancia y restaurar el paquete anterior. Reutilizar los datos compatibles. Si falló una conversión, recuperar la copia previa antes de admitir escrituras. Conservar aparte cualquier cambio posterior y conciliar ejecuciones antes de reactivar tareas para evitar repetir efectos.
