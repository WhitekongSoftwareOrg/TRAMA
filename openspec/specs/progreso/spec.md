# Progreso y lectura durante el desarrollo

## Purpose

Consultar qué falta por hacer sin detener a los agentes que trabajan en otras especificaciones.

## Requirements

### Requirement: Contar las tareas

Trama debe (SHALL) leer las casillas Markdown de tasks.md excluyendo bloques de código.

#### Scenario: Ejemplo de código dentro del plan
- **WHEN** un ejemplo de código contiene una casilla y el plan contiene tres tareas con una marcada
- **THEN** el panel contabiliza una tarea completada de tres.

### Requirement: Vincular el mapa a la lista

Trama debe (SHALL) representar cada entrada del filtro activo con una celda seleccionable.

#### Scenario: Navegación por la cuadrícula
- **WHEN** se pulsa una celda del mapa de actividad
- **THEN** la selección corresponde al mismo elemento de la lista.

### Requirement: Leer sin detener al agente

Trama debe (SHALL) mostrar el documento de la especificación con F2 desde la conversación.

#### Scenario: Lectura durante la ejecución
- **WHEN** el agente está desarrollando un cambio y la persona vuelve a leerlo
- **THEN** la terminal continúa ejecutándose y Retomar permite regresar a ella.

### Requirement: Distinguir revisión y cierre

Trama debe (SHALL) reservar el estado Hecha para los cambios archivados.

#### Scenario: Todas las tareas marcadas
- **WHEN** las tareas llegan al cien por cien y la propuesta aún no se ha archivado
- **THEN** el progreso muestra En revisión.
