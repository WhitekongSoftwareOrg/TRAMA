# Design

## Context

Trama usa GPUI Kit y organiza los proyectos por ventana. El selector de base está en `gpui_view/catalog.rs`, en `base_indicator`. La raíz de un proyecto puede diferir del worktree de la especificación seleccionada. El cliente Git necesita la raíz registrada para mostrar el conjunto de ramas.

La revisión de [Kagi](https://github.com/TomiXRM/kagi/tree/8fcb4e7d5b1c95600058261aa0a41524dbe04905) ofrece [instancia única en Linux](https://github.com/TomiXRM/kagi/blob/8fcb4e7d5b1c95600058261aa0a41524dbe04905/src/single_instance.rs) y [reutilización de pestañas por ruta canónica](https://github.com/TomiXRM/kagi/blob/8fcb4e7d5b1c95600058261aa0a41524dbe04905/src/ui/tabs.rs). La CLI abre una ruta por petición. La sincronización de listas, el retorno, la coordinación de escrituras y el aislamiento del perfil requieren adaptación. La evaluación se basa en código fuente, pendiente de pruebas en Linux.

## Goals / Non-Goals

**Goals**

Reutilizar el cliente gráfico completo, su grafo, referencias, historial, comparación de commits, operaciones y navegación por worktrees. Mantener el estado de cada aplicación al cambiar el foco y reducir al mínimo las modificaciones de Kagi.

**Non-Goals**

Quedan fuera construir otro grafo, incrustar una ventana ajena en GPUI, emular un terminal, traducir íntegramente Kagi, controlar herramientas Git externas o añadir una API de red. Las operaciones de Trama conservan sus propios controles y confirmaciones.

## Decisions

### Dos procesos y una relación por ventana

Distribuir una revisión fijada de Kagi con parches separados y revisables. Frente a importar sus módulos GPUI, separar procesos permite mantener las versiones y los ciclos de renderizado de cada aplicación. Frente a ejecutar el Kagi personal por ruta, la copia privada permite aislar perfiles, administrar la lista exacta de proyectos y coordinar cambios.

Añadir Git junto a la base, separado de su acción de actualización. Reservar la instancia al primer clic, agrupar activaciones durante el arranque y aplicar la selección explícita más reciente. Lanzar por ruta absoluta sin shell. Cada ventana de Trama tiene su propio vínculo, independiente del socket global de Kagi. Reutilizar la lógica de apertura de pestañas y activación de ventana. Solicitar foco solo por una acción del usuario. En Wayland transferir el token de activación cuando esté disponible y ofrecer indicación visible si el compositor rechaza el foco.

### Sincronización local

Usar un par de sockets Unix heredado al arrancar, con mensajes delimitados, versión negociada, identificador de ventana, generación y acuse de recepción. No exponer un servidor público. Enviar una instantánea inicial y otra tras cada alta o baja. Trama decide la pertenencia y envía identificador, nombre, raíz canónica y proyecto activo. Validar que la raíz Git coincide con la registrada, admitir worktrees enlazados y descartar carpetas que hereden un repositorio padre. Deduplicar por raíz de trabajo, conservando el vínculo de los worktrees con su proyecto. No transmitir conversaciones, credenciales ni documentos.

Conciliar pestañas por identidad estable sin reconstruir las que permanecen. Navegar a un worktree en Kagi mantiene la asociación con el proyecto de origen. Volver a Trama solicita el foco de ese proyecto en la ventana vinculada. Si desapareció, volver a la ventana sin reabrirlo. Retirar pestañas con trabajo pendiente solo al resolverlo. Tras una desconexión, ofrecer reconexión desde Trama, comprobar el estado de operaciones previas y reenviar la lista completa. No repetir solicitudes de escritura. Si ya no existe la ventana de origen, conservar solo lo necesario para resolver trabajo pendiente y salir.

Usar perfiles y cachés privados. Seguir el tema de Trama por correspondencia de variantes y localizar los controles añadidos en español e inglés. Kagi conserva sus textos propios con inglés como alternativa. Desactivar la actualización independiente, la recuperación de repositorios personales y las consultas de red automáticas del cliente empaquetado. Mantener las comprobaciones de base existentes de Trama.

### Operaciones y protección

Reutilizar los planes de operación de Kagi. Al abrir o refrescar solo se consulta el estado local. Para escribir, mostrar el destino y el efecto, resolver las referencias y worktrees implicados y verificar el plan al ejecutar. Identificar el repositorio compartido por su directorio Git común canónico y cada copia por su raíz. Así dos worktrees distintos no eluden la protección de una referencia compartida.

Coordinar las reservas locales entre instancias de Trama y sus compañeras. Integrar el inicio y recuperación de agentes y las operaciones Git de Trama con la misma comprobación. Incluir sesiones persistentes aunque su ventana se haya cerrado. Comprobar y reservar de forma indivisible los recursos afectados antes de ejecutar, mantener la reserva hasta conocer el resultado y validar de nuevo si cambia el plan. Si no puede determinarse el alcance, bloquear la escritura. No liberar una reserva dudosa por un simple vencimiento. Reconciliarla con las sesiones y procesos reales.

Aplicar el control en la ejecución común, también para atajos, acciones en cola y operaciones sobre worktrees. Deshabilitar en el perfil vinculado cualquier vía que lo eluda, incluida la terminal libre de Kagi. No se pretende impedir que el usuario opere desde otras herramientas. Tras éxito, fallo parcial o cancelación, notificar el repositorio afectado y releer el estado real al recuperar foco. Conservar la elección de base y los borradores. La comunicación acepta acciones tipadas sobre proyectos vinculados, sin ejecución de órdenes arbitrarias.

## Risks / Trade-offs

- Actualizaciones de Kagi pueden introducir vías de escritura o cambiar el canal local. Revisar la matriz de operaciones y repetir pruebas de aislamiento al actualizar la revisión.
- Las ventanas pueden compartir repositorios y las sesiones sobrevivir al escritorio. Probar concurrencia, caída de procesos y recuperación antes de habilitar operaciones.
- El gestor de ventanas controla la activación final. Verificar el recorrido de ida y vuelta en X11 y Wayland.
- El historial de un clon superficial está limitado a objetos locales. Indicar ese límite y exigir una acción explícita para recuperar datos remotos.

## Migration Plan

Fijar revisión, parches, bloqueos y licencias de Kagi. Preparar ambos ejecutables desde el clon y verificar el conjunto en el área temporal de instalación antes de sustituir la versión previa. Mantener la copia privada fuera del PATH público. Probar el lanzador sin clon y la reversión mediante `--rollback-rust` con y sin Kagi en la versión anterior. No migrar preferencias personales de Kagi ni datos de conversaciones.
