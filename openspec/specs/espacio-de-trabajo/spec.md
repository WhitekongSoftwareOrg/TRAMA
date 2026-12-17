# Pestañas y distribución

## Purpose

Cambiar de contexto manteniendo la posición de lectura y los procesos de cada proyecto.

## Requirements

### Requirement: Conservar la selección

Trama debe (SHALL) recordar por pestaña el proyecto, el documento y el filtro seleccionados.

#### Scenario: Volver a una lectura interrumpida
- **WHEN** se vuelve a una pestaña después de abrir otro proyecto
- **THEN** el panel recupera su selección anterior.

### Requirement: Cambiar de pestaña

Trama debe (SHALL) ofrecer controles equivalentes por teclado y ratón.

#### Scenario: Reapertura de la misma ruta
- **WHEN** la persona pulsa Ctrl+T y selecciona un proyecto ya abierto
- **THEN** se activa la pestaña existente del proyecto.

### Requirement: Ajustar el ancho

Trama debe (SHALL) permitir cambiar la anchura de los paneles con sus separadores.

#### Scenario: Arrastre del separador
- **WHEN** se arrastra una línea entre columnas
- **THEN** las columnas se ajustan conservando un espacio mínimo para el contenido central.

### Requirement: Adaptar las barras al espacio

Trama debe (SHALL) dar acceso a las barras ocultas en ventanas estrechas.

#### Scenario: Explorador en una sola columna
- **WHEN** la vista principal carece de espacio para el explorador y se pulsa F7
- **THEN** el explorador ocupa la vista y Esc permite volver.
