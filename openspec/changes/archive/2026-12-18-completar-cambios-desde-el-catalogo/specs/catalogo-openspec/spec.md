## ADDED Requirements

### Requirement: Ofrecer el cierre del cambio abierto

Trama debe (SHALL) mostrar el botón «Marcar como completada» en el detalle de cada cambio activo editable si y solo si su plan contiene al menos una tarea y todas están marcadas según el recuento de Progreso. Debe actualizar su visibilidad al cambiar de entrada o refrescar el plan.

#### Scenario: Cambio sincronizado desde fuera
- **WHEN** se abre desde «Cambios» o «Todas» un cambio importado con 3/3 tareas, sin rama propia ni sesión de agente
- **THEN** se muestra el botón y el cambio permanece «En revisión» hasta que se archive.

#### Scenario: Última tarea y reapertura
- **WHEN** un cambio local pasa de 2/3 a 3/3 y después vuelve a 2/3
- **THEN** el botón está inicialmente oculto, aparece al completar la última tarea y desaparece al reabrirla.

#### Scenario: Ninguna tarea verificable
- **WHEN** falta el plan, resulta ilegible, está vacío o solo contiene casillas dentro de bloques de código
- **THEN** el botón permanece oculto.

#### Scenario: Entrada ajena al cierre
- **WHEN** se pasa de un cambio completo a un borrador, una capacidad vigente, un cambio archivado o una vista de solo lectura
- **THEN** el botón deja de mostrarse aunque la nueva entrada tenga tareas marcadas.

### Requirement: Incorporar a Vigentes los requisitos del cambio completado

Trama debe (SHALL) comprobar de nuevo las tareas al activar el botón, validar el cambio y archivar únicamente ese cambio con sincronización de sus deltas. Debe reflejar el resultado real en el catálogo sin iniciar una sesión de desarrollo ni realizar operaciones de escritura en Git.

#### Scenario: Cierre de un cambio con varias capacidades
- **WHEN** se activa el botón en un cambio válido con todas sus tareas marcadas que añade una capacidad y modifica otra
- **THEN** sin reiniciar Trama, «Vigentes» muestra la nueva capacidad y la existente actualizada una sola vez, conservando los requisitos y escenarios ajenos al cambio
- **AND** «Cambios» muestra la propuesta archivada como «Hecha» con sus tareas y deja de ofrecer el botón
- **AND** al reabrir el proyecto se conserva el resultado y los demás cambios siguen como estaban.

#### Scenario: Plan desactualizado
- **WHEN** se pulsa el botón después de que una edición externa haya dejado una tarea pendiente
- **THEN** Trama cancela el cierre, actualiza el recuento, oculta el botón y mantiene intactas las especificaciones vigentes.

#### Scenario: Validación fallida o conflicto de requisitos
- **WHEN** la validación falla o un delta entra en conflicto con los requisitos vigentes
- **THEN** Trama identifica el problema antes de sobrescribir contenido, conserva el cambio activo y permite volver a intentarlo tras la corrección.

#### Scenario: Fallo durante el archivado
- **WHEN** OpenSpec devuelve un error durante el cierre
- **THEN** Trama informa del fallo y vuelve a leer el catálogo sin anunciar un cierre satisfactorio.

#### Scenario: Doble activación
- **WHEN** se pulsa dos veces el botón antes de que termine el cierre
- **THEN** solo se tramita un archivado para ese cambio.
